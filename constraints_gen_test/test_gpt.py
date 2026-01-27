from LLMService.client_factory import LLMService
from LLMService.types import LLMRequest
from utils.utils import encode_image_to_url
from DataStructure.constraints import Constraints
import json
import logging
import os


def constraints_gen(task,llm,cur_goal,shot_path)-> Constraints:
    logging.info(f"Entered constraints_gen with task: {task} and goal: {cur_goal}")
    
    if hasattr(cur_goal, 'model_dump'):
        # 情况1: 是 Pydantic 对象 (第一次执行)
        goal_copy = cur_goal.model_dump(exclude={"step_index"})
    elif isinstance(cur_goal, dict):
        # 情况2: 是 Dict (Replan 之后)
        goal_copy = cur_goal.copy()
        # 安全地移除 step_index (如果存在)
        goal_copy.pop("step_index", None)
    else:
        # 情况3: 兜底
        goal_copy = cur_goal

    image_url = encode_image_to_url(shot_path)
    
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
    "{task}"

    [Current Sub-Goal Being Executed]
    {json.dumps(goal_copy, indent=2)}

    [Task]
    Analyze the provided screenshot (assuming the action for this sub-goal has just been performed).
    Generate the `RuntimeConstraints` object to verify if this sub-goal was successfully completed.
    """
    logging.debug("Sending request to LLM for constraints generation...")
    request = LLMRequest(
        system=system_prompt,
        user=user_prompt,
        images=[image_url],
        response_format=Constraints
    )

    response = llm.vision.generate(request)

    try:
        result: Constraints = response.raw.choices[0].message.parsed
        logging.info("Constraints generation successful.")
        
    except AttributeError:
        logging.error("Error parsing response. Please check LLMService implementation.")
        logging.error(f"Response: {response}")
        return

    return result
  
if __name__ == "__main__":
    main()