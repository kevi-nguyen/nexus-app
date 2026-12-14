"""Pulse scheduling — runs due PULSE nodes with deterministic mechanics effects."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict

from db.neo4j_client import db_client
from logic.handlers._shared import _extract_label
from logic.mechanics import (
    MECHANICS,
    anchor_accumulation,
    decay_activity_ema,
    decay_voltage,
    elapsed_hours,
    evolve_rpm,
    passive_voltage_from_rpm,
    saturating_increment,
)


def _advance_next_at(cadence: str, now: datetime) -> str:
    """Calculate the next pulse fire time based on cadence string."""
    text = (cadence or "daily").strip().lower()
    if "hour" in text:
        next_at = now + timedelta(hours=1)
    elif "week" in text:
        next_at = now + timedelta(days=7)
    elif "month" in text:
        next_at = now + timedelta(days=30)
    else:
        next_at = now + timedelta(days=1)
    return next_at.isoformat()


async def run_due_pulses() -> Dict[str, Any]:
    """Run due PULSE nodes and apply BOOSTS effects to target nodes."""
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()

    rows = await db_client.execute_query(
        """
        MATCH (p:Entity:PULSE)-[:BOOSTS]->(t:Entity)
        WHERE coalesce(p.archived, false) = false
          AND coalesce(t.archived, false) = false
          AND datetime(coalesce(p.next_at, p.updated_at, p.created_at)) <= datetime($now)
        RETURN p.id as pulse_id,
               p.name as pulse_name,
               coalesce(p.cadence, 'daily') as cadence,
               coalesce(p.effect, 10) as effect,
               t.id as target_id,
               labels(t) as target_labels,
               properties(t) as target_props
        """,
        {"now": now_iso},
    )

    if not rows:
        return {"success": True, "executed": 0, "targets_updated": 0, "message": "No due pulses."}

    touched_targets = set()
    touched_pulses: Dict[str, Dict[str, Any]] = {}

    for row in rows:
        target_id = row.get("target_id")
        target_props = row.get("target_props") or {}
        labels = row.get("target_labels") or []
        target_label = _extract_label(labels)

        try:
            effect = max(0.0, float(row.get("effect", 10.0)))
        except Exception:
            effect = 10.0

        dt_hours = elapsed_hours(target_props.get("updated_at") or target_props.get("created_at"))
        keep_factor = max(0.1, 1.0 - float(target_props.get("distortion_penalty") or 0.0))

        voltage_prev = float(target_props.get("voltage", 0.0))
        voltage_decayed = decay_voltage(voltage_prev, dt_hours)

        rpm_prev = float(target_props.get("rpm", 0.0))
        activity_prev = float(target_props.get("activity_ema", 0.0))
        activity_ema = decay_activity_ema(activity_prev, dt_hours)

        params: Dict[str, Any] = {"id": target_id, "now": now_iso}
        set_clauses = [
            "t.updated_at = $now",
        ]

        if target_label == "ANCHOR":
            delta = anchor_accumulation(
                effort_norm=effect,
                consistency_score=MECHANICS.pulse.anchor_consistency_baseline,
                burst_events_last_24h=0,
            ) * keep_factor * MECHANICS.pulse.anchor_effect_coeff
            new_stability = min(
                1.0,
                float(target_props.get("stability", 1.0))
                + MECHANICS.anchor.stability_gain_coeff * keep_factor,
            )
            set_clauses.append("t.stability = $stability")
            params["stability"] = round(new_stability, 4)
        elif target_label == "ENGINE":
            activity_ema += effect * MECHANICS.rpm.inject_activity_coeff * keep_factor
            new_rpm = evolve_rpm(rpm_prev, activity_ema, max(1.0, dt_hours))
            rpm_passive = passive_voltage_from_rpm(new_rpm, max(1.0, dt_hours))
            delta = (effect * MECHANICS.pulse.engine_effect_coeff + rpm_passive) * keep_factor
            set_clauses.extend(["t.rpm = $rpm", "t.activity_ema = $activity_ema", "t.last_fired = $now"])
            params["rpm"] = round(new_rpm, 4)
            params["activity_ema"] = round(activity_ema, 4)
        elif target_label == "PULSE":
            delta = effect * MECHANICS.pulse.pulse_effect_coeff * keep_factor
            new_charge = saturating_increment(
                float(target_props.get("charge", 0.0)),
                effect * MECHANICS.pulse.charge_gain_coeff * keep_factor,
            )
            set_clauses.append("t.charge = $charge")
            params["charge"] = round(new_charge, 4)
        else:
            delta = effect * MECHANICS.pulse.default_effect_coeff * keep_factor

        new_voltage = saturating_increment(voltage_decayed, delta)
        effective_voltage = (new_voltage + passive_voltage_from_rpm(rpm_prev, max(0.5, dt_hours))) * keep_factor

        set_clauses.extend(
            [
                "t.voltage = $voltage",
                "t.effective_voltage = $effective_voltage",
                "t.distortion_penalty = $distortion_penalty",
            ]
        )
        params["voltage"] = round(new_voltage, 4)
        params["effective_voltage"] = round(effective_voltage, 4)
        params["distortion_penalty"] = round(1.0 - keep_factor, 4)

        await db_client.execute_query(
            f"MATCH (t:Entity {{id: $id}}) SET {', '.join(set_clauses)}",
            params,
        )

        touched_targets.add(target_id)
        pulse_id = row.get("pulse_id")
        touched_pulses[pulse_id] = {
            "cadence": row.get("cadence") or "daily",
            "name": row.get("pulse_name") or pulse_id,
        }

    for pulse_id, pulse_meta in touched_pulses.items():
        next_at = _advance_next_at(str(pulse_meta["cadence"]), now)
        await db_client.execute_query(
            """
            MATCH (p:Entity {id: $id})
            SET p.last_run_at = $now,
                p.next_at = $next_at,
                p.updated_at = $now
            """,
            {"id": pulse_id, "now": now_iso, "next_at": next_at},
        )

    return {
        "success": True,
        "executed": len(touched_pulses),
        "targets_updated": len(touched_targets),
        "message": "Due pulses executed.",
    }
