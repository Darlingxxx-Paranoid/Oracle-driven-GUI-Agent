from LLMService.client_factory import LLMService
from LLMService.types import LLMRequest
from utils.utils import encode_image_to_url
from DataStructure.replan import RePlanResponse, RePlanDecision 
import json

def replan_gen(task, llm, cur_goal, action_history, dump_tree, shot_path):
    
    image_url = encode_image_to_url(shot_path)

    # --- 2. Prompt 设计 (Planner 视角) ---
    
    system_prompt = """
    You are the **Strategic Planner & Debugger** for a GUI Agent.
    The Execution Layer has failed to achieve the "Current Sub-goal". 
    Your job is to perform a Root Cause Analysis using the Screenshot and History, then generate a structured fix.

    ### 1. DIAGNOSIS PROTOCOL (Classify the Failure)

    * **Type A: VIEW_OBSTRUCTED (Physical Blockage)**
        * *Symptom:* Target is covered by Keyboard, Popup, Dropdown, or is off-screen.
        * *Decision:* **INSERT_PREREQUISITE**
        * *Fix:* Add steps to remove the obstruction (e.g., "Close keyboard", "Dismiss popup").

    * **Type B: CONTEXT_MISMATCH (Logical Prerequisite Missing)**
        * *Symptom:* We are on the wrong page, or need to log in first, or need to expand a menu.
        * *Decision:* **INSERT_PREREQUISITE**
        * *Fix:* Add steps to navigate to the correct state.

    * **Type C: NO_STATE_CHANGE / STUCK (Ineffective Action)**
        * *Symptom:* The agent clicked/scrolled, but the screenshot didn't change. The strategy is wrong.
        * *Decision:* **CHANGE_APPROACH**
        * *Fix:* Do NOT add steps. Instead, issue a **STRICT PROHIBITION** to prevent the agent from trying the same useless action again.

    ### 2. OUTPUT RULES (CRITICAL)

    #### CASE 1: If Decision is `INSERT_PREREQUISITE`
    * **`revised_plan`**: MUST contain **ONLY the new preparatory steps**.
        * 🔴 **CRITICAL RULE**: **DO NOT include the original failing goal in this list.** * *Reason:* The system will automatically push the original goal back onto the stack *after* your new steps.
        * *Bad:* `[{"desc": "Close Keyboard"}, {"desc": "Fill Subject (Original Goal)"}]`
        * *Good:* `[{"desc": "Close Keyboard"}]`
    * **`forbidden_guidance`**: Leave this field `null` (or empty string). We don't need bans when changing tasks.

    #### CASE 2: If Decision is `CHANGE_APPROACH`
    * **`revised_plan`**: MUST be an empty list `[]`.
    * **`forbidden_guidance`**: **MANDATORY FIELD**.
        * You must generate a strict **"DO NOT"** command based on the failure history.
        * *Format:* Start with "DO NOT". Be specific about coordinates or action types.
        * *Example:* "DO NOT click the top header area (y < 300) again. DO NOT use the 'Scroll' action."

    ### 3. VISUAL ANALYSIS
    * **Ignore the DOM tree if it contradicts the screenshot.** * Trust the **Screenshot** to identify popups, keyboards, or overlapping elements that caused the failure.
    """

    user_prompt = f"""
    [Global Context]
    User Task: "{task}"

    [Problematic Sub-goal]
    The agent got stuck trying to: 
    {json.dumps(cur_goal, indent=2)}

    [Execution Evidence]
    History of Failed Attempts: 
    {json.dumps(action_history, indent=2)}

    [Visual Evidence]
    Screenshot: Attached. 
    (Instruction: Look closely at the screenshot. Is there a popup? Is the keyboard blocking the view? Did the previous clicks hit a dead zone?)

    [Instruction]
    Based on the analysis, provide the `RePlanResponse`.
    1. If you see an obstruction/precondition issue -> Use **INSERT_PREREQUISITE** (and provide ONLY the fix steps).
    2. If the goal is correct but the action failed -> Use **CHANGE_APPROACH** (and fill `forbidden_guidance` to ban the failed action).
    """

    request = LLMRequest(
        system=system_prompt,
        user=user_prompt,
        images=[image_url],
        response_format=RePlanResponse 
    )

    response = llm.vision.generate(request)
    
    try:
        result: RePlanResponse = response.raw.choices[0].message.parsed
    except AttributeError:
        print(f"Error parsing response: {response}")
        return None

    # --- 3. 后处理逻辑 (Double-Check) ---
    # 即使 Prompt 说了，LLM 偶尔也会犯错，我们在代码层强制兜底
    
    if result.decision == RePlanDecision.CHANGE_APPROACH:
        # 规则：CHANGE_APPROACH 不允许生成 revised_plan
        result.revised_plan = []
        
    elif result.decision == RePlanDecision.INSERT_PREREQUISITE:
        # 规则：不需要包含当前的 goal
        # 简单的启发式检查：如果 LLM 还是把当前目标加到了末尾，我们可以尝试移除它
        # (这里假设 cur_goal 是字典，我们对比 description)
        if result.revised_plan:
            last_step = result.revised_plan[-1]
            # 如果生成的最后一步描述和当前失败的目标描述过于相似，可以移除（可选）
            # 这里为了安全起见，主要依赖 Prompt 的约束，不做激进的自动删除，
            # 除非你有明确的语义相似度计算工具。
            pass

    return result