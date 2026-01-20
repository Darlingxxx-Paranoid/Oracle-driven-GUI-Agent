from .base import BaseLLM
from .types import LLMRequest, LLMResponse
from openai import OpenAI


class FastTextLLM(BaseLLM):
    """轻量的文本模型"""

    def __init__(self, model_name: str, api_key: str, base_url: str):
        self.model = model_name
        self.client = OpenAI(api_key=api_key, base_url=base_url)

    def generate(self, req: LLMRequest) -> LLMResponse:
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": req.system} if req.system else None,
                {"role": "user", "content": req.user},
            ],
            temperature=req.temperature,
            max_tokens=req.max_tokens,
        )

        text = resp.choices[0].message.content
        return LLMResponse(text=text, raw=resp)
