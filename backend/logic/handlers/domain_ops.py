"""Domain-specific handlers: fire engine, inject voltage, stabilize distortion, log progress."""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from typing import Any, Dict, List

from db.neo4j_client import db_client
from logic.handlers._shared import _extract_label, _get_distortion_penalty, _parse_updates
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
from logic.mechanics.explain import explain_energy_step
from models.action_models import (
    FireEnginePayload,
    InjectVoltagePayload,
    LogProgressPayload,
    StabilizeDistortionPayload,
    UserAction,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _recent_burst_count(updates: List[Dict[str, Any]], *, now: datetime, hours: float = 24.0) -> int:
    threshold = now.timestamp() - (hours * 3600.0)
    count = 0
    for entry in updates:
        ts = str(entry.get("timestamp") or "").replace("Z", "+00:00")
        if not ts:
            continue
        try:
            dt = datetime.fromisoformat(ts)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        except Exception:
            continue
        if dt.timestamp() >= threshold:
            count += 1
    return count


def _consistency_score(updates: List[Dict[str, Any]], *, now: datetime, days: int = 7) -> float:
    seen_days = set()
    threshold = now.timestamp() - (days * 86400.0)
    for entry in updates:
        ts = str(entry.get("timestamp") or "").replace("Z", "+00:00")
        if not ts:
            continue
        try:
            dt = datetime.fromisoformat(ts)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        except Exception:
            continue
        if dt.timestamp() >= threshold:
            seen_days.add(dt.date().isoformat())
    return min(1.0, len(seen_days) / float(max(days, 1)))


def _dt_hours_from_props(props: Dict[str, Any]) -> float:
    # Last user-visible update gives the most stable experience for decay behavior.
    return elapsed_hours(props.get("updated_at") or props.get("last_fired") or props.get("created_at"))


async def handle_fire_engine(action: UserAction) -> Dict[str, Any]:
    """Fire an ENGINE node using deterministic RPM evolution and passive energy flow."""
    p = FireEnginePayload(**action.payload)
    now = datetime.now(timezone.utc)
    timestamp = now.isoformat()

    result = await db_client.execute_query(
        "MATCH (n:Entity {id: $id}) RETURN properties(n) as props",
        {"id": p.node_id},
    )
    if not result:
        raise RuntimeError("Engine not found.")

    props = result[0]["props"]

    action.previous_state = {
        "node_id": p.node_id,
        "voltage": props.get("voltage", 0),
        "rpm": props.get("rpm", 0),
        "activity_ema": props.get("activity_ema", 0),
        "effective_voltage": props.get("effective_voltage", 0),
        "updates_json": props.get("updates_json", "[]"),
    }

    blocking = await _get_distortion_penalty(p.node_id)
    penalty = float(blocking.get("penalty", 0.0))
    keep_factor = max(0.1, float(blocking.get("keep_factor", 1.0)))

    dt_hours = _dt_hours_from_props(props)
    decayed_voltage = decay_voltage(float(props.get("voltage", 0.0)), dt_hours)

    activity_prev = float(props.get("activity_ema", 0.0))
    activity_ema = decay_activity_ema(activity_prev, dt_hours)
    activity_ema += MECHANICS.rpm.fire_activity_boost * keep_factor

    current_rpm = float(props.get("rpm", 0.0))
    new_rpm = evolve_rpm(current_rpm, activity_ema, max(1.0, dt_hours))

    passive_gain = passive_voltage_from_rpm(new_rpm, max(1.0, dt_hours))
    new_voltage = saturating_increment(decayed_voltage, passive_gain)
    effective = (new_voltage + passive_gain) * keep_factor
    overdrive = new_rpm >= 90.0

    updates = _parse_updates(props.get("updates_json", "[]"))
    updates.append(
        {
            "timestamp": timestamp,
            "message": p.message,
            "type": "progress",
            "rpm_before": round(current_rpm, 3),
            "rpm_after": round(new_rpm, 3),
            "activity_ema": round(activity_ema, 4),
            "passive_gain": round(passive_gain, 4),
            "block_penalty": round(penalty, 4),
            "blocking_distortions": blocking.get("distortions", []),
            "overdrive": overdrive,
            "energy_debug": explain_energy_step(
                dt_hours=dt_hours,
                before_voltage=float(props.get("voltage", 0.0)),
                decayed_voltage=decayed_voltage,
                passive_gain=passive_gain,
                penalty_factor=keep_factor,
                effective_voltage=effective,
            ),
        }
    )

    await db_client.execute_query(
        """
        MATCH (n:Entity {id: $id})
        SET n.rpm = $rpm,
            n.activity_ema = $activity_ema,
            n.voltage = $voltage,
            n.effective_voltage = $effective_voltage,
            n.distortion_penalty = $distortion_penalty,
            n.last_fired = $timestamp,
            n.updates_json = $updates,
            n.updated_at = $timestamp
        """,
        {
            "id": p.node_id,
            "rpm": round(new_rpm, 4),
            "activity_ema": round(activity_ema, 4),
            "voltage": round(new_voltage, 4),
            "effective_voltage": round(effective, 4),
            "distortion_penalty": round(penalty, 4),
            "timestamp": timestamp,
            "updates": json.dumps(updates),
        },
    )

    return {
        "success": True,
        "rpm": round(new_rpm, 3),
        "voltage": round(new_voltage, 3),
        "effective_voltage": round(effective, 3),
        "overdrive": overdrive,
        "block_penalty": round(penalty, 3),
        "blocking_distortions": blocking.get("distortions", []),
        "message": "Engine fired with resistance." if penalty > 0 else "Engine fired.",
    }


async def handle_inject_voltage(action: UserAction) -> Dict[str, Any]:
    """Inject voltage using deterministic decay, accumulation, and distortion penalty."""
    p = InjectVoltagePayload(**action.payload)
    now = datetime.now(timezone.utc)
    timestamp = now.isoformat()

    result = await db_client.execute_query(
        "MATCH (n:Entity {id: $id}) RETURN properties(n) as props, labels(n) as labels",
        {"id": p.node_id},
    )
    if not result:
        raise RuntimeError("Node not found.")

    props = result[0]["props"]
    label = _extract_label(result[0].get("labels", []))

    action.previous_state = {
        "node_id": p.node_id,
        "voltage": props.get("voltage", 0),
        "rpm": props.get("rpm", 0),
        "activity_ema": props.get("activity_ema", 0),
        "stability": props.get("stability", 1.0),
        "charge": props.get("charge", 0),
        "effective_voltage": props.get("effective_voltage", 0),
        "updates_json": props.get("updates_json", "[]"),
    }

    blocking = await _get_distortion_penalty(p.node_id)
    penalty = float(blocking.get("penalty", 0.0))
    keep_factor = max(0.1, float(blocking.get("keep_factor", 1.0)))

    dt_hours = _dt_hours_from_props(props)
    current_voltage = float(props.get("voltage", 0.0))
    decayed_voltage = decay_voltage(current_voltage, dt_hours)

    updates = _parse_updates(props.get("updates_json", "[]"))
    burst_count = _recent_burst_count(updates, now=now)
    consistency = _consistency_score(updates, now=now)

    if label == "ANCHOR":
        delta_voltage = anchor_accumulation(
            effort_norm=float(p.voltage_boost),
            consistency_score=consistency,
            burst_events_last_24h=burst_count,
        )
    else:
        delta_voltage = max(0.0, float(p.voltage_boost)) * keep_factor

    new_voltage = saturating_increment(decayed_voltage, delta_voltage)

    current_rpm = float(props.get("rpm", 0.0))
    activity_prev = float(props.get("activity_ema", 0.0))
    activity_ema = decay_activity_ema(activity_prev, dt_hours)
    if label == "ENGINE":
        activity_ema += float(p.voltage_boost) * MECHANICS.rpm.inject_activity_coeff * keep_factor
    new_rpm = evolve_rpm(current_rpm, activity_ema, max(1.0, dt_hours)) if label == "ENGINE" else current_rpm

    passive_gain = passive_voltage_from_rpm(new_rpm, max(0.5, dt_hours))
    effective = (new_voltage + passive_gain) * keep_factor

    current_stability = float(props.get("stability", 1.0))
    stability_boost = 0.0
    if label == "ANCHOR":
        stability_boost = (
            MECHANICS.anchor.stability_gain_coeff
            * math.log1p(max(delta_voltage, 0.0))
            * keep_factor
        )
    new_stability = min(1.0, current_stability + stability_boost)

    current_charge = float(props.get("charge", 0.0))
    charge_boost = (
        float(p.voltage_boost) * MECHANICS.pulse.charge_gain_coeff * keep_factor
        if label == "PULSE"
        else 0.0
    )
    new_charge = saturating_increment(current_charge, charge_boost)

    updates.append(
        {
            "timestamp": timestamp,
            "message": p.message,
            "type": "progress",
            "voltage_boost": round(delta_voltage, 4),
            "stability_boost": round(stability_boost, 4),
            "charge_boost": round(charge_boost, 4),
            "rpm_after": round(new_rpm, 4),
            "block_penalty": round(penalty, 4),
            "blocking_distortions": blocking.get("distortions", []),
            "engagement": {
                "burst_events_last_24h": burst_count,
                "consistency_score": round(consistency, 4),
            },
            "energy_debug": explain_energy_step(
                dt_hours=dt_hours,
                before_voltage=current_voltage,
                decayed_voltage=decayed_voltage,
                passive_gain=passive_gain,
                penalty_factor=keep_factor,
                effective_voltage=effective,
            ),
        }
    )

    set_clauses = [
        "n.voltage = $voltage",
        "n.effective_voltage = $effective_voltage",
        "n.distortion_penalty = $distortion_penalty",
        "n.updates_json = $updates",
        "n.updated_at = $timestamp",
    ]
    params: Dict[str, Any] = {
        "id": p.node_id,
        "voltage": round(new_voltage, 4),
        "effective_voltage": round(effective, 4),
        "distortion_penalty": round(penalty, 4),
        "updates": json.dumps(updates),
        "timestamp": timestamp,
    }

    if label == "ANCHOR":
        set_clauses.append("n.stability = $stability")
        params["stability"] = round(new_stability, 4)

    if label == "ENGINE":
        set_clauses.extend(["n.rpm = $rpm", "n.activity_ema = $activity_ema", "n.last_fired = $timestamp"])
        params["rpm"] = round(new_rpm, 4)
        params["activity_ema"] = round(activity_ema, 4)

    if label == "PULSE":
        set_clauses.append("n.charge = $charge")
        params["charge"] = round(new_charge, 4)

    await db_client.execute_query(f"MATCH (n:Entity {{id: $id}}) SET {', '.join(set_clauses)}", params)

    return {
        "success": True,
        "message": "Signal injected.",
        "voltage": round(new_voltage, 3),
        "effective_voltage": round(effective, 3),
        "rpm": round(new_rpm, 3),
        "block_penalty": round(penalty, 3),
        "blocking_distortions": blocking.get("distortions", []),
    }


async def handle_stabilize_distortion(action: UserAction) -> Dict[str, Any]:
    """Stabilize a DISTORTION node and archive it."""
    p = StabilizeDistortionPayload(**action.payload)
    timestamp = _now_iso()

    result = await db_client.execute_query(
        "MATCH (n:Entity {id: $id}) RETURN properties(n) as props, labels(n) as labels",
        {"id": p.node_id},
    )
    if not result:
        raise RuntimeError("Distortion not found.")

    props = result[0]["props"]

    action.previous_state = {
        "node_id": p.node_id,
        "labels": result[0].get("labels", []),
        "archived": props.get("archived", False),
        "updates_json": props.get("updates_json", "[]"),
    }

    updates = _parse_updates(props.get("updates_json", "[]"))
    updates.append(
        {
            "timestamp": timestamp,
            "message": f"Stabilized: {p.solution}",
            "type": "completed",
            "stabilized": True,
        }
    )

    await db_client.execute_query(
        """
        MATCH (n:Entity {id: $id})
        REMOVE n:DISTORTION
        SET n:ARCHIVE,
            n.stabilized_at = $timestamp,
            n.solution = $solution,
            n.updates_json = $updates,
            n.updated_at = $timestamp,
            n.archived = true,
            n.archived_at = $timestamp,
            n.access_count = 0,
            n.compression = 1.0,
            n.distortion_penalty = 0.0,
            n.effective_voltage = coalesce(n.voltage, 0.0)
        """,
        {
            "id": p.node_id,
            "timestamp": timestamp,
            "solution": p.solution,
            "updates": json.dumps(updates),
        },
    )

    return {"success": True, "message": "Distortion stabilized. System integrity restored."}


async def handle_log_progress(action: UserAction) -> Dict[str, Any]:
    """Log a progress entry and apply deterministic voltage gain."""
    p = LogProgressPayload(**action.payload)
    now = datetime.now(timezone.utc)
    timestamp = now.isoformat()

    result = await db_client.execute_query(
        "MATCH (n:Entity {id: $id}) RETURN properties(n) as props, labels(n) as labels",
        {"id": p.node_id},
    )
    if not result:
        raise RuntimeError("Log progress failed: Target node not found.")

    props = result[0]["props"]
    label = _extract_label(result[0].get("labels", []))
    updates = _parse_updates(props.get("updates_json", "[]"))

    blocking = await _get_distortion_penalty(p.node_id)
    keep_factor = max(0.1, float(blocking.get("keep_factor", 1.0)))
    penalty = float(blocking.get("penalty", 0.0))

    dt_hours = _dt_hours_from_props(props)
    decayed_voltage = decay_voltage(float(props.get("voltage", 0.0)), dt_hours)
    burst_count = _recent_burst_count(updates, now=now)
    consistency = _consistency_score(updates, now=now)

    if label == "ANCHOR":
        delta_voltage = anchor_accumulation(
            effort_norm=float(p.voltage),
            consistency_score=consistency,
            burst_events_last_24h=burst_count,
        )
    else:
        delta_voltage = float(p.voltage) * keep_factor

    new_voltage = saturating_increment(decayed_voltage, delta_voltage)
    effective = new_voltage * keep_factor

    updates.append(
        {
            "timestamp": timestamp,
            "message": p.message,
            "type": "progress",
            "voltage_boost": round(delta_voltage, 4),
            "block_penalty": round(penalty, 4),
            "blocking_distortions": blocking.get("distortions", []),
        }
    )

    cypher = """
        MATCH (n:Entity {id: $node_id})
        CREATE (prog:Progress {
            id: apoc.create.uuid(),
            message: $message,
            voltage: $voltage,
            timestamp: datetime()
        })
        CREATE (n)-[:HAS_PROGRESS]->(prog)
        SET n.voltage = $new_voltage,
            n.effective_voltage = $effective_voltage,
            n.distortion_penalty = $distortion_penalty,
            n.updates_json = $updates,
            n.updated_at = $updated_at
        RETURN prog.id as progress_id, n.name as node_name
    """
    result = await db_client.execute_query(
        cypher,
        {
            "node_id": p.node_id,
            "message": p.message,
            "voltage": p.voltage,
            "new_voltage": round(new_voltage, 4),
            "effective_voltage": round(effective, 4),
            "distortion_penalty": round(penalty, 4),
            "updates": json.dumps(updates),
            "updated_at": timestamp,
        },
    )

    if not result:
        raise RuntimeError("Log progress failed: Target node not found.")

    return {
        "success": True,
        "message": f"Logged progress on '{result[0].get('node_name', p.node_id)}'",
        "data": result[0],
        "voltage": round(new_voltage, 3),
        "effective_voltage": round(effective, 3),
        "block_penalty": round(penalty, 3),
    }
