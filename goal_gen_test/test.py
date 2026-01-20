from LLMService.client_factory import LLMService
from LLMService.types import LLMRequest,LLMResponse
from utils.utils import encode_image_to_url
from DataStructure.DS import GlobalGoalDecomposition
import json
import os

def main():
    llm_service = LLMService()
    
    task="Send a email to 221240051@smail.nju.edu.cn to notice the meeting at 2026-01-17 14:00 using Gmail"
    # 读取文件
    image_path="data/1768552784.png"
    image_url=encode_image_to_url(image_path)

    system_prompt = """
    You are the Global Planner for a GUI Agent.
    
    Your Goal:
    Decompose the user's high-level instruction into a strategic "Functional Sub-goal Roadmap".
    
    Principles:
    1. Strategy First: Do not generate atomic actions (like click/type). Focus on functional milestones.
    2. No Hallucination: Do not invent specific DOM constraints or visual checks at this stage. 
    3. Outcome Oriented: Provide a clear 'expected_outcome_summary' for each step. This will guide the Runtime Agent to generate specific Oracle Constraints later.
    
    Analyze the user instruction carefully and output the plan.
    """

    user_prompt=f"""
    [Context]
    The user has provided an initial screenshot of the GUI application.
    User Task: "{task}"

    [Instruction]
    Based on the provided screenshot and the task, generate the semantic milestones ($M$) for the GUI Agent to execute this task. 
    """

    request=LLMRequest(
        system=system_prompt,
        user=user_prompt,
        images=[image_url],
        response_format=GlobalGoalDecomposition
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
    output_file = "data/goal.json"
    os.makedirs(os.path.dirname(output_file), exist_ok=True)

    with open(output_file, "w", encoding="utf-8") as f:
        # 这里的 result 应该是 GlobalGoalDecomposition 的实例
        f.write(result.model_dump_json(indent=2))
        
    print(f"Goal saved to {output_file}")
    
    

if __name__ == "__main__":
    main()

