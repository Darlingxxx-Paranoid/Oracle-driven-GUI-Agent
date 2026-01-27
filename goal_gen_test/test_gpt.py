from LLMService.client_factory import LLMService
from LLMService.types import LLMRequest,LLMResponse
from utils.utils import encode_image_to_url
from DataStructure.goal import init_goal_seq
import json
import logging
import os

def goal_gen(task: str,llm:LLMService,image_path:str)->init_goal_seq:
    logging.info(f"Entered goal_gen with task: {task} and image: {image_path}")
    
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

    logging.debug("Sending request to LLM for goal generation...")
    request=LLMRequest(
        system=system_prompt,
        user=user_prompt,
        images=[image_url],
        response_format=init_goal_seq
    )

    response = llm.vision.generate(request)
    try:
        result: init_goal_seq= response.raw.choices[0].message.parsed
        logging.info("Goal generation successful.")
    except AttributeError:
        logging.error("Error: Please check LLMResponse properties to find parsed object.")
        logging.error(f"Current response type: {type(response)}")
        logging.error(f"Current response content: {response}")
        return
        
    return result
    
    

if __name__ == "__main__":
    main()

