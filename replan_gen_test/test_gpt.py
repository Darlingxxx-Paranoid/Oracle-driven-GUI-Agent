from LLMService.client_factory import LLMService
from LLMService.types import LLMRequest
from utils.utils import encode_image_to_url
from DataStructure.replan import RePlanResponse
import json
import os

def main():
    llm_service = LLMService()
    
    # --- 1. 上下文构建 ---
    global_task = "Send a email to 221240051@smail.nju.edu.cn to notice the meeting at 2026-01-17 14:00 using Gmail"
    
    # 当前卡住的子目标
    failed_sub_goal = {
        "sub_goal_description": "Fill in a clear subject indicating a meeting notice.",
        "expected_outcome_summary": "Email subject is filled.",
        "function_category": "FORM_FILLING"
    }
    
    action_history = []
    action_path = os.path.join(os.getcwd(), "data", "action.json")
    if os.path.exists(action_path):
        with open(action_path, "r", encoding="utf-8") as f:
            action_history = json.load(f)
    else:
        print("Warning: No action history found. Simulating empty history.")

    # UI 状态
    xml_path = "data/3.json"
    with open(xml_path, 'r') as f:
        ui_elements = json.load(f)

    # 截图
    image_path = os.path.join(os.getcwd(), "data", "3.png")
    image_url = encode_image_to_url(image_path)

    # --- 2. Prompt 设计 (Planner 视角) ---
    
    system_prompt = """
    You are the **Strategic Planner & Debugger** for a GUI Agent.
    The Execution Layer has failed or stagnated. Your job is to perform a **Root Cause Analysis** and generate a fix.

    ### DIAGNOSIS PROTOCOL (How to analyze the failure):
    
    Step 1: **Analyze State Change (History vs Current)**
    - Look at the last 3 actions in `Execution History`.
    - Compare them with the `Current Perception` (Screenshot/UI).
    - **Critical Question:** Did the screen change as expected after the last action?
    
    Step 2: **Classify the Failure (Identify the Archetype)**
    
    **Type A: The "View Obstruction" (VIEW_OBSTRUCTED)**
    - *Symptom:* The agent is trying to Reach/Scroll to a target, but fails repeatedly.
    - *Visual Cue:* There is an overlay, a popup, a keyboard, or a **temporary list** (like suggestions/dropdowns) occupying screen space.
    - *Generalized Fix:* The plan implies interacting with the layer *behind* the obstruction. You must first **Dismiss** or **Resolve** the obstruction (e.g., Select an item, Click Close, Tap Outside).
    
    **Type B: The "Phantom Action" (NO_STATE_CHANGE)**
    - *Symptom:* The agent clicked/scrolled, but the screenshot is identical to the previous step.
    - *Generalized Fix:* The element might be non-interactive or the coordinates were slightly off. Do not repeat the same action. **Change Approach** (e.g., Use Search instead of Scroll, click the parent container).
    
    **Type C: The "Context Mismatch" (CONTEXT_MISMATCH)**
    - *Symptom:* The sub-goal (e.g., "Click Save") is impossible because the "Save" button doesn't exist on this page.
    - *Generalized Fix:* We are missing steps. **Insert Prerequisite** (e.g., "Navigate to Settings first").
    
    ### INSTRUCTION FOR RE-PLANNING:
    
    1. **Do not trust the current plan.** If it failed twice, it's wrong.
    2. **Focus on the Blocker.** If something is covering the work area, dealing with that "covering element" is your new Priority #1.
    3. **Actionability.** The new sub-goals must be atomic and immediately executable on the *Current* screen.
    """
    
    user_prompt = f"""
    [Global Context]
    User Task: "{global_task}"
    
    [Problematic Sub-goal]
    The agent got stuck trying to achieve: 
    {json.dumps(failed_sub_goal, indent=2)}
    
    [Execution Evidence]
    The agent performed these actions but FAILED to progress:
    {json.dumps(action_history, indent=2)}
    
    [Current Perception]
    1. UI Layout (Snippet): {json.dumps(ui_elements, indent=2)[:2000]}... (truncated for brevity)
    2. Screenshot: Attached.
    
    [Instruction]
    Analyze why the history shows failure. 
    output a strictly structured JSON re-plan decision.
    """

    request = LLMRequest(
        system=system_prompt,
        user=user_prompt,
        images=[image_url],
        response_format=RePlanResponse  # 这里的格式非常关键
    )

    print("Thinking (Re-planning)...")
    response = llm_service.vision.generate(request)
    
    try:
        result = response.raw.choices[0].message.parsed
    except AttributeError:
        print(f"Error parsing response: {response}")
        return

    # --- 3. 结果处理与保存 ---
    print(f"\n--- Re-Plan Result ---")
    
    
    # 保存 Re-plan 结果
    output_file = "data/replan_result.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(result.model_dump(), f, indent=2, ensure_ascii=False)
    print(f"\nSaved to {output_file}")

if __name__ == "__main__":
    main()