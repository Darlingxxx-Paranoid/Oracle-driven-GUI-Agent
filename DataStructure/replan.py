from pydantic import BaseModel, Field
from enum import Enum
from typing import List, Optional
from .goal import SubGoalStep

class FailureType(str, Enum):
    # 1. 动作无效 (Phantom Action): 做了动作，但屏幕像素/DOM 几乎没变。
    # 原因泛化：点击被拦截、页面卡死、点击了非交互区域。
    NO_STATE_CHANGE = "NO_STATE_CHANGE"
    
    # 2. 视野受阻 (View Obstruction): 目标在逻辑上存在，但物理上不可见。
    # 原因泛化：被键盘挡住、被弹窗覆盖、被下拉菜单遮挡 (你的Case)、在屏幕外无法滚动。
    VIEW_OBSTRUCTED = "VIEW_OBSTRUCTED"
    
    # 3. 前置未满足 (Precondition Missing): 当前页面根本不在执行该动作的正确上下文中。
    # 原因泛化：未登录、未展开父菜单、处于错误的 Tab。
    CONTEXT_MISMATCH = "CONTEXT_MISMATCH"
    
    # 4. 目标歧义 (Ambiguity): 描述太模糊，无法映射到唯一原子操作。
    GOAL_TOO_BROAD = "GOAL_TOO_BROAD"

class RePlanDecision(str, Enum):
    INSERT_PREREQUISITE = "INSERT_PREREQUISITE" # 解决 2, 3
    SPLIT_SUBGOAL = "SPLIT_SUBGOAL"             # 解决 4
    CHANGE_APPROACH = "CHANGE_APPROACH"         # 解决 1 (例：点击无效改用快捷键，或者点另一个位置)
    MARK_IMPOSSIBLE = "MARK_IMPOSSIBLE"

class RePlanResponse(BaseModel):
    # 强制模型先进行泛化的错误分类
    failure_archetype: FailureType = Field(..., description="Categorize the type of failure based on history vs current state.")
    
    # 链式思维，解释为什么归为此类
    reasoning: str = Field(..., description="Deep analysis: Compare the last action's expected outcome vs the actual current screenshot.")
    forbidden_guidance: str = Field(
        ..., 
        description="A STRICT negative constraint for the Executor. "
                    "Must explicitly state what actions or areas are BANNED based on the failure. "
                    "Format: Start with 'DO NOT'. Example: 'DO NOT click the top toolbar (y<300). DO NOT use SCROLL.'"
    )

    decision: RePlanDecision = Field(..., description="Strategic adjustment.")
    
    revised_plan: Optional[List[SubGoalStep]] = Field(None, description="New plan if applicable.")