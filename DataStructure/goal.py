from pydantic import BaseModel, Field
from typing import List
from enum import Enum
import json

# 1. 定义枚举 (Enums) - 对应 schema 中的 enum
class ComplexityAssessment(str, Enum):
        SIMPLE_SINGLE_STEP = "SIMPLE_SINGLE_STEP"
        MULTI_STEP_LINEAR = "MULTI_STEP_LINEAR"
        COMPLEX_BRANCHING = "COMPLEX_BRANCHING"

class FunctionCategory(str, Enum):
    NAVIGATION = "NAVIGATION"
    SEARCH = "SEARCH"
    FORM_FILLING = "FORM_FILLING"
    CONFIRMATION = "CONFIRMATION"
    DATA_EXTRACTION = "DATA_EXTRACTION"
    INTERACTION = "INTERACTION"

# 2. 定义子目标项 (Sub-goal Item)
class SubGoalStep(BaseModel):
    step_index: int = Field(..., description="The sequence number (1, 2, 3...).")
    sub_goal_description: str = Field(..., description="A clear, concise description of what needs to be achieved in this phase.")
    expected_outcome_summary: str = Field(..., description="A high-level summary of the end state for this step. Used as a hint for future Oracle generation.")
    function_category: FunctionCategory = Field(..., description="The type of operation.")

# 3. 定义最外层结构 (Root Structure)
class init_goal_seq(BaseModel):
    user_intent_analysis: str = Field(..., description="Analysis of the user's high-level intent. What is the ultimate goal?")
    complexity_assessment: ComplexityAssessment = Field(..., description="Estimate the complexity of the task.")
    sub_goal_roadmap: List[SubGoalStep] = Field(..., description="The ordered list of functional sub-goals to achieve the global intent.")