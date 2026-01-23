import json
import os
import re
from openai import OpenAI
from utils.utils import encode_image_to_url

# --- 配置区 ---
ZHIPU_API_KEY = "16cd6120af24448bbf5aee83a414fd68.Z5M646GezeAIK6PM"
BASE_URL = "https://open.bigmodel.cn/api/paas/v4/"
MODEL_NAME = "glm-4.6v"  # 使用适合的视觉模型版本

# --- 辅助函数 ---
def extract_json_from_response(content: str):
    """从 Markdown 代码块或纯文本中提取 JSON"""
    try:
        # 优先匹配 ```json ... ```
        pattern = r"```json(.*?)```"
        match = re.search(pattern, content, re.DOTALL)
        if match:
            json_str = match.group(1).strip()
        else:
            # 其次匹配最外层的 {}
            start = content.find("{")
            end = content.rfind("}") + 1
            if start != -1 and end != -1:
                json_str = content[start:end]
            else:
                json_str = content
        return json.loads(json_str)
    except Exception as e:
        print(f"JSON 解析失败: {e}")
        return None

def main():
    # 1. 初始化客户端
    client = OpenAI(api_key=ZHIPU_API_KEY, base_url=BASE_URL)

    # 2. 准备上下文数据
    global_task = "Send a email to 221240051@smail.nju.edu.cn to notice the meeting at 2026-01-17 14:00 using Gmail"
    
    failed_sub_goal = {
      "sub_goal_description": "Enter the email subject and body content mentioning the meeting at 2026-01-17 14:00",
      "expected_outcome_summary": "Email subject and body are filled with appropriate meeting notification content",
      "function_category": "FORM_FILLING"
    }
    
    # 读取历史 Action
    action_history = []
    action_path = os.path.join(os.getcwd(), "data", "action.json")
    if os.path.exists(action_path):
        with open(action_path, "r", encoding="utf-8") as f:
            action_history = json.load(f)
    else:
        print("Warning: action.json not found, utilizing empty history.")

    # UI 布局 (截取前段以节省 Token)
    xml_path = "data/3.json"
    ui_elements_snippet = "[]"
    if os.path.exists(xml_path):
        with open(xml_path, 'r', encoding="utf-8") as f:
            data = json.load(f)
            ui_elements_snippet = json.dumps(data, indent=2)[:2000] + "..."

    # 图片处理
    image_path = os.path.join(os.getcwd(), "data", "3.png")
    image_url = encode_image_to_url(image_path)

    # 3. 构建 Prompt
    # 核心修改：JSON Example 严格匹配 SubGoalStep 定义
    system_prompt = """
    You are the **Strategic Planner & Debugger** for a GUI Agent.
    The Execution Layer has reported a **STAGNATION** (stuck) or **FAILURE**.
    
    Your Task: Perform a Root Cause Analysis and Re-plan.

    ### DIAGNOSIS PROTOCOL (How to analyze the failure):
    
    Step 1: **Analyze State Change**
    - Compare `Execution History` (Past Actions) with `Current Perception` (Screenshot).
    - Did the screen change as expected?
    
    Step 2: **Classify the Failure (Identify the Archetype)**
    
    **Type A: VIEW_OBSTRUCTED (The "Focus Trap")**
    - *Symptom:* Agent tries to Scroll/Click, but fails. A **Dropdown / Suggestion List / Keyboard** is visible.
    - *Fix:* `INSERT_PREREQUISITE` to dismiss the overlay (e.g., "Select the suggestion", "Click Done").
    
    **Type B: NO_STATE_CHANGE (The "Phantom Action")**
    - *Symptom:* Repeated actions (e.g., Scroll) result in identical screenshots.
    - *Fix:* `CHANGE_APPROACH` (e.g., Use Search instead of Scroll).
    
    **Type C: CONTEXT_MISMATCH**
    - *Symptom:* Target element does not exist on this page.
    - *Fix:* `INSERT_PREREQUISITE` (Navigation).

    ### OUTPUT FORMAT
    You must output a strictly valid JSON object following this structure:
    ```json
    {
        "failure_archetype": "VIEW_OBSTRUCTED", // Enum: NO_STATE_CHANGE, VIEW_OBSTRUCTED, CONTEXT_MISMATCH, GOAL_TOO_BROAD
        "reasoning": "Detailed analysis of why the history actions failed given the screenshot. E.g. The dropdown list is blocking the scroll view.",
        "decision": "INSERT_PREREQUISITE", // Enum: INSERT_PREREQUISITE, SPLIT_SUBGOAL, CHANGE_APPROACH, MARK_IMPOSSIBLE
        "revised_plan": [
            {
                "step_index": 1,
                "sub_goal_description": "Click the first suggestion in the dropdown list to confirm the input.",
                "expected_outcome_summary": "The dropdown disappears and the input field is populated.",
                "function_category": "INTERACTION" // Options: NAVIGATION, FORM_FILLING, INTERACTION, INFORMATION_RETRIEVAL
            },
            {
                "step_index": 2,
                "sub_goal_description": "Type the subject into the Subject field.",
                "expected_outcome_summary": "Subject field contains the text.",
                "function_category": "FORM_FILLING"
            }
        ]
    }
    ```
    """

    user_prompt_text = f"""
    [Global Context]
    User Task: "{global_task}"
    
    [Problematic Sub-goal]
    Target: "{json.dumps(failed_sub_goal)}"
    
    [Execution Evidence]
    History (The agent failed here):
    {json.dumps(action_history, indent=2)}
    
    [Current Perception]
    1. UI Layout Snippet: {ui_elements_snippet}
    2. Screenshot: Attached.
    
    [Instruction]
    Analyze the history. Why is it failing? 
    Is there a dropdown or list blocking the view?
    Generate the JSON response.
    """

    messages = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": user_prompt_text},
                {"type": "image_url", "image_url": {"url": image_url}}
            ]
        }
    ]

    print(f"Calling ZhipuAI ({MODEL_NAME}) for Re-Planning...")
    
    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            temperature=0.1, # 保持冷静，避免幻觉
            max_tokens=4096
        )
        
        raw_content = response.choices[0].message.content
        # print(f"Raw Output: {raw_content}\n")

        # 4. 解析与保存 (不再进行 Pydantic 校验，直接存)
        result_dict = extract_json_from_response(raw_content)
        
        if result_dict:

            
            # 保存结果
            output_file = "data/replan_result_glm.json"
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(result_dict, f, indent=2, ensure_ascii=False)
            print(f"\nSaved to {output_file}")
            
        else:
            print("Failed to extract JSON from response.")

    except Exception as e:
        print(f"API Error: {e}")

if __name__ == "__main__":
    main()