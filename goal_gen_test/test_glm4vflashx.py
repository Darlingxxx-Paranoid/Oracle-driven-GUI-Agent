import os
import base64
import json
import re
from openai import OpenAI
from DataStructure.goal import GlobalGoalDecomposition

# --- 配置 ---
ZHIPU_API_KEY = "16cd6120af24448bbf5aee83a414fd68.Z5M646GezeAIK6PM"  # 记得替换
ZHIPU_BASE_URL = "https://open.bigmodel.cn/api/paas/v4/"

def encode_image_to_base64_url(image_path):
    with open(image_path, "rb") as image_file:
        base64_data = base64.b64encode(image_file.read()).decode('utf-8')
        return f"data:image/png;base64,{base64_data}"

def extract_json_from_text(text):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"```json\s*(.*?)\s*```", text, re.DOTALL)
        if match:
            return json.loads(match.group(1))
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise ValueError("无法解析 JSON")

def main():
    client = OpenAI(
        api_key=ZHIPU_API_KEY,
        base_url=ZHIPU_BASE_URL
    )
    
    task = "Send a email to 221240051@smail.nju.edu.cn to notice the meeting at 2026-01-17 14:00 using Gmail"
    image_path = "data/1768552784.png"
    
    if not os.path.exists(image_path):
        print(f"错误: 找不到文件 {image_path}")
        return

    image_data_url = encode_image_to_base64_url(image_path)

    # --- 核心修改：构建一个直观的 JSON 模板 ---
    # 不要使用 model_json_schema()，因为 GLM-4V 容易被 $defs 搞晕
    json_template = """
{
  "user_intent_analysis": "Briefly analyze what the user wants to do.",
  "complexity_assessment": "MULTI_STEP_LINEAR", 
  "sub_goal_roadmap": [
    {
      "step_index": 1,
      "sub_goal_description": "Describe the first step...",
      "expected_outcome_summary": "Describe visual confirmation...",
      "function_category": "NAVIGATION"
    },
    {
      "step_index": 2,
      "sub_goal_description": "Describe the second step...",
      "expected_outcome_summary": "...",
      "function_category": "INTERACTION"
    }
  ]
}

Available Enums:
- complexity_assessment: [SIMPLE_SINGLE_STEP, MULTI_STEP_LINEAR, COMPLEX_BRANCHING]
- function_category: [NAVIGATION, SEARCH, FORM_FILLING, INTERACTION, CONFIRMATION, DATA_EXTRACTION]
"""

    system_prompt = f"""
You are the Global Planner for a GUI Agent.

Your Goal:
Decompose the user's high-level instruction into a strategic "Functional Sub-goal Roadmap".

Principles:
1. Strategy First: Do not generate atomic actions. Focus on functional milestones.
2. Outcome Oriented: Provide a clear 'expected_outcome_summary' for each step.
3. **JSON ONLY**: You must output a valid JSON object filling the template below. Do not output the schema definition itself.

[TARGET JSON FORMAT]
{json_template}
"""

    user_prompt = f"""
[Context]
The user has provided an initial screenshot of the GUI application.
User Task: "{task}"

[Instruction]
Based on the provided screenshot and the task, generate the semantic milestones ($M$).
Output ONLY the JSON string.
"""

    print(f"正在通过 OpenAI SDK 调用 GLM-4V...")

    try:
        response = client.chat.completions.create(
            model="glm-4.6v-flashx", 
            messages=[
                {
                    "role": "system", 
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": user_prompt
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": image_data_url
                            }
                        }
                    ]
                }
            ],
            temperature=0.01,
            max_tokens=4096 
        )
    except Exception as e:
        print(f"请求失败: {e}")
        return

    raw_content = response.choices[0].message.content
    print("\n--- 原始返回 ---")
    print(raw_content[:100] + "...")

    try:
        json_data = extract_json_from_text(raw_content)
        # Pydantic 验证依然保留，确保格式正确
        result_obj = GlobalGoalDecomposition.model_validate(json_data)
        
        output_file = "data/goal_glm4.6V-flash.json"
        os.makedirs(os.path.dirname(output_file), exist_ok=True)

        with open(output_file, "w", encoding="utf-8") as f:
            f.write(result_obj.model_dump_json(indent=2))
            
        print(f"\n成功！结果已保存至 {output_file}")

    except Exception as e:
        print(f"\n数据解析失败: {e}")
        print("请检查原始返回内容，可能需要手动微调 Prompt。")

if __name__ == "__main__":
    main()