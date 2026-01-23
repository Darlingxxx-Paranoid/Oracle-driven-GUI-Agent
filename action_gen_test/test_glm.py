import json
import os
import re
from openai import OpenAI  # 引入标准 OpenAI 客户端
from utils.utils import encode_image_to_url
from DataStructure.action import GUIAction

# 配置智谱 AI 的 Key 和 Base URL
ZHIPU_API_KEY = "16cd6120af24448bbf5aee83a414fd68.Z5M646GezeAIK6PM"
BASE_URL = "https://open.bigmodel.cn/api/paas/v4/"

def extract_json_from_response(content: str):
    """
    辅助函数：从 LLM 返回的 Markdown 文本中提取 JSON 字符串
    """
    try:
        # 尝试寻找 ```json ... ``` 代码块
        pattern = r"```json(.*?)```"
        match = re.search(pattern, content, re.DOTALL)
        if match:
            json_str = match.group(1).strip()
        else:
            # 如果没有代码块，尝试直接寻找 {}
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
    # --- 1. 初始化 OpenAI 客户端 (连接智谱后台) ---
    client = OpenAI(
        api_key=ZHIPU_API_KEY,
        base_url=BASE_URL
    )

    # --- 2. 上下文构建 ---
    global_task = "Send a email to 221240051@smail.nju.edu.cn to notice the meeting at 2026-01-17 14:00 using Gmail"
    
    current_sub_goal = {
      "sub_goal_description": "Fill in a clear subject indicating a meeting notice (e.g., 'Meeting Notice: 2026-01-17 14:00').",
      "expected_outcome_summary": "Email subject is filled with a meeting notice subject.",
      "function_category": "FORM_FILLING"
    }
    
    # --- 修改点 1：历史轨迹处理 (防止嵌套列表) ---
    action_history = []
    last_action_path=os.path.join(os.getcwd(),"data\\action.json")
    if os.path.exists(last_action_path):
        with open(last_action_path, "r", encoding="utf-8") as f:
            # 直接加载为列表
            action_history = json.load(f)
            

    # UI 树读取
    xml_path = "data/3.json"
    ui_elements = []
    if os.path.exists(xml_path):
        with open(xml_path, 'r', encoding="utf-8") as f:
            ui_elements = json.load(f)
    else:
        print("Warning: UI JSON file not found.")

    # 图片处理
    image_path = os.path.join(os.getcwd(),"data","3.png")
    image_url = encode_image_to_url(image_path) 

    # --- 3. Prompt 构建 ---
    system_prompt="""
    You are the Action Executor for a GUI Agent.
    
    Your Role:
    Translate the "Current Sub-goal" into a specific, atomic GUI operation (Click, Type, Scroll) based on the Screenshot and UI Layout.
    
    Operational Rules:
    1. **Coordinate Precision**: The UI Layout provides bounds `[x1,y1][x2,y2]`. If you select an element, calculate its center `[(x1+x2)/2, (y1+y2)/2]`.
    2. **Visual Grounding**: Use the screenshot to verify visibility.
    
    CRITICAL ANTI-LOOPING POLICY (MUST READ):
    1. **Check Execution History**: Look at the `last_action`. 
       - If the last action was `SCROLL` (UP/DOWN), **you are strictly FORBIDDEN from generating another SCROLL action immediately** unless you are 100% certain the UI has drastically changed.
       - If you have scrolled and the target is still not perfectly visible, **DO NOT SCROLL AGAIN**. Instead, try to `CLICK` the best guess coordinate or `TYPE`.
    2. **Bias for Action**: It is better to attempt a `CLICK` or `TYPE` on a potential target than to `SCROLL` endlessly.
    3. **Fallback**: If you cannot find the exact element but see a relevant container, try clicking the center of that container.
    
    **CRITICAL: RESPONSE FORMAT**
    You must output a JSON object strictly following this structure:
    ```json
    {
        "reasoning": "Explain why the previous action failed and why this new action will work...",
        "action_type": "click",  // Options: "click", "type", "scroll", "home", "back"
        "coordinates": [540, 960], // [x, y]
        "input_text": null,      
        "target_description": "Brief description",
        "confidence": 0.9        
    }
    ```
    """

    user_prompt_text = f"""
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
    

    [Instruction]
    Based on the Perception AND the History Check above:
    1. First, explain in `reasoning` why the previous action did not complete the goal.
    2. Then, generate the NEXT steps. Output PURE JSON.
    """
    # --- 4. 发起请求 ---
    messages = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user", 
            "content": [
                {"type": "text", "text": user_prompt_text},
                {
                    "type": "image_url", 
                    "image_url": {
                        "url": image_url
                    }
                }
            ]
        }
    ]

    print("Calling ZhipuAI (GLM-4V)...")
    try:
        response = client.chat.completions.create(
            model="glm-4.6v", # 智谱 GLM-4V
            messages=messages,
            temperature=0.1,
            max_tokens=4096
        )
        
        raw_content = response.choices[0].message.content
        # print(f"Raw Response: {raw_content}") 

        # --- 5. 结果解析与校验 ---
        action_dict = extract_json_from_response(raw_content)
        
        if not action_dict:
            print("错误：无法从 LLM 响应中解析出 JSON。")
            return

        result = GUIAction(**action_dict)

        # --- 6. 修改点 2：保存逻辑 (保存为列表格式) ---
        output_file = "data/action_glm4.6v.json"
        os.makedirs(os.path.dirname(output_file), exist_ok=True)

        # 构造列表：[ {current_action} ]
        # 如果你想把历史记录也累积进去，可以用 output_list = action_history + [result.model_dump()]
        output_list = [result.model_dump()]

        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(output_list, f, indent=2, ensure_ascii=False)
            
        print(f"Action successfully saved to {output_file}")
        print(f"Generated Action: {result.action_type} -> {result.coordinates}")

    except Exception as e:
        print(f"API 请求或处理过程中发生错误: {e}")

if __name__ == "__main__":
    main()