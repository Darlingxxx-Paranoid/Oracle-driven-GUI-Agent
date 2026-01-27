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
    The Execution Layer has failed. Your job is to perform a Root Cause Analysis and generate a fix.

    ### DIAGNOSIS PROTOCOL:

    1. **Analyze State Change**: Compare the last actions in history with the current screenshot.
    2. **Classify the Failure**:

    **Type A: EXECUTION_STUCK (Phantom Click / Ineffective Action)**
    - Symptom: The agent is trying to perform the action, but the screen isn't changing (e.g., clicking a non-interactive coordinate, scrolling a locked view).
    - Fix: **CHANGE_APPROACH**. We need to force the agent to stop repeating the same ineffective action.
    
    **Type B: STATE_OBSTRUCTED (Popup / Keyboard / Wrong Page)**
    - Symptom: The target is covered, or the agent is on the wrong page/tab.
    - Fix: **INSERT_PREREQUISITE**. We need to clean up the UI state before the original goal is possible.

    **Type C: GOAL_AMBIGUOUS**
    - Symptom: The goal "Fill Form" is too complex to be done in one step.
    - Fix: **SPLIT_SUBGOAL**. Break it down.

    ### OUTPUT RULES (CRITICAL):

    **CASE 1: If decision is 'CHANGE_APPROACH'**
    - **Objective**: The current sub-goal is correct, but the execution method was wrong.
    - **`forbidden_guidance`**: MANDATORY. You must generate a **STRICT NEGATIVE CONSTRAINT**.
    - Format: Must start with **"DO NOT"**.
    - Content: Ban the specific coordinate area or action type that failed.
    - *Good*: "DO NOT click the top toolbar area (y < 200) again. DO NOT use SCROLL."
    - *Bad*: "Try clicking the button." (This is advice, not a ban)
    - **`revised_plan`**: MUST be an empty list [].

    **CASE 2: If decision is 'INSERT_PREREQUISITE' or 'SPLIT_SUBGOAL'**
    - **Objective**: The current sub-goal cannot be executed yet.
    - **`revised_plan`**: MANDATORY. Provide the missing preparatory steps.
    - **DO NOT** include the original failing goal. The system will auto-retry it later.
    - Example: If failing to type because keyboard is covering input -> Plan: `[{"sub_goal_description": "Hide keyboard"}]`.
    - **`forbidden_guidance`**: Leave NULL. (New goals don't need old bans).

    **CASE 3: If decision is 'MARK_IMPOSSIBLE'**
    - Give up on this sub-goal entirely.
    """

    user_prompt = f"""
    [Global Context]
    User Task: "{task}"

    [Problematic Sub-goal]
    The agent got stuck trying to: 
    {json.dumps(cur_goal, indent=2)}

    [Execution Evidence]
    History: {json.dumps(action_history, indent=2)}

    [Visual Evidence]
    Screenshot: Attached. 
    (Analyze the screenshot: Does the UI state match the goal? Are there obstructions like popups/keyboards? Did the previous actions cause any visual change?)

    [Instruction]
    Provide the diagnosis and the structured RePlanResponse.
    1. Determine the `failure_archetype` based on the Evidence.
    2. Choose the strategy (`decision`).
    3. If `CHANGE_APPROACH`: Write a strict `forbidden_guidance` ("DO NOT...").
    4. If `INSERT_PREREQUISITE`: Write the `revised_plan`.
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