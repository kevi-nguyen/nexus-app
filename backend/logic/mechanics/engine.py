from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping

from logic.mechanics.config import MECHANICS, DistortionConfig, FlowConfig
from logic.mechanics.models import EnergyState, FlowState, NodeMetrics


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def saturating_increment(current: float, delta: float, capacity: float = 100.0) -> float:
    """Natural cap that asymptotically approaches capacity without hard clamp."""
    cur = max(0.0, float(current))
    if delta <= 0.0:
        return cur
    headroom = max(0.0, capacity - cur)
    if headroom <= 1e-6:
        return cur
    applied = headroom * (1.0 - math.exp(-delta / max(headroom, 1e-6)))
    return cur + applied


def parse_timestamp(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc)
    text = str(value or "").strip()
    if not text:
        return datetime.now(timezone.utc)
    text = text.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
    except Exception:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def elapsed_hours(since: Any, *, now: datetime | None = None) -> float:
    end = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    start = parse_timestamp(since)
    delta = (end - start).total_seconds() / 3600.0
    return max(0.0, delta)


def decay_multiplier(dt_hours: float, *, half_life_hours: float | None = None, floor_ratio: float | None = None) -> float:
    cfg = MECHANICS.decay
    hl = half_life_hours if half_life_hours is not None else cfg.half_life_hours
    floor = floor_ratio if floor_ratio is not None else cfg.floor_ratio
    if dt_hours <= 0.0:
        return 1.0
    return float(floor + (1.0 - floor) * math.exp(-math.log(2.0) * dt_hours / max(hl, 1e-6)))


def decay_voltage(voltage_prev: float, dt_hours: float) -> float:
    return max(0.0, float(voltage_prev) * decay_multiplier(dt_hours))


def anchor_accumulation(
    *,
    effort_norm: float,
    consistency_score: float,
    burst_events_last_24h: int,
) -> float:
    cfg = MECHANICS.anchor
    bounded_effort = clamp(float(effort_norm), 0.0, cfg.effort_norm_max)
    quality_factor = 1.0 + min(cfg.quality_cap, max(0.0, float(consistency_score)) * cfg.consistency_weight)
    spam_penalty = max(cfg.min_spam_penalty, 1.0 / (1.0 + max(0, burst_events_last_24h) * cfg.anti_spam_coeff))
    return cfg.base_gain * math.log1p(bounded_effort) * quality_factor * spam_penalty


def decay_activity_ema(activity_ema_prev: float, dt_hours: float) -> float:
    if dt_hours <= 0.0:
        return max(0.0, float(activity_ema_prev))
    tau = max(MECHANICS.rpm.activity_decay_tau_hours, 1e-6)
    return max(0.0, float(activity_ema_prev) * math.exp(-dt_hours / tau))


def rpm_target(activity_ema: float) -> float:
    cfg = MECHANICS.rpm
    return cfg.rpm_max * (1.0 - math.exp(-max(0.0, float(activity_ema)) / max(cfg.rpm_scale, 1e-6)))


def evolve_rpm(rpm_prev: float, activity_ema: float, dt_hours: float) -> float:
    cfg = MECHANICS.rpm
    target = rpm_target(activity_ema)
    blend = 1.0 - math.exp(-max(0.0, dt_hours) / max(cfg.rpm_tau_hours, 1e-6))
    rpm = float(rpm_prev) + (target - float(rpm_prev)) * blend
    return clamp(rpm, 0.0, cfg.rpm_max)


def passive_voltage_from_rpm(rpm: float, dt_hours: float) -> float:
    cfg = MECHANICS.rpm
    return max(0.0, cfg.passive_coeff * max(0.0, float(rpm)) * max(0.0, dt_hours))


def severity_to_score(value: Any, *, cfg: DistortionConfig | None = None) -> float:
    config = cfg or MECHANICS.distortion
    if isinstance(value, (int, float)):
        return clamp(float(value), 0.0, config.severity_scale)

    text = str(value or "").strip().lower()
    if text in config.severity_map:
        return config.severity_map[text]

    try:
        return clamp(float(text), 0.0, config.severity_scale)
    except Exception:
        return config.severity_map["medium"]


def distortion_load(active_distortions: Iterable[Mapping[str, Any]]) -> float:
    cfg = MECHANICS.distortion
    total = 0.0
    for item in active_distortions:
        total += severity_to_score(item.get("severity")) / max(cfg.severity_scale, 1e-6)
    return max(0.0, total)


