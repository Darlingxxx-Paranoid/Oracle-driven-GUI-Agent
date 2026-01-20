from abc import ABC, abstractmethod
from .types import LLMRequest, LLMResponse


class BaseLLM(ABC):
    """
    所有 LLM Client 的统一接口
    """

    @abstractmethod
    def generate(self, req: LLMRequest) -> LLMResponse:
        pass
