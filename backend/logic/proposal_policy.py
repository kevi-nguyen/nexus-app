from typing import Optional

from logic.mechanics import MECHANICS
from models.pipeline import PolicyDecision, PolicyInput, ProposalMode


class ProposalPolicyEngine:
    """Deterministic proposal policy with stable reason codes and threshold metadata."""

    def evaluate(
        self,
        payload: PolicyInput,
        proposal_style: Optional[str] = None,
    ) -> PolicyDecision:
        reasons: list[str] = []
        thresholds = {
            "low_confidence": MECHANICS.policy.low_confidence_threshold,
            "proposal_threshold": MECHANICS.policy.proposal_threshold,
        }
        feature_snapshot = {
            "confidence": round(float(payload.confidence), 4),
            "ambiguity": bool(payload.ambiguity),
            "conflict": bool(payload.conflict),
            "risk": payload.risk,
            "is_implicit": bool(payload.is_implicit),
            "history_signal": round(float(payload.history_signal), 4),
            "proposal_style": proposal_style or "auto",
        }

        if payload.confidence < MECHANICS.policy.low_confidence_threshold:
            reasons.append("LOW_CONFIDENCE")
            return PolicyDecision(
                mode=ProposalMode.ASK,
                reasons=reasons,
                thresholds=thresholds,
                feature_snapshot=feature_snapshot,
            )

        if payload.ambiguity:
            reasons.append("AMBIGUOUS_TARGET")
            return PolicyDecision(
                mode=ProposalMode.ASK,
                reasons=reasons,
                thresholds=thresholds,
                feature_snapshot=feature_snapshot,
            )

        if payload.conflict:
            reasons.append("TYPE_CONFLICT")
            return PolicyDecision(
                mode=ProposalMode.ASK,
                reasons=reasons,
                thresholds=thresholds,
                feature_snapshot=feature_snapshot,
            )

        if payload.risk == "high":
            reasons.append("HIGH_RISK_ACTION")
            return PolicyDecision(
                mode=ProposalMode.ASK,
                reasons=reasons,
                thresholds=thresholds,
                feature_snapshot=feature_snapshot,
            )

        if payload.confidence <= 0.0 and payload.history_signal <= 0.0:
            reasons.append("NO_ACTIONABLE_SIGNAL")
            return PolicyDecision(
                mode=ProposalMode.IGNORE,
                reasons=reasons,
                thresholds=thresholds,
                feature_snapshot=feature_snapshot,
            )

        if payload.is_implicit and payload.risk != "low":
            reasons.append("IMPLICIT_NON_LOW_RISK")
            return PolicyDecision(
                mode=ProposalMode.ASK,
                reasons=reasons,
                thresholds=thresholds,
                feature_snapshot=feature_snapshot,
            )

        if proposal_style == "ask-heavy":
            reasons.append("USER_PREF_ASK_HEAVY")
            return PolicyDecision(
                mode=ProposalMode.ASK,
                reasons=reasons,
                thresholds=thresholds,
                feature_snapshot=feature_snapshot,
            )

        reasons.append("EXPLICIT_OR_LOW_RISK")
        if proposal_style == "suggest":
            reasons.append("USER_PREF_SUGGEST")

        return PolicyDecision(
            mode=ProposalMode.SUGGEST,
            reasons=reasons,
            thresholds=thresholds,
            feature_snapshot=feature_snapshot,
        )


proposal_policy_engine = ProposalPolicyEngine()
