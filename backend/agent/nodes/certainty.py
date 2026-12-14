"""Pipeline node: check_certainty — certainty & completeness check with recovery routing."""

from typing import Any, Dict

from agent.agent_state import AgentState
from agent.nodes._helpers import trace_event
from logic.certainty import certainty_scorer
from logic.metadata_schema import REQUIRED_METADATA_FIELDS
from models.pipeline import CertaintyCheck, RecoveryAction
from utils.log import Log


def node_check_certainty(state: AgentState) -> Dict[str, Any]:
    """Certainty & completeness check with recovery routing."""
    Log.stage("6. Check Certainty")
    intent_result = state.get("intent_result")
    link_result = state.get("link_result")
    extraction_result = state.get("extraction_result")

    intent = intent_result.intent if intent_result else "none"

    if intent in ("none", "query"):
        return {
            "certainty_check": CertaintyCheck(
                is_ready=True,
                recovery_action=RecoveryAction.READY,
                reasons=["non_actionable_intent"],
            ),
            "trace_events": trace_event(state, "check_certainty", ready=True, reason="non_actionable"),
        }

    if intent in ("create", "update", "delete", "progress", "merge") and (not link_result or not link_result.entities):
        Log.info("[check_certainty] no entities extracted for actionable intent")
        return {
            "certainty_check": CertaintyCheck(
                is_ready=False,
                recovery_action=RecoveryAction.CLARIFY_FIELDS,
                reasons=["no_entities_extracted"],
            ),
            "trace_events": trace_event(state, "check_certainty", ready=False, reason="no_entities"),
        }

    if link_result and link_result.has_ambiguity:
        ambiguous = [e.normalized for e in link_result.entities if e.status == "ambiguous"]
        Log.info("[check_certainty] ambiguity detected", entities=ambiguous)
        return {
            "certainty_check": CertaintyCheck(
                is_ready=False,
                recovery_action=RecoveryAction.DISAMBIGUATE,
                reasons=["entity_ambiguity"],
            ),
            "trace_events": trace_event(state, "check_certainty", ready=False, reason="ambiguity"),
        }

    if link_result and intent in ("update", "delete", "progress"):
        not_found = [e for e in link_result.entities if e.status == "new"]
        if not_found:
            Log.info("[check_certainty] entity not found for actionable intent")
            return {
                "certainty_check": CertaintyCheck(
                    is_ready=False,
                    recovery_action=RecoveryAction.SUGGEST_ALTERNATIVES,
                    reasons=["entity_not_found"],
                ),
                "trace_events": trace_event(state, "check_certainty", ready=False, reason="not_found"),
            }

    if extraction_result and extraction_result.missing_fields and intent in ("create", "update"):
        turn_state = state.get("turn_state")
        if turn_state and turn_state.turn_count >= turn_state.max_turns:
            Log.info("[check_certainty] max clarification turns exceeded, proceeding")
            return {
                "certainty_check": CertaintyCheck(
                    is_ready=True,
                    recovery_action=RecoveryAction.READY,
                    missing_fields=extraction_result.missing_fields,
                    reasons=["max_turns_exceeded", "proceeding_with_partial"],
                ),
                "trace_events": trace_event(state, "check_certainty", ready=True, reason="max_turns_exceeded"),
            }

        return {
            "certainty_check": CertaintyCheck(
                is_ready=False,
                recovery_action=RecoveryAction.CLARIFY_FIELDS,
                missing_fields=extraction_result.missing_fields,
                reasons=["missing_required_fields"],
            ),
            "trace_events": trace_event(
                state, "check_certainty",
                ready=False,
                reason="missing_fields",
                missing=extraction_result.missing_fields,
            ),
        }

    # Confidence-based check
    resolution_compat = state.get("resolution_results") or {}
    label = extraction_result.label if extraction_result else "Default"
    required_fields = list(REQUIRED_METADATA_FIELDS.get(label, ()))
    missing_count = len(extraction_result.missing_fields) if extraction_result else 0

    confidence_breakdown = certainty_scorer.score(
        intent_confidence=intent_result.confidence if intent_result else 0.0,
        resolution_results=resolution_compat,
        required_count=len(required_fields),
        missing_count=missing_count,
        has_conflict=False,
    )

    is_ready = confidence_breakdown["overall"] >= certainty_scorer.PROPOSAL_THRESHOLD

    # Prevent dead loops: if no fields to clarify, proceed anyway
    if not is_ready and not required_fields:
        Log.info("[check_certainty] below threshold but no required fields, proceeding", label=label)
        is_ready = True

    if not is_ready and missing_count == 0:
        Log.info("[check_certainty] below threshold but all fields filled, proceeding")
        is_ready = True

    recovery = RecoveryAction.READY if is_ready else RecoveryAction.CLARIFY_FIELDS

    Log.info("[check_certainty]", ready=is_ready, overall=confidence_breakdown.get("overall"), recovery=recovery.value)

    return {
        "certainty_check": CertaintyCheck(
            is_ready=is_ready,
            recovery_action=recovery,
            confidence_breakdown=confidence_breakdown,
            missing_fields=extraction_result.missing_fields if extraction_result else [],
            reasons=["certainty_score_check"],
        ),
        "trace_events": trace_event(state, "check_certainty", ready=is_ready, overall=confidence_breakdown.get("overall")),
    }
