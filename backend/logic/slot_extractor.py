"""
LLM-powered slot extraction for clarification follow-ups.

Replaces brittle regex-based extraction with structured LLM calls
to parse natural language answers to clarification questions.
"""

from __future__ import annotations

from typing import Any, Dict, List

from pydantic import BaseModel, Field

from llm.orchestrator import call_llm
from llm.prompts import SLOT_EXTRACTION_PROMPT
from utils.log import Log


class SlotExtractorResponse(BaseModel):
    slots: Dict[str, str] = Field(default_factory=dict, description="field_name -> extracted_value")
    confidence: float = Field(0.0, description="0 to 1 confidence in extraction quality")
    reasoning: str = Field("", description="Short rationale for extraction decisions")


class SlotExtractor:
    @staticmethod
    async def extract_slots(
        user_message: str,
        missing_fields: List[str],
        entity_name: str,
        entity_label: str,
        history: List[Dict[str, Any]] | None = None,
    ) -> SlotExtractorResponse:
        """
        Use LLM to extract slot values from a user's natural language answer.
        
        Args:
            user_message: The latest user message (answer to clarification questions)
            missing_fields: List of field names still needed
            entity_name: Name of the entity being created/updated
            entity_label: Type label (Anchor, Engine, etc.)
            history: Recent conversation history for context
        """
        history_text = ""
        if history:
            history_text = "\n".join(
                f"- {msg.get('role', 'user')}: {msg.get('content', '')}"
                for msg in (history or [])[-6:]
            )

        prompt = (
            f"Entity: {entity_name} (type: {entity_label})\n"
            f"Missing fields: {', '.join(missing_fields)}\n"
            f"User's latest message: {user_message}\n"
            f"Recent conversation:\n{history_text or '- None'}\n"
            "Extract slot values from the user's message."
        )

        try:
            response = await call_llm(
                task="extract",
                prompt=prompt,
                response_model=SlotExtractorResponse,
                system_prompt=SLOT_EXTRACTION_PROMPT,
            )
            Log.info(
                f"[slot_extractor] Extracted {len(response.slots)} slots "
                f"(confidence={response.confidence:.2f}): {list(response.slots.keys())}"
            )
            return response
        except Exception as exc:
            Log.error(f"[slot_extractor] LLM extraction failed: {exc}")
            return SlotExtractorResponse(
                slots={},
                confidence=0.0,
                reasoning=f"extraction_failed: {exc}",
            )

    @staticmethod
    def is_clarification_followup(history: List[Dict[str, Any]] | None) -> bool:
        """
        Check if the previous assistant message was a clarification question.
        This replaces the brittle comma-count / horizon-hint heuristic.
        """
        if not history:
            return False

        # Import shared constant to avoid duplicate phrase lists
        from agent.nodes._helpers import CLARIFICATION_HINTS

        for msg in reversed(history[-4:]):
            if msg.get("role") == "assistant":
                content = str(msg.get("content", "")).lower()
                if any(signal in content for signal in CLARIFICATION_HINTS):
                    return True
                
                # Broader fallback: a direct assistant question with slot-like language
                # is likely clarification even without explicit action metadata.
                if content.strip().endswith("?"):
                    slot_words = (
                        "timeline",
                        "timeframe",
                        "horizon",
                        "outcome",
                        "success",
                        "measure",
                        "progress",
                        "cadence",
                        "how often",
                        "trigger",
                        "effort",
                        "severity",
                        "impact",
                    )
                    if any(word in content for word in slot_words):
                        return True
                     
        return False


slot_extractor = SlotExtractor()
