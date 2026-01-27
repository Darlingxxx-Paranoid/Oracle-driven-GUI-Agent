import os
import json
import logging
import re
import datetime
from typing import List, Dict, Any, Tuple
from collections import deque
from pydantic import BaseModel, Field

from LLMService.types import LLMRequest, LLMResponse
from LLMService.client_factory import LLMService
from utils.utils import encode_image_to_url
from DataStructure.replan import RePlanResponse
from DataStructure.visual_check import VisualCheckResponse
from replan_gen_test.test_gpt import replan_gen

# ==========================================
# 2. Oracle 类定义
# ==========================================
class Oracle():
    
    @staticmethod
    def _to_dict(obj: Any) -> Any:
        """
        [Helper] 静态辅助方法：全能型对象转 Dict
        """
        if isinstance(obj, dict):
            return obj
        if hasattr(obj, 'model_dump'): # Pydantic v2
            return obj.model_dump()
        if hasattr(obj, 'dict'): # Pydantic v1
            return obj.dict()
        if isinstance(obj, (list, tuple)): # 处理列表/元组
            return [Oracle._to_dict(i) for i in obj]
        
        # [Fix] 增加对普通 Python 对象的支持 (GUIAction)
        if hasattr(obj, '__dict__'):
            try:
                return {k: Oracle._to_dict(v) for k, v in vars(obj).items()}
            except Exception:
                # 如果 vars() 失败，回退到字符串
                return str(obj)
                
        # 基本类型直接返回，无法识别的类型转字符串防 Crash
        try:
            json.dumps(obj) # 测试是否可序列化
            return obj
        except (TypeError, OverflowError):
            return str(obj)

    def __init__(self, task, contraints, goals, llm, d, cur_goal):
        self.task = task 
        self.contraints = [self._to_dict(c) for c in contraints]
        self.goals = goals
        self.llm = llm
        self.d = d
        self.cur_goal = cur_goal
        
        # [核心设计] 状态持久化列表
        self.constraint_statuses = [False] * len(contraints)

        self.stagnation_count = 0
        self.max_stagnation_retries = 5

    def _log_to_file(self, file_path: str, data: Dict):
        """辅助函数：将数据以 JSON Line 格式追加写入文件"""
        if not file_path: return
        try:
            data["timestamp"] = datetime.datetime.now().isoformat()
            os.makedirs(os.path.dirname(os.path.abspath(file_path)), exist_ok=True)
            with open(file_path, 'a', encoding='utf-8') as f:
                # default=str 防止序列化非标准对象 crash
                f.write(json.dumps(data, ensure_ascii=False, default=str) + "\n")
        except Exception as e:
            logging.error(f"[Oracle] Failed to write log to {file_path}: {e}")

    def check(self, action_history, cur_action, dump_tree, shot_path, replan_path, oracle_path):
        """
        Oracle 主控逻辑
        """
        # 准备基础日志数据 (确保 cur_goal 和 cur_action 转为 dict)
        log_entry = {
            "step_index": len(action_history),
            "current_goal": self._to_dict(self.cur_goal),
            "last_action": self._to_dict(cur_action),
            "decision": "PENDING",
            "potential_before": 0,
            "potential_after": 0,
            "delta": 0,
            "constraints_state": []
        }

        # --- Pre-check 1: 动作本身失败 ---
        # 兼容 Action 对象或字典
        act_type = cur_action.get("action_type") if isinstance(cur_action, dict) else getattr(cur_action, "action_type", "")
        if act_type in ["fail", "Fail"]:
            logging.warning("[Oracle] Action execution failed explicitly.")
            self.replan(action_history, dump_tree, shot_path, replan_path)
            log_entry["decision"] = "REPLAN_ACTION_FAIL"
            self._log_to_file(oracle_path, log_entry)
            return "REPLAN"
        
        # --- Pre-check 2: 循环检测 ---
        if self._check_loop_oscillation(action_history):
            self.replan(action_history, dump_tree, shot_path, replan_path)
            log_entry["decision"] = "REPLAN_OSCILLATION"
            self._log_to_file(oracle_path, log_entry)
            return "REPLAN"

        # 1. 记录上一步的势能
        prev_potential = self._calculate_potential()
        log_entry["potential_before"] = prev_potential

        # 2. 批量执行检查 (Visual & Content)
        
        # A. 筛选视觉约束
        visual_tasks = [
            (i, c) for i, c in enumerate(self.contraints) 
            if isinstance(c, dict) and c.get("check_type") == "VISUAL_CHECK"
        ]
        
        if visual_tasks:
            visual_results, reason = self.visual_check(shot_path, visual_tasks)
            for idx, status in visual_results.items():
                self.constraint_statuses[idx] = status

        # B. 处理内容检查
        for i, c in enumerate(self.contraints):
            if c.get("check_type") == "CONTENT_CHECK":
                is_passed = self.content_check(dump_tree, self.contraints[i])
                self.constraint_statuses[i] = is_passed

        # 3. 计算当前势能与变化
        curr_potential = self._calculate_potential()
        delta = curr_potential - prev_potential
        
        log_entry["potential_after"] = curr_potential
        log_entry["delta"] = delta
        log_entry["constraints_state"] = list(self.constraint_statuses)
        
        logging.info(f"[Oracle] Potential Change: {prev_potential} -> {curr_potential} (Delta: {delta})")

        # 4. 状态机决策
        decision = "ERROR"
        
        # Scenario A: Progress
        if delta > 0:
            logging.info(f"[Oracle] Progress! Satisfied {delta} new constraints.")
            self.stagnation_count = 0 
            if all(self.constraint_statuses):
                decision = "SUCCESS"
            else:
                decision = "CONTINUE"
        
        # Scenario B: Stagnation
        elif delta == 0:
            if curr_potential < len(self.contraints):
                self.stagnation_count += 1
                logging.warning(f"[Oracle] Stagnation detected ({self.stagnation_count}/{self.max_stagnation_retries}).")
                
                if self.stagnation_count >= self.max_stagnation_retries:
                    logging.error("[Oracle] Max stagnation retries reached. Triggering Replan.")
                    self.replan(action_history, dump_tree, shot_path, replan_path)
                    self.stagnation_count = 0
                    decision = "REPLAN_STAGNATION"
                else:
                    decision = "CONTINUE"
            else:
                decision = "SUCCESS"

        # Scenario C: Regression
        elif delta < 0:
            logging.warning(f"[Oracle] REGRESSION DETECTED! Lost {abs(delta)} constraints.")
            self.replan(action_history, dump_tree, shot_path, replan_path)
            decision = "REPLAN_REGRESSION"

        log_entry["decision"] = decision
        self._log_to_file(oracle_path, log_entry)

        if "REPLAN" in decision: return "REPLAN"
        if "SUCCESS" in decision: return "SUCCESS"
        return "CONTINUE"

    def visual_check(self, shot_path, visual_tasks: List[Tuple[int, Dict]]) -> Tuple[Dict[int, bool], str]:
        """
        使用 Structured Outputs 进行视觉检查
        """
        if not os.path.exists(shot_path):
            return {idx: False for idx, _ in visual_tasks}, "Screenshot missing"

        # 1. 准备 Context
        constraints_desc = []
        llm_id_to_real_index = {} 

        for list_idx, (real_idx, c) in enumerate(visual_tasks):
            llm_id = list_idx + 1
            llm_id_to_real_index[llm_id] = real_idx
            
            desc = (
                f"Constraint #{llm_id}:\n"
                f"- Requirement: {c.get('description')}\n"
                f"- Target: {c.get('target_element')}\n"
                f"- Logic: {c.get('verification_logic')} "
                f"(Expected: {c.get('expected_value')})"
            )
            constraints_desc.append(desc)
        
        joined_constraints = "\n\n".join(constraints_desc)

        # 2. Prompts
        system_prompt = (
            "You are a strict QA Testing Oracle. "
            "Verify if the UI screenshot meets the requirements provided. "
            "For 'IS_NOT_VISIBLE' logic, if the element is absent, satisfied is True."
        )

        user_prompt = (
            f"Here is the screenshot of the current GUI state.\n"
            f"Verify these constraints strictly:\n\n"
            f"{joined_constraints}"
        )

        try:
            image_url = encode_image_to_url(shot_path)
            
            # 使用 response_format=VisualCheckResponse
            request = LLMRequest(
                system=system_prompt,
                user=user_prompt,
                images=[image_url],
                response_format=VisualCheckResponse
            )
            
            logging.info(f"[Oracle] Calling VLM with Structured Outputs for {len(visual_tasks)} constraints.")
            response = self.llm.vision.generate(request)
            
            # 3. 解析结果 (适配 Wrapper 返回)
            parsed_result = None
            
            # 尝试从 Wrapper 的 parsed 属性获取
            if hasattr(response, 'parsed') and response.parsed:
                parsed_result = response.parsed
            # 尝试从 OpenAI 原生结构获取
            elif hasattr(response, 'raw') and hasattr(response.raw.choices[0].message, 'parsed'):
                 parsed_result = response.raw.choices[0].message.parsed
            
            # 如果 Wrapper 仅返回了 content 字符串 (fallback)
            if not parsed_result:
                content = response.content if hasattr(response, 'content') else str(response)
                # 尝试解析 JSON 字符串
                try:
                    data_dict = json.loads(content)
                    parsed_result = VisualCheckResponse(**data_dict)
                except Exception as parse_err:
                    logging.error(f"[Oracle] Failed to parse JSON content: {parse_err}")
                    return {idx: False for idx, _ in visual_tasks}, f"Parse Error: {parse_err}"

            # 4. 映射结果
            status_map = {}
            for real_idx, _ in visual_tasks:
                status_map[real_idx] = False # 默认失败

            summary = parsed_result.summary

            for item in parsed_result.results:
                llm_id = item.id
                if llm_id in llm_id_to_real_index:
                    real_idx = llm_id_to_real_index[llm_id]
                    status_map[real_idx] = item.satisfied
                    
                    if not item.satisfied:
                        logging.debug(f"[Oracle] Constraint {real_idx} Failed: {item.reason}")
                    else:
                        logging.debug(f"[Oracle] Constraint {real_idx} Passed: {item.reason}")

            return status_map, summary

        except Exception as e:
            logging.error(f"[Oracle] Critical Error in visual_check: {e}")
            return {idx: False for idx, _ in visual_tasks}, f"System Error: {str(e)}"

    def content_check(self, dump, constraint: Dict) -> bool:
        """基于 DOM 树进行检查"""
        if not dump:
            logging.warning("[Oracle] Dump is empty, Content Check failed.")
            return False

        target_text = constraint.get("expected_value", "").strip()
        logic = constraint.get("verification_logic", "EXACT_MATCH")
        
        found = False
        matched_element = None

        for element in dump:
            el_text = element.get("text", "")
            el_desc = element.get("desc", "")
            
            raw_values = [str(el_text).strip(), str(el_desc).strip()]
            candidates = [v for v in raw_values if v]
            
            if not candidates: continue

            for val in candidates:
                if self._check_match(val, target_text, logic):
                    found = True
                    matched_element = element
                    break
            if found: break

        if logic == "IS_NOT_VISIBLE":
            if not found:
                logging.info(f"[Content Check] PASS: '{target_text}' not visible.")
                return True
            else:
                logging.warning(f"[Content Check] FAIL: '{target_text}' found but expected NOT visible.")
                return False
        else:
            if found:
                logging.info(f"[Content Check] PASS: Found '{target_text}'.")
                return True
            else:
                logging.warning(f"[Content Check] FAIL: Could not find '{target_text}' with logic {logic}.")
                return False
                
    def _check_match(self, element_value: str, target_value: str, logic: str) -> bool:
        v1 = element_value.lower()
        v2 = target_value.lower()

        if logic == "EXACT_MATCH": return v1 == v2
        elif logic in ["CONTAINS", "IS_VISIBLE"]: return v2 in v1
        elif logic == "IS_NOT_VISIBLE": return v2 in v1 or v1 == v2
        return False

    def _calculate_potential(self) -> int:
        return sum(self.constraint_statuses)

    def _is_same_action(self, act1, act2) -> bool:
        if act1.action_type==act2.action_type:
            return True
        return False

    def _check_loop_oscillation(self, action_history) -> bool:
        if len(action_history) < 3: return False
        
        last_1 = action_history[-1]
        last_2 = action_history[-2]
        last_3 = action_history[-3]

        if self._is_same_action(last_1, last_2) and self._is_same_action(last_2, last_3):
            # 获取 Action Type 用于日志
            logging.warning(f"[Oracle] OSCILLATION DETECTED! Identical action repeated 3 times")
            return True
        return False

    def replan(self, action_history, dump_tree, shot_path, replan_path):
        """
        触发重规划
        """
        safe_cur_goal = self._to_dict(self.cur_goal)

        # [Fix] action_history 里全是对象，需要转 Dict
        safe_action_history = [self._to_dict(act) for act in action_history]
        
        result: RePlanResponse = replan_gen(
            self.task, 
            self.llm, 
            safe_cur_goal, 
            safe_action_history,  # 传入 safe_action_history
            dump_tree, 
            shot_path
        )

        logging.info(f"[Oracle] Replan Result: {result.decision}")
        
        replan_log = {
            "trigger_step_index": len(action_history),
            "stuck_goal": safe_cur_goal,
            "llm_analysis": {
                "reasoning": result.reasoning,
                "decision": result.decision.value,
                "revised_plan": [self._to_dict(step) for step in result.revised_plan] if result.revised_plan else []
            }
        }
        self._log_to_file(replan_path, replan_log)

        if result.decision == "CHANGE_APPROACH":
            safe_cur_goal = self._to_dict(self.cur_goal)
            original_desc = safe_cur_goal.get("sub_goal_description", "")
            
            # [修改] 使用简短有力的 suggestion，并加前缀
            # 这样 Executor 看到的 Goal 就会变成：
            # "Enter subject... [⚠️ OERRIDE: STOP SCROLLING. Click (500,300) instead.]"
            hint_msg = f" [⚠️ Forbidden: {result.forbidden_guidance}]"
            
            safe_cur_goal["sub_goal_description"] = original_desc + hint_msg
            
            self.goals.appendleft(safe_cur_goal)
        elif result.decision == "SPLIT_SUBGOAL":
            for goal in reversed(result.revised_plan):
                self.goals.appendleft(goal)
        elif result.decision == "INSERT_PREREQUISITE":
            self.goals.appendleft(self.cur_goal)
            for goal in reversed(result.revised_plan):
                self.goals.appendleft(goal)
        
        return