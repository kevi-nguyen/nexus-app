"""Pipeline node: classify_intent — context-aware intent classification."""

from typing import Any, Dict

from agent.agent_state import AgentState
from agent.nodes._helpers import (
    fallback_router_intent,
    looks_like_followup_answer,
    recover_recent_actionable_subject,
    trace_event,
)
from llm.orchestrator import call_llm
from llm.prompts import INTENT_SYSTEM_PROMPT
from logic.extraction.heuristics import Heuristics
from logic.extraction.router import IntentClassification
from logic.mechanics import MECHANICS
from models.pipeline import IntentResult, Mention, PerceptionResult
from utils.log import Log


async def node_classify_intent(state: AgentState) -> Dict[str, Any]:
    """Context-aware intent classification with grounded correction."""
    Log.stage("3. Classify Intent")
    user_input = state["input_message"]
    grounded = state.get("grounded_context")
    history = state.get("chat_history") or []

    # ── Follow-up path ──
    is_followup_turn = bool(state.get("is_followup")) or looks_like_followup_answer(user_input, history)
    turn_state = state.get("turn_state")
    if is_followup_turn and turn_state and turn_state.pending_action:
        Log.info("[classify_intent] follow-up detected", pending=turn_state.pending_action)
        return {
            "intent_result": IntentResult(
                intent=turn_state.pending_intent or "create",
                confidence=0.85,
                reasoning="follow_up_to_clarification",
                source="turn_state",
                grounding_match=turn_state.pending_entity,
            ),
            "trace_events": trace_event(
                state, "classify_intent",
                source="turn_state",
                intent=turn_state.pending_intent or "create",
            ),
        }

    if is_followup_turn:
        recovered_name, recovered_label, recovered_intent = recover_recent_actionable_subject(history)
        if recovered_name:
            fallback_intent = recovered_intent if recovered_intent in ("create", "update", "delete", "progress", "merge") else "create"
            followup_perception = PerceptionResult(
                intent=fallback_intent,
                mentions=[
                    Mention(
                        text=recovered_name,
                        normalized=recovered_name,
                        attributes={"label": recovered_label or "Default"},
                        is_implicit=True,
                    )
                ],
                confidence=0.8,
                reasoning="follow_up_recovered_from_history",
            )
            Log.info("[classify_intent] follow-up recovered from history", intent=fallback_intent, subject=recovered_name)
            return {
                "intent_result": IntentResult(
                    intent=fallback_intent,
                    confidence=0.8,
                    reasoning="follow_up_recovered_from_history",
                    source="fallback",
                    grounding_match=recovered_name,
                ),
                "perception_result": followup_perception,
                "trace_events": trace_event(
                    state, "classify_intent",
                    source="history_followup",
                    intent=fallback_intent,
                    subject=recovered_name,
                ),
            }

    # ── Heuristic path ──
    heuristic = Heuristics.detect_intent(user_input)
    if heuristic:
        intent = heuristic.intent
        grounding_match = None

        if heuristic.mentions and grounded and grounded.existing_names:
            for mention in heuristic.mentions:
                name_lower = mention.normalized.lower()
                if name_lower in grounded.existing_names or mention.normalized in grounded.existing_names:
                    grounding_match = mention.normalized
                    if intent == "create":
                        intent = "update"
                        heuristic.reasoning += " (adjusted: entity exists in graph)"
                    break

        Log.info(
            "[classify_intent] heuristic match",
            intent=intent,
            confidence=heuristic.confidence,
            grounding_match=grounding_match,
        )
        perception_for_state = heuristic
        if intent != heuristic.intent:
            perception_for_state = heuristic.model_copy(deep=True)
            perception_for_state.intent = intent

        return {
            "intent_result": IntentResult(
                intent=intent,
                confidence=heuristic.confidence,
                reasoning=heuristic.reasoning,
                source="heuristic",
                grounding_match=grounding_match,
            ),
            "perception_result": perception_for_state,
            "trace_events": trace_event(
                state, "classify_intent",
                source="heuristic",
                intent=intent,
                confidence=heuristic.confidence,
                grounding_match=grounding_match,
            ),
        }

    # ── LLM path (context-aware) ──
    fallback_intent = fallback_router_intent(user_input)
    context_text = ""
    if grounded and grounded.items:
        context_text = "\n".join(f"- {item.summary}" for item in grounded.items)

    prompt = (
        f"Existing nodes in user's graph:\n{context_text or '- None'}\n\n"
        f"Classify intent for: '{user_input}'"
    )

    try:
        router_response = await call_llm(
            task="router",
            prompt=prompt,
            response_model=IntentClassification,
            system_prompt=INTENT_SYSTEM_PROMPT,
        )
        intent = router_response.intent
        reasoning = router_response.reasoning

        if (
            intent in ("none", "query")
            and fallback_intent not in ("none", "query")
            and float(router_response.confidence or 0.0) < MECHANICS.policy.router_fallback_confidence
        ):
            intent = fallback_intent
            reasoning = f"fallback_router:{fallback_intent}"

        grounding_match = None
        if grounded and grounded.existing_names:
            for name in grounded.existing_names:
                if name.lower() in user_input.lower():
                    grounding_match = name
                    if intent == "create":
                        intent = "update"
                        reasoning += " (adjusted: entity found in graph context)"
                    break

        Log.info("[classify_intent] llm", intent=intent, confidence=router_response.confidence, grounding_match=grounding_match)
        return {
            "intent_result": IntentResult(
                intent=intent,
                confidence=router_response.confidence,
                reasoning=reasoning,
                source="llm",
                grounding_match=grounding_match,
            ),
            "trace_events": trace_event(
                state, "classify_intent",
                source="llm",
                intent=intent,
                confidence=router_response.confidence,
                fallback_intent=fallback_intent,
                grounding_match=grounding_match,
            ),
        }
    except Exception as exc:
        Log.error("Intent classification failed", error=str(exc))
        return {
            "intent_result": IntentResult(
                intent=fallback_intent,
                confidence=0.3,
                reasoning="llm_failed_regex_fallback",
                source="fallback",
            ),
            "trace_events": trace_event(
                state, "classify_intent",
                source="fallback",
                intent=fallback_intent,
                error="llm_failed",
            ),
        }
