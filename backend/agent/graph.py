"""
Nexus Pipeline Graph

Single pipeline:
  ground_context → gate_relevance → [actionable] → classify_intent
  → link_entities → extract_attributes → check_certainty
  → [ready] → prepare_decision → decide_action → build_proposal
  → [clarify] → build_clarification
  → [disambiguate] → build_disambiguation
  → [suggest] → build_suggestions
  → [not actionable] → respond (chat)
"""

from langgraph.graph import END, StateGraph

from agent.agent_state import AgentState
from agent.nodes import (
    node_build_clarification,
    node_build_disambiguation,
    node_build_proposal,
    node_build_suggestions,
    node_check_certainty,
    node_classify_intent,
    node_decide_action,
    node_extract_attributes,
    node_gate_relevance,
    node_ground_context,
    node_link_entities,
    node_prepare_decision,
    node_respond_chat,
)
from models.pipeline import RecoveryAction


# ─────────────────────────────────────────────────────────────────────
# Routing Functions
# ─────────────────────────────────────────────────────────────────────


def _route_after_gate(state: AgentState) -> str:
    if state.get("is_actionable", True):
        return "classify_intent"
    return "respond"


def _route_after_certainty(state: AgentState) -> str:
    check = state.get("certainty_check")
    if not check:
        return "respond"

    match check.recovery_action:
        case RecoveryAction.READY:
            return "prepare_decision"
        case RecoveryAction.CLARIFY_FIELDS:
            return "build_clarification"
        case RecoveryAction.DISAMBIGUATE:
            return "build_disambiguation"
        case RecoveryAction.SUGGEST_ALTERNATIVES:
            return "build_suggestions"
        case _:
            return "build_clarification"


def _route_after_decide(state: AgentState) -> str:
    decision = state.get("decision_v2")
    if not decision:
        return "respond"
    if decision.action in ("chat", "ignore"):
        return "respond"
    if decision.action == "clarify_fields":
        return "build_clarification"
    if decision.action == "clarify":
        return "build_disambiguation"
    return "build_proposal"


# ─────────────────────────────────────────────────────────────────────
# Graph Assembly
# ─────────────────────────────────────────────────────────────────────


def _build_graph():
    builder = StateGraph(AgentState)

    # Nodes
    builder.add_node("ground_context", node_ground_context)
    builder.add_node("gate_relevance", node_gate_relevance)
    builder.add_node("classify_intent", node_classify_intent)
    builder.add_node("link_entities", node_link_entities)
    builder.add_node("extract_attributes", node_extract_attributes)
    builder.add_node("check_certainty", node_check_certainty)
    builder.add_node("prepare_decision", node_prepare_decision)
    builder.add_node("decide_action", node_decide_action)
    builder.add_node("build_proposal", node_build_proposal)
    builder.add_node("build_clarification", node_build_clarification)
    builder.add_node("build_disambiguation", node_build_disambiguation)
    builder.add_node("build_suggestions", node_build_suggestions)
    builder.add_node("respond", node_respond_chat)

    # Entry
    builder.set_entry_point("ground_context")

    # Linear edges
    builder.add_edge("ground_context", "gate_relevance")

    # Relevance gate
    builder.add_conditional_edges(
        "gate_relevance",
        _route_after_gate,
        {"classify_intent": "classify_intent", "respond": "respond"},
    )

    builder.add_edge("classify_intent", "link_entities")
    builder.add_edge("link_entities", "extract_attributes")
    builder.add_edge("extract_attributes", "check_certainty")

    # Recovery router
    builder.add_conditional_edges(
        "check_certainty",
        _route_after_certainty,
        {
            "prepare_decision": "prepare_decision",
            "build_clarification": "build_clarification",
            "build_disambiguation": "build_disambiguation",
            "build_suggestions": "build_suggestions",
        },
    )

    builder.add_edge("prepare_decision", "decide_action")
    builder.add_conditional_edges(
        "decide_action",
        _route_after_decide,
        {
            "respond": "respond",
            "build_proposal": "build_proposal",
            "build_clarification": "build_clarification",
            "build_disambiguation": "build_disambiguation",
        },
    )

    # Terminal nodes
    builder.add_edge("build_proposal", END)
    builder.add_edge("build_clarification", END)
    builder.add_edge("build_disambiguation", END)
    builder.add_edge("build_suggestions", END)
    builder.add_edge("respond", END)

    return builder.compile()


graph = _build_graph()
