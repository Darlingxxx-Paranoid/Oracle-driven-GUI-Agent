from LLMService.client_factory import LLMService
from LLMService.types import LLMRequest,LLMResponse
from utils.utils import encode_image_to_url
from DataStructure.action import GUIAction
import json
import os

def main():
    llm_service = LLMService()
    
    # --- 1. 上下文构建 (模拟 Runtime 时的状态) ---
    global_task = "Send a email to 221240051@smail.nju.edu.cn to notice the meeting at 2026-01-17 14:00 using Gmail"
    
    # 当前专注的子目标 (由 Global Planner 生成)
    current_sub_goal = {
      "sub_goal_description": "Fill in a clear subject indicating a meeting notice (e.g., 'Meeting Notice: 2026-01-17 14:00').",
      "expected_outcome_summary": "Email subject is filled with a meeting notice subject.",
      "function_category": "FORM_FILLING"
    }
    
    # 历史轨迹
    action_history=[]
    last_action_path=os.path.join(os.getcwd(),"data\\action.json")
    if os.path.exists(last_action_path):
        with open(last_action_path, "r", encoding="utf-8") as f:
            # 直接加载为列表
            action_history = json.load(f)

    # 模拟清洗后的 UI 树 (Pruned XML)
    xml_path="data/3.json"
    with open(xml_path, 'r') as f:
        ui_elements = json.load(f)

    # 读取文件
    image_path = os.path.join(os.getcwd(),"data","3.png")
    image_url=encode_image_to_url(image_path)

    system_prompt = """
    You are the Action Executor for a GUI Agent.
    
    Your Role:
    Translate the "Current Sub-goal" into a specific, atomic GUI operation (Click, Type, Scroll) based on the Screenshot and UI Layout.
    
    Operational Rules:
    1. **Coordinate Precision**: The UI Layout provides bounds `[x1,y1][x2,y2]`. If you select an element, calculate its center `[(x1+x2)/2, (y1+y2)/2]`.
    2. **Visual Grounding**: Use the screenshot to verify visibility.
    3. **Output Format**: Output structured JSON strictly following `GUIAction`.
    
    CRITICAL ANTI-LOOPING POLICY (MUST READ):
    1. **Check Execution History**: Look at the `last_action`. 
       - If the last action was `SCROLL` (UP/DOWN), **you are strictly FORBIDDEN from generating another SCROLL action immediately** unless you are 100% certain the UI has drastically changed to reveal the target.
       - If you have scrolled and the target is still not perfectly visible, **DO NOT SCROLL AGAIN**. Instead, try to `CLICK` the best guess coordinate or `TYPE` if an input field is likely there.
    2. **Bias for Action**: It is better to attempt a `CLICK` or `TYPE` on a potential target than to `SCROLL` endlessly.
    3. **Fallback**: If you cannot find the exact element but see a relevant container, try clicking the center of that container.
    """
   
    user_prompt = f"""
    [Global Context]
    User Task: "{global_task}"
    Target Sub-goal: "{json.dumps(current_sub_goal)}"

    [Perception]
    (The Model sees the current state primarily)
    1. UI Layout: 
    {json.dumps(ui_elements, indent=2)}
    2. Screenshot: Attached.

    [CRITICAL HISTORY CHECK]
    The following actions have ALREADY been performed. 
    DO NOT REPEAT THEM unless the state has clearly changed.
    Last actions:
    {json.dumps(action_history, indent=2)}
    
    {history_warning} 

    [Instruction]
    Based on the Perception AND the History Check above:
    1. First, explain why the previous action {action_history[-1]['action_type'] if action_history else 'None'} did not complete the goal.
    2. Then, generate the NEXT steps.
    """

    request=LLMRequest(
        system=system_prompt,
        user=user_prompt,
        images=[image_url],
        response_format=GUIAction
    )

    response = llm_service.vision.generate(request)
    try:
        result = response.raw.choices[0].message.parsed
    except AttributeError:
        print("错误：请检查 LLMResponse 的属性以找到 parsed 对象。")
        print(f"当前 response 类型: {type(response)}")
        print(f"当前 response 内容: {response}")
        return

    # --- 保存逻辑 ---
    output_file = "data/action2.json"
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    output_list = [result.model_dump()]
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(output_list, f, indent=2, ensure_ascii=False)
        
    print(f"Goal saved to {output_file}")
    
    

if __name__ == "__main__":
    main()

