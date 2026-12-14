"""Pipeline node: gate_relevance — fast deterministic relevance gate."""

from typing import Any, Dict

from agent.agent_state import AgentState
from agent.nodes._helpers import (
    RELEVANCE_GREETINGS,
    RELEVANCE_SYSTEM_QUESTIONS,
    fallback_router_intent,
    looks_like_followup_answer,
    trace_event,
)
from logic.slot_extractor import slot_extractor
from utils.log import Log


def node_gate_relevance(state: AgentState) -> Dict[str, Any]:
    """Fast deterministic relevance gate. Fails open."""
    Log.stage("2. Relevance Gate")
    user_input = (state.get("input_message") or "").strip()
    history = state.get("chat_history") or []

    turn_state = state.get("turn_state")
    if turn_state and turn_state.pending_action:
        Log.info("[gate_relevance] actionable=True reason=pending_followup")
        return {
            "is_actionable": True,
            "is_followup": True,
            "trace_events": trace_event(state, "gate_relevance", actionable=True, reason="pending_followup"),
        }

    if slot_extractor.is_clarification_followup(history):
        Log.info("[gate_relevance] actionable=True reason=history_followup")
        return {
            "is_actionable": True,
            "is_followup": True,
            "trace_events": trace_event(state, "gate_relevance", actionable=True, reason="history_followup"),
        }

    if looks_like_followup_answer(user_input, history):
        Log.info("[gate_relevance] actionable=True reason=answer_followup")
        return {
            "is_actionable": True,
            "is_followup": True,
            "trace_events": trace_event(state, "gate_relevance", actionable=True, reason="answer_followup"),
        }

    if not user_input:
        Log.info("[gate_relevance] actionable=False reason=empty_input")
        return {
            "is_actionable": False,
            "is_followup": False,
            "trace_events": trace_event(state, "gate_relevance", actionable=False, reason="empty_input"),
        }

    if RELEVANCE_GREETINGS.match(user_input) and len(user_input.split()) <= 4:
        Log.info("[gate_relevance] actionable=False reason=greeting")
        return {
            "is_actionable": False,
            "is_followup": False,
            "trace_events": trace_event(state, "gate_relevance", actionable=False, reason="greeting"),
        }

    if RELEVANCE_SYSTEM_QUESTIONS.search(user_input) and fallback_router_intent(user_input) == "none":
        Log.info("[gate_relevance] actionable=False reason=system_question")
        return {
            "is_actionable": False,
            "is_followup": False,
            "trace_events": trace_event(state, "gate_relevance", actionable=False, reason="system_question"),
        }

    Log.info("[gate_relevance] actionable=True reason=default_open")
    return {
        "is_actionable": True,
        "is_followup": False,
        "trace_events": trace_event(state, "gate_relevance", actionable=True, reason="default_open"),
    }
