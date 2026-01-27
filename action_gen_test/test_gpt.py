from LLMService.client_factory import LLMService
from LLMService.types import LLMRequest
from utils.utils import encode_image_to_url
from DataStructure.action import GUIAction, ActionType
import json
import re
import logging

def summarize_history(history: list[GUIAction]) -> str:
    """
    将 Action History 转换为紧凑的文本摘要，供 LLM 快速回顾。
    只保留：动作类型、目标 Index、输入内容、滑动方向。
    """
    if not history:
        return "No actions performed yet."
    
    summary_lines = []
    for i, act in enumerate(history):
        # 兼容处理：act 可能是对象也可能是字典
        if isinstance(act, dict):
            act_type = act.get("action_type", "UNKNOWN")
            target_idx = act.get("target_element_index")
            coords = act.get("coordinates")
            input_txt = act.get("input_text")
            scroll_dir = act.get("scroll_direction")
            key_name = act.get("key_name")
        else:
            act_type = act.action_type.name if hasattr(act.action_type, 'name') else str(act.action_type)
            target_idx = act.target_element_index
            coords = act.coordinates
            input_txt = act.input_text
            scroll_dir = act.scroll_direction
            key_name = act.key_name

        # 基础描述: "1. TYPE"
        line = f"Step {i+1}: {act_type}"
        
        # 补充目标信息
        if target_idx is not None:
            line += f" -> Target Index [{target_idx}]"
        elif coords:
            line += f" -> Coords {coords}"
            
        # 补充 Payload 信息
        if input_txt:
            line += f" | Input: '{input_txt}'"
        if scroll_dir:
            line += f" | Dir: {scroll_dir}"
        if key_name:
            line += f" | Key: {key_name}"
            
        summary_lines.append(line)
    
    return "\n".join(summary_lines)
    
