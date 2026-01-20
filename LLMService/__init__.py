from dataclasses import dataclass
from typing import Dict, Any


@dataclass
class Action:
    type: str  # click / input / swipe / back
    target: str | None  # entity id
    params: Dict[str, Any]
