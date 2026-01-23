from .base import BaseLLM
from .types import LLMRequest, LLMResponse
from openai import OpenAI


class VisionLLM(BaseLLM):
    def __init__(self, model_name: str, api_key: str, base_url: str):
        self.model = model_name
        self.client = OpenAI(api_key=api_key, base_url=base_url)

    def generate(self, req: LLMRequest) -> LLMResponse:
        assert req.images is not None, "Vision model requires images"

        content = [{"type": "text", "text": req.user}]
        for img in req.images:
            content.append({"type": "image_url", "image_url":{"url": img}})

        if not req.response_format ==None:
            #输出格式固定，用parse方法
            resp = self.client.chat.completions.parse(
                model=self.model,
                messages=[{"role": "user", "content": content}],
                max_completion_tokens=req.max_tokens,
                response_format=req.response_format
            )
        else:
            resp = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": content}],
                max_completion_tokens=req.max_tokens
            )

        text = resp.choices[0].message.content


        return LLMResponse(text=text, raw=resp)
