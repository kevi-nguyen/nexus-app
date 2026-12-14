from __future__ import annotations

from typing import Any, Dict


def explain_energy_step(
    *,
    dt_hours: float,
    before_voltage: float,
    decayed_voltage: float,
    passive_gain: float,
    penalty_factor: float,
    effective_voltage: float,
) -> Dict[str, Any]:
    return {
        "dt_hours": round(float(dt_hours), 4),
        "before_voltage": round(float(before_voltage), 4),
        "decayed_voltage": round(float(decayed_voltage), 4),
        "passive_gain": round(float(passive_gain), 4),
        "penalty_factor": round(float(penalty_factor), 4),
        "effective_voltage": round(float(effective_voltage), 4),
    }


def explain_decision_meta(
    *,
    reason_codes: list[str],
    thresholds: Dict[str, float],
    feature_snapshot: Dict[str, Any],
) -> Dict[str, Any]:
    return {
        "reason_codes": list(reason_codes),
        "thresholds": {k: float(v) for k, v in thresholds.items()},
        "features": feature_snapshot,
    }
