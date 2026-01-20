from LLMService.client_factory import LLMService
from LLMService.types import LLMRequest
from utils.utils import encode_image_to_url
from DataStructure.constraints import RuntimeConstraints
import json
import os

# --- 1. 定义约束的数据结构 (Pydantic) ---
# 这些模型定义了我们希望 GPT-5.2 返回的数据格式


# --- 2. 主逻辑 ---

def main():
    llm_service = LLMService()
    
    # --- 模拟输入数据 (Mock Data) ---
    # 场景：Agent 刚刚尝试在 Gmail 中输入了收件人邮箱
    
    # 全局任务指令 (包含关键数据：邮箱地址)
    user_task_instruction = "Send a email to 221240051@smail.nju.edu.cn to notice the meeting at 2026-01-17 14:00 using Gmail"
    
    # 当前子目标 (Step 3)
    current_sub_goal = {
        "step_index": 3,
        "sub_goal_description": "Enter the recipient email address (221240051@smail.nju.edu.cn) in the 'To' field",
        "expected_outcome_summary": "Recipient field contains the specified email address."
    }
    
    # 图片路径 (请确保这是填写了邮箱后的截图，或者任意截图用于测试逻辑)
    image_path = "data/1768800276.png"
    if not os.path.exists(image_path):
        print(f"Error: Image not found at {image_path}")
        return
    image_url = encode_image_to_url(image_path)

    # --- 3. 构建 Prompt ---
    
    system_prompt = """
    You are the **Runtime Constraint Generator** (Oracle Instantiator) for a GUI Agent.
    
    Your Goal:
    Translate a high-level "Functional Sub-Goal" into a list of specific, verifiable **Oracle Constraints** based on the provided screenshot and user instruction.
    
    **Constraint Generation Principles:**
    1. **Data Precision (Crucial)**: If the User Instruction contains specific data (e.g., email addresses, dates, amounts), you MUST generate a `CONTENT_CHECK` constraint that strictly verifies this data is present in the UI. Do not use generic descriptions like "the email". Use the EXACT string.
    2. **Visual State**: Generate `VISUAL_CHECK` constraints to verify UI state changes (e.g., "Input field is active", "Button is enabled").
    3. **Atomicity**: Each constraint should verify one specific aspect of the UI.
    
    Analyze the context and generate the constraints.
    """

    user_prompt = f"""
    [User Global Instruction]
    "{user_task_instruction}"

    [Current Sub-Goal Being Executed]
    {json.dumps(current_sub_goal, indent=2)}

    [Task]
    Analyze the provided screenshot (assuming the action for this sub-goal has just been performed).
    Generate the `RuntimeConstraints` object to verify if this sub-goal was successfully completed.
    """

    # --- 4. 发起请求 ---
    print(f"Generating constraints for Step {current_sub_goal['step_index']} using GPT-5.2...")
    
    request = LLMRequest(
        system=system_prompt,
        user=user_prompt,
        images=[image_url],
        response_format=RuntimeConstraints # 直接传入我们定义的 Pydantic 类
    )

    response = llm_service.vision.generate(request)

    # --- 5. 处理结果 ---
    try:
        # 从 response.raw.choices[0].message.parsed 获取结构化数据
        # 注意：这取决于你的 LLMService 实现，如果它是对 OpenAI 的透传，则如下所示
        result: RuntimeConstraints = response.raw.choices[0].message.parsed
        
    except AttributeError:
        print("Error parsing response. Please check LLMService implementation.")
        print(response)
        return

    # --- 6. 保存逻辑 ---
    output_file = "data/constraints_GPT5.2.json"
    os.makedirs(os.path.dirname(output_file), exist_ok=True)

    with open(output_file, "w", encoding="utf-8") as f:
        f.write(result.model_dump_json(indent=2))
        
    print(f"Constraints saved to {output_file}")
    
    # 打印预览
    print("\n--- Generated Constraints ---")
    for c in result.constraints:
        print(f"[{c.check_type.value}] {c.target_element}: {c.verification_logic.value} '{c.expected_value}'")

if __name__ == "__main__":
    main()