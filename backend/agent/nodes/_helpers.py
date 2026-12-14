"""
Shared helpers and LLM response models used across pipeline nodes.
"""

import re
from datetime import datetime, timezone
from typing import Any, Dict, List

from pydantic import BaseModel, Field

from agent.agent_state import AgentState
from logic.extraction.heuristics import Heuristics
from logic.metadata_schema import normalize_label
from logic.slot_extractor import slot_extractor


# ─────────────────────────────────────────────────────────────────────
# Clarification signals — shared between slot_extractor and helpers
# ─────────────────────────────────────────────────────────────────────

CLARIFICATION_HINTS = (
    "what outcome",
    "what would success",
    "success look like",
    "success metric",
    "how will you know",
    "how should we measure",
    "timeline",
    "timeframe",
    "horizon",
    "by when",
    "how often",
    "cadence",
    "trigger",
    "effort",
    "severity",
    "impact",
    "what kind",
    "i want to get this right",
    "could you share",
    "could you tell me",
    "please specify",
    "what is the",
    "what are you",
    "how are you planning",
    "what might get in the way",
    "frequency",
)


# ─────────────────────────────────────────────────────────────────────
# Trace
# ─────────────────────────────────────────────────────────────────────


def trace_event(state: AgentState, graph_node: str, **fields: Any) -> List[Dict[str, Any]]:
    """Append a structured trace event to the pipeline trace log."""
    prior = list(state.get("trace_events") or [])
    prior.append(
        {
            "ts": datetime.now(timezone.utc).isoformat(),
            "graph_node": graph_node,
            "request_id": state.get("request_id"),
            "turn_id": state.get("turn_id"),
            **fields,
        }
    )
    return prior


# ─────────────────────────────────────────────────────────────────────
# Deterministic helpers
# ─────────────────────────────────────────────────────────────────────


def wants_archived_view(user_input: str, history: List[Dict[str, Any]] | None = None) -> bool:
    text = (user_input or "").lower()
    if re.search(r"\b(archived|archive|old records|history)\b", text):
        return True
    if history:
        recent = " ".join(str(m.get("content", "")).lower() for m in history[-4:])
        if re.search(r"\b(archived|archive)\b", recent):
            return True
    return False


def fallback_router_intent(user_input: str) -> str:
    text = (user_input or "").strip().lower()
    if not text:
        return "none"
    if re.search(r"\b(delete|remove|destroy)\b", text):
        return "delete"
    if re.search(r"\b(log|spent|track)\b.*\b(on|for)\b", text):
        return "progress"
    if re.search(r"\b(update|rename|change|edit|set)\b", text):
        return "update"
    if re.search(
        r"\b(create|add|new)\b|\bi\s+(want|wanna|need|would like|am trying|am working)\s+to\b",
        text,
    ):
        return "create"
    return "none"


def extract_attr_from_history(history: List[Dict[str, Any]]) -> Dict[str, str]:
    """Lightweight regex fallback for history attribute extraction."""
    merged: Dict[str, str] = {}
    if not history:
        return merged

    candidates = [str(msg.get("content", "")) for msg in history[-12:] if msg.get("role") == "user"]
    text = "\n".join(candidates)
    patterns = {
        "outcome": r"(?:outcome|goal)\s*(?:is|:)\s*([^\n\.;]+)",
        "horizon": r"(?:horizon|timeline|by)\s*(?:is|:)?\s*([^\n\.;]+)",
        "success_metric": r"(?:success metric|metric)\s*(?:is|:)\s*([^\n\.;]+)",
        "cadence": r"(?:cadence|frequency)\s*(?:is|:)\s*([^\n\.;]+)",
        "trigger": r"(?:trigger)\s*(?:is|:)\s*([^\n\.;]+)",
        "effort": r"(?:effort)\s*(?:is|:)\s*([^\n\.;]+)",
        "severity": r"(?:severity)\s*(?:is|:)\s*([^\n\.;]+)",
        "impact_area": r"(?:impact area)\s*(?:is|:)\s*([^\n\.;]+)",
        "archive_reason": r"(?:archive reason|reason)\s*(?:is|:)\s*([^\n\.;]+)",
    }
    for key, pattern in patterns.items():
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            merged[key] = match.group(1).strip()
    return merged


def recover_recent_actionable_subject(
    history: List[Dict[str, Any]],
) -> tuple[str | None, str | None, str | None]:
    """Recover the last actionable subject from recent user turns."""
    if not history:
        return None, None, None

    for msg in reversed(history[-12:]):
        if msg.get("role") != "user":
            continue

        content = str(msg.get("content", "")).strip()
        if not content:
            continue

        inferred = Heuristics.detect_intent(content)
        if not inferred or inferred.intent not in ("create", "update", "delete", "progress", "merge"):
            continue
        if not inferred.mentions:
            continue

        mention = inferred.mentions[0]
        raw_label = str((mention.attributes or {}).get("label") or "").strip()
        recovered_label = normalize_label(raw_label) if raw_label else None
        return mention.normalized, recovered_label, inferred.intent

    return None, None, None


def latest_assistant_message(history: List[Dict[str, Any]]) -> str:
    if not history:
        return ""
    for msg in reversed(history[-8:]):
        if msg.get("role") == "assistant":
            return str(msg.get("content", "")).strip()
    return ""


def looks_like_followup_answer(user_input: str, history: List[Dict[str, Any]]) -> bool:
    """Detect probable clarification follow-up answers using history and answer shape."""
    text = (user_input or "").strip()
    if not text or not history:
        return False

    if fallback_router_intent(text) != "none":
        return False

    recovered_name, _, _ = recover_recent_actionable_subject(history)
    if not recovered_name:
        return False

    assistant_last = latest_assistant_message(history).lower()
    if not assistant_last or "?" not in assistant_last:
        return False

    if any(h in assistant_last for h in CLARIFICATION_HINTS):
        return True

    # Generic answer-like structure
    looks_answer_like = bool(re.search(r"\d", text)) or "," in text or len(text.split()) <= 12
    return looks_answer_like


RELEVANCE_GREETINGS = re.compile(
    r"^(hi|hello|hey|good morning|good evening|what's up|sup|yo|howdy|greetings)\b",
    re.IGNORECASE,
)
RELEVANCE_SYSTEM_QUESTIONS = re.compile(
    r"\b(how does|what is nexus|help me understand|show me|status|dashboard)\b",
    re.IGNORECASE,
)


# ─────────────────────────────────────────────────────────────────────
# LLM Response Models (for structured extraction)
# ─────────────────────────────────────────────────────────────────────


class LLMEntityMention(BaseModel):
    text: str
    normalized: str
    label: str = "Default"
    is_new: bool = True


class LLMLinkResponse(BaseModel):
    mentions: List[LLMEntityMention] = Field(default_factory=list)
    confidence: float = 0.0
    reasoning: str = ""


class LLMAttributeResponse(BaseModel):
    attributes: Dict[str, str] = Field(default_factory=dict)
    description: str = ""
    confidence: float = 0.0
    reasoning: str = ""


class LLMClarificationResponse(BaseModel):
    question: str = ""
    fields_addressed: List[str] = Field(default_factory=list)
