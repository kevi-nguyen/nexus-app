from __future__ import annotations

from typing import Any, Dict, List

from logic.certainty import certainty_scorer
from logic.mechanics import MECHANICS
from logic.metadata_schema import REQUIRED_METADATA_FIELDS, normalize_node_payload
from models.pipeline import (
    ActionDecisionV2,
    ClarificationQuestion,
    PerceptionResult,
    PolicyDecision,
    ProposalMode,
)


class DecisionEngine:
    _ENGINE_SIGNAL_TOKENS = (
        "regularly",
        "habit",
        "routine",
        "daily",
        "weekly",
        "track",
        "practice",
    )
    _DISTORTION_SIGNAL_TOKENS = (
        "struggle",
        "distracted",
        "procrastinate",
        "avoid",
        "blocked",
        "anxious",
        "overwhelmed",
    )

    @staticmethod
    def _question_for_field(field_name: str, label: str, node_name: str) -> str:
        prompts = {
            "outcome": f"What outcome do you want for '{node_name}'?",
            "horizon": "What's the target horizon (for example, 30 days or Q2)?",
            "success_metric": "How should we measure success?",
            "cadence": "What cadence should this run on?",
            "trigger": "What should trigger it?",
            "effort": "How much effort should this take each time?",
            "next_at": "When should the next run happen?",
            "effect": "What effect level should this have?",
            "target_node_ids": "Which existing nodes should this boost?",
            "severity": "How severe is this distortion (low/medium/high or 1-10)?",
            "impact_area": "Which area does this impact most?",
            "hinders_node_ids": "Which anchors or engines does this block?",
            "archive_reason": "What is the archive reason?",
            "archived_at": "When should this be marked archived?",
        }
        return prompts.get(field_name, f"Could you share '{field_name}' for this {label.lower()}?")

    @classmethod
    def _build_clarification_questions(
        cls,
        missing_fields: List[str],
        label: str,
        node_name: str,
        allowed_fields: List[str] | None = None,
        limit: int = 3,
    ) -> List[ClarificationQuestion]:
        allowed = set(allowed_fields or [])
        unique_missing: List[str] = []
        for field in missing_fields:
            if not field:
                continue
            if allowed and field not in allowed:
                continue
            if field in {"id", "type"}:
                continue
            if field not in unique_missing:
                unique_missing.append(field)

        questions: List[ClarificationQuestion] = []
        for field in unique_missing[:limit]:
            questions.append(
                ClarificationQuestion(
                    field=field,
                    question=cls._question_for_field(field, label, node_name),
                    reason=f"required_for_{label.lower()}",
                )
            )
        return questions

    @staticmethod
    def _build_anchor_engine_suggestions(anchor_name: str, metadata: dict | None = None) -> Dict[str, Any]:
        _ = metadata or {}
        engines = [
            {
                "name": f"{anchor_name} Session",
                "label": "Engine",
                "description": f"Regular practice session to build momentum toward {anchor_name.lower()}.",
                "metadata": {
                    "cadence": "daily",
                    "trigger": "scheduled time block",
                    "effort": "30 minutes",
                },
            },
            {
                "name": f"{anchor_name} Review",
                "label": "Engine",
                "description": f"Weekly review to track progress and adjust approach for {anchor_name.lower()}.",
                "metadata": {
                    "cadence": "weekly",
                    "trigger": "end of week",
                    "effort": "15 minutes",
                },
            },
        ]
        return {"engines": engines}

    @staticmethod
    def _build_anchor_distortion_suggestions(anchor_name: str, metadata: dict | None = None) -> Dict[str, Any]:
        _ = metadata or {}
        distortions = [
            {
                "name": f"{anchor_name} Avoidance",
                "label": "Distortion",
                "description": f"Tendency to avoid taking action on {anchor_name.lower()} when it feels hard.",
                "metadata": {
                    "severity": "medium",
                    "impact_area": "consistency",
                },
            },
            {
                "name": f"{anchor_name} Perfectionism",
                "label": "Distortion",
                "description": f"Waiting for perfect conditions before working on {anchor_name.lower()}.",
                "metadata": {
                    "severity": "medium",
                    "impact_area": "momentum",
                },
            },
        ]
        return {"distortions": distortions}

    @staticmethod
    def _build_probing_questions(anchor_name: str) -> List[Dict[str, Any]]:
        return [
            {
                "question": f"How are you planning to work on {anchor_name}?",
                "suggests_type": "Engine",
                "hint": "This will help me suggest habits or routines to support your goal.",
            },
            {
                "question": f"What might get in the way of {anchor_name}?",
                "suggests_type": "Distortion",
                "hint": "Identifying blockers early helps you stay on track.",
            },
            {
                "question": "I'm not sure yet",
                "suggests_type": None,
                "hint": "No worries — you can always add engines and distortions later.",
            },
        ]

    @staticmethod
    def _suggestion_signal_text(primary_name: str, attrs: Dict[str, Any], evidence: List[str]) -> str:
        metadata = attrs.get("metadata") if isinstance(attrs.get("metadata"), dict) else {}
        values = [primary_name]
        values.extend(str(v) for v in attrs.values() if isinstance(v, str))
        values.extend(str(v) for v in metadata.values() if isinstance(v, str))
        values.extend(evidence or [])
        return " ".join(values).lower()

    @classmethod
    def _should_suggest_engine(cls, signal_text: str) -> bool:
        return any(token in signal_text for token in cls._ENGINE_SIGNAL_TOKENS)

    @classmethod
    def _should_suggest_distortion(cls, signal_text: str) -> bool:
        return any(token in signal_text for token in cls._DISTORTION_SIGNAL_TOKENS)

    @staticmethod
    def _relationship_payload(perception: PerceptionResult) -> List[Dict[str, Any]]:
        rels: List[Dict[str, Any]] = []
        for rel in perception.relationship_mentions:
            rels.append(
                {
                    "source": rel.source,
                    "target": rel.target,
                    "relation_type": rel.relation_type.value,
                    "confidence": rel.confidence,
                    "reasoning": rel.reasoning,
                    "metadata": rel.metadata,
                }
            )
        return rels

    @staticmethod
    def decide_v2(
        perception: PerceptionResult,
        resolution_results: Dict[str, Any],
        policy_decision: PolicyDecision,
        typed_mentions: list | None = None,
    ) -> ActionDecisionV2:
        """Deterministic decision mapper with explicit reason codes and threshold trace."""
        intent = perception.intent
        mentions = perception.mentions
        policy_mode = policy_decision.mode
        thresholds = {
            "proposal_threshold": certainty_scorer.PROPOSAL_THRESHOLD,
            "create_intent_gate": MECHANICS.policy.create_intent_gate,
            **(policy_decision.thresholds or {}),
        }
        base_features = {
            "intent": intent,
            "policy_mode": policy_mode.value,
            "mention_count": len(mentions or []),
            "policy_reasons": list(policy_decision.reasons or []),
            **(policy_decision.feature_snapshot or {}),
        }

        def _decision(
            *,
            action: str,
            reason: str,
            reply_message: str = "",
            reason_codes: List[str] | None = None,
            extra_features: Dict[str, Any] | None = None,
            **kwargs: Any,
        ) -> ActionDecisionV2:
            return ActionDecisionV2(
                action=action,
                reason=reason,
                reply_message=reply_message,
                policy_mode=policy_mode,
                reason_codes=list(reason_codes or []),
                thresholds=thresholds,
                feature_snapshot={**base_features, **(extra_features or {})},
                **kwargs,
            )

        if policy_mode == ProposalMode.IGNORE:
            return _decision(
                action="ignore",
                reason="Policy ignored non-actionable turn.",
                reason_codes=["POLICY_IGNORE"],
            )

        if intent in ("none", "query"):
            return _decision(
                action="chat",
                reason=f"Intent {intent} handled as chat.",
                reason_codes=["NON_ACTIONABLE_INTENT"],
            )

        if not mentions:
            return _decision(
                action="chat",
                reason="No mentions extracted.",
                reply_message="I'm not sure which item you are referring to.",
                reason_codes=["NO_MENTIONS"],
            )

        primary = mentions[0]
        primary_name = primary.normalized or primary.text
        resolved = resolution_results.get(primary_name) or {}
        status = resolved.get("status", "not_found")
        node = resolved.get("node")
        candidates = resolved.get("candidates", [])

        if status == "ambiguous" or policy_mode == ProposalMode.ASK:
            return _decision(
                action="clarify",
                reason="Need clarification due to policy or ambiguity.",
                reply_message=f"I want to get this right. Which '{primary_name}' did you mean?",
                ambiguous_candidates=candidates,
                reason_codes=["AMBIGUOUS_OR_POLICY_ASK"],
                extra_features={"primary_status": status},
            )

        entity_label = "Default"
        if typed_mentions:
            entity_label = typed_mentions[0].entity_type.value

        attrs = dict(primary.attributes or {})
        if hasattr(perception, "attributes") and perception.attributes:
            attrs.update(perception.attributes)

        raw_label = str(attrs.get("label") or "").strip()
        if intent == "create":
            if not raw_label or raw_label.lower() == "default":
                if typed_mentions and typed_mentions[0].entity_type.value != "Default":
                    attrs["label"] = typed_mentions[0].entity_type.value
                else:
                    attrs["label"] = "Anchor"
        elif not raw_label:
            attrs["label"] = entity_label

        normalized_payload = normalize_node_payload(
            label=attrs.get("label"),
            name=primary_name,
            attributes=attrs,
        )

        attr_missing = set(normalized_payload["missing_required_fields"])
        perception_missing = {f for f in perception.missing_required_fields if f}
        required_count = len(REQUIRED_METADATA_FIELDS.get(normalized_payload["label"], ()))
        required_fields = list(REQUIRED_METADATA_FIELDS.get(normalized_payload["label"], ()))
        missing_fields = sorted((attr_missing.union(perception_missing)).intersection(required_fields))

        has_conflict = any(
            r.get("type_compatible") is False and r.get("status") == "resolved"
            for r in resolution_results.values()
        )

        confidence_breakdown = certainty_scorer.score(
            intent_confidence=perception.confidence,
            resolution_results=resolution_results,
            required_count=required_count,
            missing_count=len(missing_fields),
            has_conflict=has_conflict,
        )

        relationship_mentions = DecisionEngine._relationship_payload(perception)
        enriched_attrs = {
            **attrs,
            "name": primary_name,
            "label": normalized_payload["label"],
            "description": normalized_payload["description"],
            "metadata": normalized_payload["metadata"],
            "relationship_mentions": relationship_mentions,
            "evidence": perception.evidence,
            "confidence_breakdown": confidence_breakdown,
            "missing_required_fields": missing_fields,
        }

        next_suggestions: Dict[str, Any] = {}
        if intent == "create" and normalized_payload["label"] == "Anchor":
            anchor_metadata = normalized_payload.get("metadata", {})
            next_suggestions["probing_questions"] = DecisionEngine._build_probing_questions(primary_name)
            next_suggestions.update(DecisionEngine._build_anchor_engine_suggestions(primary_name, anchor_metadata))
            next_suggestions.update(DecisionEngine._build_anchor_distortion_suggestions(primary_name, anchor_metadata))

        # NOTE: The certainty gate has been removed from decide_v2.
        # The upstream check_certainty node is the sole gate for missing fields
        # and low confidence. By the time we reach decide_v2, the pipeline has
        # already been validated as READY. This eliminates the double-gate bug
        # where a message could pass check_certainty but get re-routed here.

        if intent == "create":
            if status == "resolved" and node:
                return _decision(
                    action="propose_update",
                    reason="Create intent resolved to existing node.",
                    reply_message=f"I found '{node.get('name')}' already in your graph. I prepared an update proposal.",
                    target_node=node,
                    attributes=enriched_attrs,
                    confidence_breakdown=confidence_breakdown,
                    next_suggestions=next_suggestions,
                    reason_codes=["CREATE_RESOLVED_TO_UPDATE"],
                    extra_features={"primary_status": status},
                )
            return _decision(
                action="propose_create",
                reason="Create intent with no existing node.",
                reply_message=f"I can set this up now. I've prepared a proposal to create '{primary_name}'.",
                attributes=enriched_attrs,
                confidence_breakdown=confidence_breakdown,
                next_suggestions=next_suggestions,
                reason_codes=["CREATE_NEW_NODE"],
                extra_features={"primary_status": status},
            )

        if intent == "update":
            if status == "not_found":
                return _decision(
                    action="propose_create",
                    reason="Update target missing; proposing create.",
                    reply_message=f"I couldn't find '{primary_name}'. I prepared a create proposal instead.",
                    attributes=enriched_attrs,
                    confidence_breakdown=confidence_breakdown,
                    reason_codes=["UPDATE_TARGET_MISSING_PROPOSE_CREATE"],
                    extra_features={"primary_status": status},
                )
            return _decision(
                action="propose_update",
                reason="Update target resolved.",
                reply_message=f"I've prepared updates for '{primary_name}'.",
                target_node=node,
                attributes=enriched_attrs,
                confidence_breakdown=confidence_breakdown,
                reason_codes=["UPDATE_TARGET_RESOLVED"],
                extra_features={"primary_status": status},
            )

        if intent == "delete":
            if status == "not_found":
                return _decision(
                    action="chat",
                    reason="Delete target not found.",
                    reply_message=f"I couldn't find '{primary_name}' to delete.",
                    reason_codes=["DELETE_TARGET_NOT_FOUND"],
                    extra_features={"primary_status": status},
                )
            return _decision(
                action="propose_delete",
                reason="Delete target resolved.",
                reply_message=f"I prepared a deletion proposal for '{primary_name}'.",
                target_node=node,
                confidence_breakdown=confidence_breakdown,
                reason_codes=["DELETE_TARGET_RESOLVED"],
                extra_features={"primary_status": status},
            )

        if intent == "progress":
            if status == "not_found":
                return _decision(
                    action="chat",
                    reason="Progress target not found.",
                    reply_message=f"I couldn't find '{primary_name}' to log progress on.",
                    reason_codes=["PROGRESS_TARGET_NOT_FOUND"],
                    extra_features={"primary_status": status},
                )
            return _decision(
                action="propose_progress",
                reason="Progress target resolved.",
                reply_message=f"I've prepared a progress update for '{primary_name}'.",
                target_node=node,
                attributes=enriched_attrs,
                confidence_breakdown=confidence_breakdown,
                reason_codes=["PROGRESS_TARGET_RESOLVED"],
                extra_features={"primary_status": status},
            )

        if intent == "merge":
            source_name = attrs.get("source", primary_name)
            target_name = attrs.get("target", "")
            source_resolved = resolution_results.get(source_name) or {}
            target_resolved = resolution_results.get(target_name) or {}

            if source_resolved.get("status") == "not_found":
                return _decision(
                    action="chat",
                    reason="Merge source not found.",
                    reply_message=f"I couldn't find '{source_name}' to merge from.",
                    reason_codes=["MERGE_SOURCE_NOT_FOUND"],
                )
            if target_resolved.get("status") == "not_found":
                return _decision(
                    action="chat",
                    reason="Merge target not found.",
                    reply_message=f"I couldn't find '{target_name}' to merge into.",
                    reason_codes=["MERGE_TARGET_NOT_FOUND"],
                )

            return _decision(
                action="propose_merge",
                reason="Merge intent with resolved nodes.",
                reply_message=f"I can link '{source_name}' with '{target_name}'. I've prepared a proposal.",
                attributes=enriched_attrs,
                confidence_breakdown=confidence_breakdown,
                reason_codes=["MERGE_RESOLVED"],
                extra_features={"source": source_name, "target": target_name},
            )

        return _decision(
            action="chat",
            reason=f"Unhandled intent: {intent}",
            reply_message="I can help with that if you provide a bit more detail.",
            reason_codes=["UNHANDLED_INTENT"],
        )


decision_engine = DecisionEngine()
