from pydantic import BaseModel, Field, model_validator
from typing import Literal, Optional, List
from enum import Enum

# --- Action Types ---
class ActionType(str, Enum):
    CLICK = "click"              # Click a coordinate or element
    LONG_CLICK = "long_click"    # Long press
    TYPE = "type"                # Input text
    SCROLL = "scroll"            # Scroll the screen
    KEY_EVENT = "key_event"      # Physical buttons (Home, Back)
    WAIT = "wait"                # Wait for a duration
    FAIL = "fail"                # Task failed or stuck

# --- Scroll Directions ---
class ScrollDirection(str, Enum):
    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"

# --- Core Action Structure ---
class GUIAction(BaseModel):
    # 1. Chain of Thought (CoT)
    reasoning: str = Field(
        ..., 
        description="First, analyze the gap between the current UI state and the sub-goal. Then, explicitly state which UI element you are choosing to operate on (referencing its index or text) and explain the reason."
    )

    # 2. Action Type
    action_type: ActionType = Field(..., description="The specific type of action to perform.")

    # 3. Core Grounding: Index-based (Preferred)
    target_element_index: Optional[int] = Field(
        None,
        description="[PREFERRED] The `index` field value of the target element in the provided UI Layout list. If the target can be found in the DOM tree, you MUST prioritize using this field over generating raw coordinates."
    )

    # 4. Backup Grounding: Coordinate-based
    coordinates: Optional[List[int]] = Field(
        None, 
        description="[BACKUP] Use ONLY when the target element is NOT present in the UI Layout (e.g., pure image regions, game views). Format is absolute pixel coordinates [x, y].",
        min_items=2, max_items=2
    )
    
    # 5. Action Payloads
    input_text: Optional[str] = Field(None, description="The text content to enter. Required when action_type is 'type'.")
    scroll_direction: Optional[ScrollDirection] = Field(None, description="The direction to scroll. Required when action_type is 'scroll'.")
    key_name: Optional[str] = Field(None, description="The name of the physical key to press (e.g., HOME, BACK, ENTER). Required when action_type is 'key_event'.")

    # 6. Confidence Score
    confidence: float = Field(
        ..., 
        description="Confidence score for the current operation (0.0-1.0). Lower confidence indicates uncertainty about the target location.",
        ge=0.0, le=1.0
    )

    # --- Validation Logic ---
    @model_validator(mode='after')
    def check_targeting(self):
        # Ensure either Index or Coordinates are provided for interaction actions
        if self.action_type in [ActionType.CLICK, ActionType.LONG_CLICK, ActionType.TYPE]:
            if self.target_element_index is None and self.coordinates is None:
                raise ValueError(f"Action type '{self.action_type}' requires either 'target_element_index' or 'coordinates'.")
        return self