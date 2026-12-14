"""Pipeline nodes: prepare_decision & decide_action — decision synthesis."""

from typing import Any, Dict, List

from agent.agent_state import AgentState
from agent.nodes._helpers import trace_event
from logic.decision_engine import decision_engine
from logic.proposal_policy import proposal_policy_engine
from models.pipeline import (
    EntityType,
    IntentResult,
    Mention,
    PerceptionResult,
    PolicyDecision,
    PolicyInput,
    ProposalMode,
    TypedMention,
)
from utils.log import Log


def node_prepare_decision(state: AgentState) -> Dict[str, Any]:
    """
    Synthesizes perception_result, typed_mentions, and policy_decision
    from pipeline state for the downstream decide_action node.
    """
    Log.stage("7. Prepare Decision")
    intent_result = state.get("intent_result")
    link_result = state.get("link_result")
    extraction_result = state.get("extraction_result")
    resolution_results = state.get("resolution_results") or {}
    history = state.get("chat_history") or []

    if not intent_result:
        Log.warn("[prepare_decision] no intent_result, skipping")
        return {"trace_events": trace_event(state, "prepare_decision", skipped="no_intent")}

    # Build mentions from link_result
    mentions: List[Mention] = []
    if link_result and link_result.entities:
        for entity in link_result.entities:
            attrs = dict(entity.attributes or {})
            if extraction_result:
                attrs.update(extraction_result.attributes or {})
                attrs["label"] = extraction_result.label
                if extraction_result.metadata:
                    attrs["metadata"] = extraction_result.metadata
                if extraction_result.description:
                    attrs["description"] = extraction_result.description
            mentions.append(Mention(
                text=entity.text,
                normalized=entity.normalized,
                attributes=attrs,
                is_implicit=entity.is_implicit,
            ))
    elif intent_result.grounding_match:
        mentions.append(Mention(
            text=intent_result.grounding_match,
            normalized=intent_result.grounding_match,
            attributes={"label": extraction_result.label if extraction_result else "Default"},
            is_implicit=True,
        ))
        Log.info("[prepare_decision] synthesized mention from grounding match", subject=intent_result.grounding_match)

    perception = PerceptionResult(
        intent=intent_result.intent,
        mentions=mentions,
        relationship_mentions=[],
        missing_required_fields=extraction_result.missing_fields if extraction_result else [],
        evidence=extraction_result.evidence if extraction_result else [],
        confidence=intent_result.confidence,
        reasoning=intent_result.reasoning,
        attributes=extraction_result.attributes if extraction_result else {},
    )

    # Build typed_mentions
    typed: List[TypedMention] = []
    if link_result and link_result.entities:
        for entity in link_result.entities:
            entity_label = entity.label or (extraction_result.label if extraction_result else "Default")
            try:
                entity_type = EntityType(entity_label)
            except ValueError:
                entity_type = EntityType.DEFAULT
            typed.append(TypedMention(
                mention=Mention(
                    text=entity.text,
                    normalized=entity.normalized,
                    attributes=entity.attributes or {},
                    is_implicit=entity.is_implicit,
                ),
                entity_type=entity_type,
                source="deterministic",
            ))

    # Build policy_decision
    ambiguity = link_result.has_ambiguity if link_result else False
    conflict = any(
        r.get("type_compatible") is False and r.get("status") == "resolved"
        for r in resolution_results.values()
    )
    is_implicit = mentions[0].is_implicit if mentions else False
    history_signal = min(len(history) / 20.0, 1.0)

    risk = "low"
    if intent_result.intent == "delete":
        risk = "high"
    elif intent_result.intent == "update":
        risk = "medium"

    policy_input = PolicyInput(
        confidence=intent_result.confidence,
        is_implicit=is_implicit,
        ambiguity=ambiguity,
        history_signal=history_signal,
        conflict=conflict,
        risk=risk,
    )

    user_prefs = state.get("user_preferences") or {}
    proposal_style = user_prefs.get("proposal_style")
    policy_decision = proposal_policy_engine.evaluate(policy_input, proposal_style=proposal_style)

    Log.info(
        "[prepare_decision]",
        intent=intent_result.intent,
        mentions=len(mentions),
        typed=len(typed),
        policy_mode=policy_decision.mode.value,
        confidence=intent_result.confidence,
        risk=risk,
    )

    return {
        "perception_result": perception,
        "typed_mentions": typed,
        "policy_decision": policy_decision,
        "trace_events": trace_event(
            state, "prepare_decision",
            intent=intent_result.intent,
            mentions=len(mentions),
            policy_mode=policy_decision.mode.value,
        ),
    }


def node_decide_action(state: AgentState) -> Dict[str, Any]:
    """Deterministic decision mapping."""
    perception = state.get("perception_result")
    policy_decision = state.get("policy_decision")
    resolved = state.get("resolution_results", {})
    typed_mentions = state.get("typed_mentions") or []

    Log.stage("8. Decide Action")
    if not perception or not policy_decision:
        Log.warn("[decide_action] Missing perception or policy; defaulting to chat.")
        decision_v2 = decision_engine.decide_v2(
            perception=perception
            or PerceptionResult(intent="none", mentions=[], confidence=0.0, reasoning="missing"),
            resolution_results=resolved,
            policy_decision=policy_decision
            or proposal_policy_engine.evaluate(
                PolicyInput(confidence=0.0, is_implicit=False, ambiguity=False,
                            history_signal=0.0, conflict=False, risk="low")
            ),
            typed_mentions=typed_mentions,
        )
    else:
        decision_v2 = decision_engine.decide_v2(
            perception=perception,
            resolution_results=resolved,
            policy_decision=policy_decision,
            typed_mentions=typed_mentions,
        )

    Log.info(
        "[decide_action]",
        action=decision_v2.action,
        policy_mode=policy_decision.mode.value if policy_decision else None,
        intent=perception.intent if perception else None,
        mentions=len(perception.mentions) if perception else 0,
        missing_fields=len(decision_v2.missing_fields),
    )
    return {
        "decision_v2": decision_v2,
        "trace_events": trace_event(
            state, "decide_action",
            action=decision_v2.action,
            reason_codes=decision_v2.reason_codes,
        ),
    }