def distortion_penalty_factor(distortion_load_value: float) -> float:
    cfg = MECHANICS.distortion
    raw = 1.0 / (1.0 + max(0.0, distortion_load_value) * cfg.penalty_coeff)
    min_keep = 1.0 - cfg.max_penalty
    return clamp(raw, min_keep, 1.0)


def decay_distortion(distortion_prev: float, dt_hours: float, addressed_events: int = 0) -> float:
    cfg = MECHANICS.distortion
    decayed = max(0.0, float(distortion_prev)) * math.exp(-max(0.0, dt_hours) / max(cfg.half_life_hours, 1e-6))
    recovery = cfg.recovery_coeff * max(0, addressed_events)
    return max(0.0, decayed - recovery)


def effective_voltage(
    *,
    voltage_prev: float,
    rpm_prev: float,
    dt_hours: float,
    distortion_load_value: float,
) -> float:
    voltage_t = decay_voltage(voltage_prev, dt_hours)
    passive_gain = passive_voltage_from_rpm(rpm_prev, dt_hours)
    penalty = distortion_penalty_factor(distortion_load_value)
    return max(0.0, (voltage_t + passive_gain) * penalty)


def energy_state(
    *,
    node_id: str,
    voltage_prev: float,
    rpm_prev: float,
    distortion_prev: float,
    updated_at: Any,
    dt_hours: float,
    distortion_load_value: float,
) -> EnergyState:
    distorted = decay_distortion(distortion_prev, dt_hours)
    eff = effective_voltage(
        voltage_prev=voltage_prev,
        rpm_prev=rpm_prev,
        dt_hours=dt_hours,
        distortion_load_value=max(distortion_load_value, distorted),
    )
    return EnergyState(
        node_id=node_id,
        voltage=decay_voltage(voltage_prev, dt_hours),
        rpm=max(0.0, float(rpm_prev)),
        distortion=distorted,
        updated_at=parse_timestamp(updated_at),
        effective_voltage=eff,
    )


def relation_quality(relation_type: str, *, cfg: FlowConfig | None = None) -> float:
    config = cfg or MECHANICS.flow
    return float(config.relation_quality.get(str(relation_type or "").upper(), config.default_relation_quality))


def edge_flow(
    *,
    edge_id: str,
    source_id: str,
    target_id: str,
    source_effective_voltage: float,
    edge_weight: float,
    relation_type: str,
    congestion_factor: float,
    penalty_factor: float,
) -> FlowState:
    flow_cfg = MECHANICS.flow
    rel = str(relation_type or "RELATED_TO").upper()
    direction_sign = -1.0 if rel == "BLOCKS" else 1.0
    weight = max(0.0, float(edge_weight))
    quality = relation_quality(rel, cfg=flow_cfg)
    congestion = clamp(float(congestion_factor), 0.0, flow_cfg.max_congestion)
    efficiency = clamp(flow_cfg.base_efficiency * quality * (1.0 - congestion), 0.0, 1.0)
    pen = clamp(float(penalty_factor), 0.1, 1.0)

    raw_flow = max(0.0, float(source_effective_voltage)) * weight * direction_sign
    transmitted = raw_flow * efficiency * pen
    loss = max(0.0, abs(raw_flow) - abs(transmitted))

    direction = "source_to_target" if transmitted >= 0 else "target_to_source"
    return FlowState(
        edge_id=edge_id,
        source_id=source_id,
        target_id=target_id,
        direction=direction,
        magnitude=abs(transmitted),
        efficiency=efficiency,
        loss=loss,
        blocked_factor=1.0 - pen,
    )


def compute_node_metrics(
    *,
    node_id: str,
    input_energy: float,
    output_energy: float,
    distortion_score: float,
) -> NodeMetrics:
    inp = max(0.0, float(input_energy))
    out = max(0.0, float(output_energy))
    net = inp - out
    throughput = max(inp, out, 1e-6)
    bottleneck = clamp(abs(net) / throughput, 0.0, 1.0)
    return NodeMetrics(
        node_id=node_id,
        input_energy=inp,
        output_energy=out,
        net_energy=net,
        bottleneck_score=bottleneck,
        distortion_score=clamp(float(distortion_score), 0.0, 1.0),
        debug={"throughput": throughput},
    )
