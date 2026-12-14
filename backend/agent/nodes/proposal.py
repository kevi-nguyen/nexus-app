"""Pipeline node: build_proposal — build the final proposal from a decision."""

from typing import Any, Dict

from agent.agent_state import AgentState
from agent.nodes._helpers import trace_event
from logic.proposal_builder import proposal_builder
from utils.log import Log


def node_build_proposal(state: AgentState) -> Dict[str, Any]:
    """Build the final proposal from a decision."""
    decision = state.get("decision_v2")
    perception = state.get("perception_result")

    Log.stage("9. Build Proposal")
    if not decision or decision.action in ["chat", "none", "ignore"]:
        Log.info("[build_proposal] skipped — no actionable proposal")
        return {"trace_events": trace_event(state, "build_proposal", skipped="no_actionable_proposal")}

    confidence = perception.confidence if perception else 1.0
    proposal = proposal_builder.build_proposal(decision, confidence)
    Log.info(
        "[build_proposal]",
        action=decision.action,
        confidence=confidence,
        proposal_type=proposal.get("type"),
        new_nodes=len(proposal.get("new_nodes", [])) if isinstance(proposal.get("new_nodes"), list) else 0,
        new_edges=len(proposal.get("new_edges", [])) if isinstance(proposal.get("new_edges"), list) else 0,
    )

    response = decision.reply_message or "I've prepared a proposal for you."

    clarification = None
    if proposal.get("type") == "clarification":
        params = proposal.get("params", {})
        clarification = {
            "questions": params.get("questions", []),
            "missing_fields": params.get("missing_fields", []),
            "confidence_breakdown": params.get("confidence_breakdown", {}),
            "mode": "blocking",
        }

    return {
        "proposal": proposal,
        "logic_response": response,
        "clarification": clarification,
        "trace_events": trace_event(
            state, "build_proposal",
            action=decision.action,
            proposal_type=proposal.get("type"),
            reason_codes=decision.reason_codes,
        ),
    }
