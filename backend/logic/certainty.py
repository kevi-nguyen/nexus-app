from __future__ import annotations

from typing import Any, Dict

from logic.mechanics import MECHANICS


class CertaintyScorer:

    @property
    def PROPOSAL_THRESHOLD(self) -> float:
        """Read threshold from config at call time, not at import time."""
        return MECHANICS.policy.proposal_threshold

    @staticmethod
    def _resolution_score(resolution_results: Dict[str, Any]) -> float:
        if not resolution_results:
            return 0.8

        score_map = {
            "resolved": 1.0,
            "not_found": 0.8,
            "ambiguous": 0.25,
        }
        scores = []
        for result in resolution_results.values():
            status = str(result.get("status") or "not_found")
            base = score_map.get(status, 0.5)
            if result.get("type_compatible") is False:
                base *= 0.6
            scores.append(base)
        return sum(scores) / len(scores)

    @staticmethod
    def _slot_score(required_count: int, missing_count: int) -> float:
        if required_count <= 0:
            return 1.0
        present = max(0, required_count - missing_count)
        return present / required_count

    @classmethod
    def score(
        cls,
        *,
        intent_confidence: float,
        resolution_results: Dict[str, Any],
        required_count: int,
        missing_count: int,
        has_conflict: bool,
    ) -> Dict[str, float]:
        intent = max(0.0, min(1.0, float(intent_confidence or 0.0)))
        resolution = cls._resolution_score(resolution_results)
        slots = cls._slot_score(required_count, missing_count)
        conflict = 0.0 if has_conflict else 1.0

        overall = (
            intent * MECHANICS.policy.certainty_intent_weight
            + resolution * MECHANICS.policy.certainty_resolution_weight
            + slots * MECHANICS.policy.certainty_slot_weight
            + conflict * MECHANICS.policy.certainty_conflict_weight
        )

        # Read threshold dynamically from config (not stale class attribute)
        threshold = MECHANICS.policy.proposal_threshold

        return {
            "overall": round(overall, 4),
            "intent": round(intent, 4),
            "resolution": round(resolution, 4),
            "slot_completeness": round(slots, 4),
            "conflict": round(conflict, 4),
            "threshold": threshold,
        }


certainty_scorer = CertaintyScorer()
