# 抽象接口
from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass
class LLMRequest:
    system: Optional[str]
    user: str
    images: Optional[List[Any]] = None  # 视觉模型用
    temperature: float = 0.0
    max_tokens: int = 10000
    response_format: Optional=None


@dataclass
class LLMResponse:
    text: str
    raw: Any  # 原始 API 返回，方便 debug
    tokens: Optional[int] = None
