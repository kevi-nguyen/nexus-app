
from pydantic import BaseModel, Field
from typing import Literal

# Small schema just for routing
class IntentClassification(BaseModel):
    intent: Literal["create", "update", "delete", "progress", "merge", "query", "none"] = Field(
        ..., description="The primary user intent."
    )
    confidence: float = Field(1.0, description="Intent confidence from 0.0 to 1.0.")
    reasoning: str = Field(..., description="Why this intent was chosen (max 10 words).")
