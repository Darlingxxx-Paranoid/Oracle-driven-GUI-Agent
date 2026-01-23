from pydantic import BaseModel, Field
from typing import Literal, Optional, List
from enum import Enum

# --- 动作类型 ---
class ActionType(str, Enum):
    CLICK = "click"              # 点击坐标
    LONG_CLICK = "long_click"    # 长按坐标
    TYPE = "type"                # 键盘输入
    SCROLL = "scroll"            # 滑动
    KEY_EVENT = "key_event"      # 物理按键 (Home, Back)
    WAIT = "wait"                # 等待
    FAIL = "fail"                # 无法继续

# --- 滑动方向 ---
class ScrollDirection(str, Enum):
    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"

# --- 核心 Action 结构 ---
class GUIAction(BaseModel):
    # 1. 思考链 (CoT) - 给“慢思考”和“Oracle”看的
    reasoning: str = Field(
        ..., 
        description="分析当前界面布局，解释为什么要执行此操作。如果没有使用 SoM，请详细描述目标元素的视觉特征（如位置、颜色、文本）。"
    )

    # 2. 动作类型
    action_type: ActionType = Field(..., description="具体的动作类型。")

    # 3. 定位参数 (替代 SoM ID)
    # 建议要求 LLM 输出 0-1000 的归一化坐标，比绝对像素更准
    coordinates: Optional[List[int]] = Field(
        None, 
        description="目标点的 [x, y] 坐标。请根据当前界面布局文件的元素坐标输出",
        min_items=2, max_items=2
    )
    
    # 4. 辅助定位描述 (Backup)
    # 当坐标不准时，这个字段用于 Log 或由传统的 OCR/Template Matching 修正
    target_description: Optional[str] = Field(
        None,
        description="目标元素的简短文本描述或 OCR 文字。例如 '蓝色提交按钮' 或 '设置'。"
    )

    # 5. 操作载荷
    input_text: Optional[str] = Field(None, description="输入框的内容。")
    scroll_direction: Optional[ScrollDirection] = Field(None, description="滑动方向。")
    key_name: Optional[str] = Field(None, description="按键名称 (HOME, BACK, ENTER)。")

    # 6. Oracle 状态机触发器
    confidence: float = Field(
        ..., 
        description="置信度 (0.0-1.0)。如果对坐标位置不确定，请给出较低的分数。",
        ge=0.0, le=1.0
    )