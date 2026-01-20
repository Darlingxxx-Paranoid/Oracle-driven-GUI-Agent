from .config import config
from .fast import FastTextLLM
from .reasoning import ReasoningTextLLM
from .vision import VisionLLM

class LLMService:
    """
    Agent 唯一允许接触的 LLM 接口
    """

    def __init__(self):
        self.fast = FastTextLLM(
            model_name=config["fast_model"], 
            api_key=config["api_key"],
            base_url=config["base_url"]
        )
        self.reasoning = ReasoningTextLLM(
            model_name=config["reasoning_model"], 
            api_key=config["api_key"],
            base_url=config["base_url"]
        )
        self.vision = VisionLLM(
            model_name=config["vision_model"], 
            api_key=config["api_key"],
            base_url=config["base_url"]
        )
