"""Chat endpoint — LangGraph pipeline orchestration."""
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException

from agent.graph import graph
from middleware.user_context import get_optional_user_id
from models.domain import ChatRequest
from services.user_service import user_service
from utils.log import Log

router = APIRouter(tags=["chat"])


def _build_personalization_hints(prefs: dict) -> dict[str, str]:
    """Derive prompt-level hints from user preferences."""
    verbosity = prefs.get("ai_verbosity", "medium")
    hints: dict[str, str] = {}
    if verbosity == "low":
        hints["response_length"] = "concise"
        hints["detail_level"] = "brief"
    elif verbosity == "high":
        hints["response_length"] = "detailed"
        hints["detail_level"] = "thorough"
    else:
        hints["response_length"] = "balanced"
        hints["detail_level"] = "moderate"
    return hints


@router.post("/chat")
async def chat_endpoint(
    req: ChatRequest,
    user_id: Optional[str] = Depends(get_optional_user_id),
):
    request_id = str(uuid.uuid4())
    turn_id = str(uuid.uuid4())
    Log.info(
        "--- Pipeline Started (LangGraph) ---",
        request_id=request_id,
        turn_id=turn_id,
        message=req.message,
    )

    # ── User context ────────────────────────────────────────────────
    user_preferences: Optional[dict] = None
    personalization_hints: Optional[dict] = None

    if user_id:
        try:
            user = await user_service.get_or_create_profile(user_id)
            user_preferences = user.preferences.model_dump()
            personalization_hints = _build_personalization_hints(user_preferences)
        except Exception as e:
            Log.warn(f"Could not load user preferences: {e}")

    # ── Initialize State ────────────────────────────────────────────
    initial_state = {
        "input_message": req.message,
        "chat_history": req.history,
        "user_id": user_id,
        "user_preferences": user_preferences,
        "personalization_hints": personalization_hints,
        "request_id": request_id,
        "turn_id": turn_id,
        "trace_events": [],
    }

    # Invoke Graph
    try:
        final_state = await graph.ainvoke(initial_state)
    except Exception as e:
        Log.error("Graph execution failed", request_id=request_id, turn_id=turn_id, error=str(e))
        raise HTTPException(
            status_code=500,
            detail="An internal error occurred while processing your message. Please try again.",
        )

    # Extract Output
    decision_v2 = final_state.get("decision_v2")
    perception = final_state.get("perception_result")
    intent_result = final_state.get("intent_result")
    proposal = final_state.get("proposal")
    clarification = final_state.get("clarification")

    chat_resp = final_state.get("chat_response")
    logic_resp = final_state.get("logic_response")

    # Prefer conversational response when present
    response_text = chat_resp or logic_resp or "I'm not sure how to respond to that."

    if perception:
        intent = perception.intent
    elif intent_result:
        intent = intent_result.intent
    elif decision_v2:
        if decision_v2.action.startswith("propose_"):
            intent = decision_v2.action.replace("propose_", "")
        elif decision_v2.action in ("clarify", "clarify_fields", "ignore", "chat"):
            intent = "chat"
        else:
            intent = decision_v2.action
    else:
        intent = "chat"

    # Map proposal to specialized keys for the mobile app UI
    response_payload = {
        "response": response_text,
        "intent": intent,
    }

    if proposal:
        p_type = proposal.get("type", "create_node")
        if p_type == "create_node":
            response_payload["proposal"] = proposal
        elif p_type == "update_node":
            response_payload["update_proposal"] = proposal
        elif p_type == "delete_node":
            response_payload["delete_proposal"] = proposal
        elif p_type == "progress_proposal":
            response_payload["progress_proposal"] = proposal
        elif p_type == "merge_nodes":
            response_payload["merge_proposal"] = proposal
        elif p_type in ("disambiguation", "recovery_suggestions", "clarification"):
            response_payload["proposal"] = proposal

    if decision_v2:
        response_payload["decision_meta"] = {
            "reason_codes": decision_v2.reason_codes,
            "thresholds": decision_v2.thresholds,
            "feature_snapshot": decision_v2.feature_snapshot,
            "confidence_breakdown": decision_v2.confidence_breakdown,
        }

    if final_state.get("trace_events"):
        response_payload["trace"] = {
            "request_id": request_id,
            "turn_id": turn_id,
            "events": final_state.get("trace_events"),
        }

    if clarification:
        response_payload["clarification"] = clarification
    elif proposal and proposal.get("type") == "clarification":
        params = proposal.get("params", {})
        response_payload["clarification"] = {
            "questions": params.get("questions", []),
            "missing_fields": params.get("missing_fields", []),
            "confidence_breakdown": params.get("confidence_breakdown", {}),
            "mode": "blocking",
        }

    # Summary log
    summary = {
        "request_id": request_id,
        "turn_id": turn_id,
        "intent": intent,
        "proposal_type": proposal.get("type") if proposal else None,
        "clarification_questions": len(
            response_payload.get("clarification", {}).get("questions", [])
        )
        if response_payload.get("clarification")
        else 0,
        "new_nodes": len(proposal.get("new_nodes", [])) if proposal else 0,
        "new_edges": len(proposal.get("new_edges", [])) if proposal else 0,
        "policy_mode": decision_v2.policy_mode.value
        if decision_v2 and decision_v2.policy_mode
        else None,
        "certainty": decision_v2.confidence_breakdown.get("overall")
        if decision_v2 and decision_v2.confidence_breakdown
        else None,
        "include_archived": final_state.get("include_archived"),
        "trace_events": len(final_state.get("trace_events") or []),
    }
    Log.event("workflow_summary", **summary)

    return response_payload
