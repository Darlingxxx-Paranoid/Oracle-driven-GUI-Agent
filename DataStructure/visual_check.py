from pydantic import BaseModel, Field
from typing import List

# 1. 单个约束的检查结果
class SingleConstraintResult(BaseModel):
    id: int = Field(..., description="The Integer ID of the constraint corresponding to the input list.")
    satisfied: bool = Field(..., description="True if the constraint is met (e.g., element is visible when required, or NOT visible when required to be absent). False otherwise.")
    reason: str = Field(..., description="Brief visual evidence supporting the judgment.")

# 2. 整体返回结构（包含列表和总结）
class VisualCheckResponse(BaseModel):
    results: List[SingleConstraintResult] = Field(..., description="List of verification results for all input constraints.")
    summary: str = Field(..., description="A concise summary of the overall UI state analysis.")