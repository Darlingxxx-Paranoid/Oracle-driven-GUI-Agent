import os
import base64
import json
import re
from openai import OpenAI
from pydantic import BaseModel, Field
from typing import List
from enum import Enum

# --- 1. 定义完全相同的数据结构 (Pydantic) ---
# 保持与 GPT 测试脚本完全一致

class CheckType(str, Enum):
    VISUAL_CHECK = "VISUAL_CHECK"
    CONTENT_CHECK = "CONTENT_CHECK"

class VerificationLogic(str, Enum):
    EXACT_MATCH = "EXACT_MATCH"
    CONTAINS = "CONTAINS"
    IS_VISIBLE = "IS_VISIBLE"
    IS_NOT_VISIBLE = "IS_NOT_VISIBLE"

class OracleConstraint(BaseModel):
    check_type: CheckType = Field(..., description="The type of verification to perform.")
    description: str = Field(..., description="Natural language description of what to verify.")
    target_element: str = Field(..., description="Description of the UI element to inspect (e.g., 'Recipient Input Field').")
    expected_value: str = Field(..., description="The expected text string (for CONTENT_CHECK) or visual state description (for VISUAL_CHECK).")
    verification_logic: VerificationLogic = Field(..., description="The logic used to compare the actual state with the expected value.")

class RuntimeConstraints(BaseModel):
    constraints: List[OracleConstraint] = Field(..., description="A list of specific constraints to verify the sub-goal completion.")

# --- 2. 配置 ---
ZHIPU_API_KEY = "16cd6120af24448bbf5aee83a414fd68.Z5M646GezeAIK6PM" # ⚠️ 请填入你的 Key
ZHIPU_BASE_URL = "https://open.bigmodel.cn/api/paas/v4/"

# --- 3. 辅助函数 ---

def encode_image_to_base64_url(image_path):
    with open(image_path, "rb") as image_file:
        base64_data = base64.b64encode(image_file.read()).decode('utf-8')
        return f"data:image/png;base64,{base64_data}"

def extract_json_from_text(text):
    """鲁棒的 JSON 提取器"""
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

# --- 4. 主逻辑 ---

def main():
    client = OpenAI(
        api_key=ZHIPU_API_KEY,
        base_url=ZHIPU_BASE_URL
    )
    
    # --- 模拟输入 ---
    user_task = "Send a email to 221240051@smail.nju.edu.cn to notice the meeting at 2026-01-17 14:00 using Gmail"
    
    current_sub_goal = {
      "step_index": 3,
      "sub_goal_description": "Enter the recipient's email address (221240051@smail.nju.edu.cn) in the 'To' field",
      "expected_outcome_summary": "Recipient email address is properly entered in the 'To' field of the email composition form",
      "function_category": "FORM_FILLING"
    }
    
    image_path = "data/1768800276.png"
    if not os.path.exists(image_path):
        print(f"Error: {image_path} not found")
        return

    image_data_url = encode_image_to_base64_url(image_path)

    # --- 关键点：生成标准 JSON Schema ---
    # 这确保了 prompt 的输入与 GPT-5.2 接收到的结构定义是数学上等价的
    schema_json = json.dumps(RuntimeConstraints.model_json_schema(), indent=2)

    system_prompt = f"""
You are the **Runtime Constraint Generator** for a GUI Agent.
Your Goal: Translate a high-level "Sub-Goal" into a list of specific, verifiable **Oracle Constraints** based on the current UI context.

**Constraint Generation Principles:**
1. **Data Precision (Crucial)**: If the User Instruction or Sub-Goal contains specific data (e.g., email addresses, dates, amounts), you MUST generate a `CONTENT_CHECK` constraint that strictly verifies this data is present in the UI. Do not use generic descriptions like "the email". Use the EXACT string.
2. **Visual State**: Generate `VISUAL_CHECK` constraints to verify UI state changes (e.g., "Input field is active", "Button is enabled").
3. **JSON Format**: You MUST output strict JSON based on the Schema provided below.

[OUTPUT SCHEMA]
{schema_json}
"""

    user_prompt = f"""
[User Global Instruction]
"{user_task}"

[Current Sub-Goal Being Executed]
{json.dumps(current_sub_goal, indent=2)}

[Task]
Analyze the provided screenshot (assuming the action for this sub-goal has just been performed).
Generate the `RuntimeConstraints` object to verify if this sub-goal was successfully completed.
Output ONLY the JSON string.
"""

    print(f"正在使用 Schema 模式调用 GLM-4.6V...")

    try:
        response = client.chat.completions.create(
            model="glm-4.6v-flashx", # 或 glm-4.6v
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": [
                    {"type": "text", "text": user_prompt},
                    {"type": "image_url", "image_url": {"url": image_data_url}}
                ]}
            ],
            temperature=0.01,
            max_tokens=5000
        )
    except Exception as e:
        print(f"请求失败: {e}")
        return

    raw_content = response.choices[0].message.content
    print("\n--- 原始输出 (Schema Mode) ---")
    print(raw_content)

    try:
        json_data = extract_json_from_text(raw_content)
        result_obj = RuntimeConstraints.model_validate(json_data)
        
        output_file = "data/constraints_glm4.6V-flashx.json"
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(result_obj.model_dump_json(indent=2))
            
        print(f"\n✅ 成功！GLM 成功理解了 Schema 并生成了结果。")
        print("\n--- 约束详情 ---")
        for c in result_obj.constraints:
             print(f"[{c.check_type.value}] {c.target_element} -> {c.verification_logic.value}: {c.expected_value}")

    except Exception as e:
        print(f"\n❌ 解析失败: {e}")
        print("说明 GLM 在直接阅读 Schema 方面可能不如 GPT 稳定，或者输出包含了额外文本。")

if __name__ == "__main__":
    main()