def action_gen(task, cur_goal, d, llm, action_history, dump_tree, shot_path) -> GUIAction:
    ui_elements = dump_tree
    image_url = encode_image_to_url(shot_path)

    # --- 关键步骤：生成简练的历史摘要 ---
    history_summary = summarize_history(action_history)

    # =================================================================
    # [Fix] 兼容性处理：cur_goal 可能是 Pydantic 对象，也可能是 Replan 后的 Dict
    # =================================================================
    if hasattr(cur_goal, 'model_dump_json'):
        # Pydantic 对象
        goal_json_str = cur_goal.model_dump_json()
    elif isinstance(cur_goal, dict):
        # 字典 (Replan 后)
        goal_json_str = json.dumps(cur_goal, ensure_ascii=False)
    else:
        # 兜底
        goal_json_str = str(cur_goal)

    # --- System Prompt: 全局去重策略 ---
    system_prompt = """
    You are the Action Executor for a GUI Agent.

    Your Mission:
    Map the "Current Sub-goal" to a specific, effective GUI operation.

    ### GLOBAL ANTI-REPETITION PROTOCOL (ZERO TOLERANCE):

    1. **ANALYZE OUTCOMES, NOT JUST ACTIONS**: 
    - Read the `[⚠️ HISTORY OF FAILED ATTEMPTS]` below.
    - If an action in history resulted in "State UNCHANGED" or "No effect", **that specific strategy is dead**.
    - **DO NOT** try to "fix" a failed click by just moving the coordinates slightly (e.g., from 500,500 to 505,505). If the region was non-interactive, the whole region is dead.

    2. **SEMANTIC DISTINCTNESS**:
    - Your next action must be **semantically different** from the failed history.
    - *Bad:* History says "Click Submit (failed)". New Action: "Click Submit again".
    - *Good:* History says "Click Submit (failed)". New Action: "Scroll down to check for validation errors" OR "Click input field to re-trigger validation".

    3. **CHECK EFFECTIVENESS (Self-Correction)**: 
    - If the goal is "Type text", look at the Screenshot. Is the text ALREADY there? If yes, **DO NOT TYPE**. Output `action_type="wait"`.
    - If the goal is "Open Menu", look at the Screenshot. Is the menu ALREADY open? If yes, proceed to the next logical step, do not click the menu button again.

    ### GROUNDING RULES:
    - **Priority**: Use `target_element_index` (DOM ID) whenever possible.
    - **Fallback**: Use `coordinates` ONLY if the element is not in the DOM or requires a specific spatial interaction.
    """

    # --- User Prompt: 强化历史的“负面”权重 ---

    user_prompt = f"""
    [Global Context]
    User Task: "{task}"

    [🎯 Current Sub-goal & Constraints]
    "{goal_json_str}"
    *(Note: If this goal contains "DO NOT" instructions, you MUST strictly obey them.)*

    [Perception Data]
    1. UI Layout: {json.dumps(ui_elements, indent=2)}
    2. Screenshot: Attached.

    [⚠️ HISTORY OF FAILED ATTEMPTS]
    (The following actions were attempted but failed to progress the state. **DO NOT REPEAT THEM.**)
    -----------------------------------------------------
    {history_summary}
    -----------------------------------------------------

    [Decision Step]
    1. **Memory Check**: Read the history above. Identify which strategies have failed.
    2. **Strategy Shift**: Explain in your `reasoning` why your NEW action is strictly different from the failed attempts.
    3. **Generate**: Output the next UNIQUE action.
    """

    request = LLMRequest(
        system=system_prompt,
        user=user_prompt,
        images=[image_url],
        response_format=GUIAction
    )

    logging.info(f"Generating action. History length: {len(action_history)}")
    response = llm.vision.generate(request)
    
    try:
        # 适配 Wrapper 返回
        if hasattr(response, 'parsed') and response.parsed:
            result = response.parsed
        elif hasattr(response, 'raw') and hasattr(response.raw.choices[0].message, 'parsed'):
            result = response.raw.choices[0].message.parsed
        else:
            # Fallback for raw text response
            print(f"Warning: Raw response content: {response}")
            return None
        
        # =========================================================================
        # 核心工程保险 (Engineering Safety Net): Index -> Coordinates 解析器
        # =========================================================================
        
        # 只有当模型选择了具体的 Index，我们才介入计算
        if result.target_element_index is not None:
            idx = result.target_element_index
            
            # 1. 在 dump_tree 中查找对应的元素
            target_el = next((e for e in ui_elements if e.get("index") == idx), None)
            
            if target_el:
                # 2. 找到了元素，尝试解析 bounds
                if "bounds" in target_el:
                    bounds_str = target_el["bounds"]
                    # 正则提取四个数字: [x1, y1][x2, y2] -> [x1, y1, x2, y2]
                    coords = re.findall(r"\d+", bounds_str)
                    
                    if len(coords) == 4:
                        x1, y1, x2, y2 = map(int, coords)
                        
                        # 3. 计算几何中心
                        center_x = (x1 + x2) // 2
                        center_y = (y1 + y2) // 2
                        
                        # 4. 强制覆盖/填充 coordinates
                        # 无论 LLM 原本填了什么坐标（或者没填），都以这里的计算为准
                        result.coordinates = [center_x, center_y]
                        
                        logging.info(f"[Auto-Correction] Mapped Index {idx} ({target_el.get('class')}) "
                                     f"to Center [{center_x}, {center_y}]. "
                                     f"Bounds: {bounds_str}")
                    else:
                        logging.warning(f"[ActionGen] Bounds format error for index {idx}: {bounds_str}")
                else:
                    logging.warning(f"[ActionGen] Element {idx} found but has no 'bounds'.")
            else:
                logging.warning(f"[ActionGen] LLM selected index {idx}, but it does not exist in the current UI Layout.")
        
        elif result.action_type in [ActionType.CLICK, ActionType.TYPE, ActionType.LONG_CLICK]:
             if not result.coordinates:
                 logging.warning("[ActionGen] LLM generated CLICK/TYPE action without Target Index or Coordinates.")

    except AttributeError:
        logging.error("Critical Error: Failed to parse LLM response into GUIAction object.")
        return None
    except Exception as e:
        logging.error(f"Unexpected error in action_gen: {e}")
        return None

    return result