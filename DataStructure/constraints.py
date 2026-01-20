from pydantic import BaseModel, Field
from typing import List
from enum import Enum
import json

class CheckType(str, Enum):
    VISUAL_CHECK = "VISUAL_CHECK"   # 检查视觉状态（如颜色、布局、图标）
    CONTENT_CHECK = "CONTENT_CHECK" # 检查文本内容（如输入框的值）

class VerificationLogic(str, Enum):
    EXACT_MATCH = "EXACT_MATCH"     # 严格相等
    CONTAINS = "CONTAINS"           # 包含
    IS_VISIBLE = "IS_VISIBLE"       # 元素可见
    IS_NOT_VISIBLE = "IS_NOT_VISIBLE" # 元素消失

class OracleConstraint(BaseModel):
    check_type: CheckType = Field(..., description="The type of verification to perform.")
    description: str = Field(..., description="Natural language description of what to verify.")
    target_element: str = Field(..., description="Description of the UI element to inspect (e.g., 'Recipient Input Field').")
    expected_value: str = Field(..., description="The expected text string (for CONTENT_CHECK) or visual state description (for VISUAL_CHECK).")
    verification_logic: VerificationLogic = Field(..., description="The logic used to compare the actual state with the expected value.")

class RuntimeConstraints(BaseModel):
    constraints: List[OracleConstraint] = Field(..., description="A list of specific constraints to verify the sub-goal completion.")
