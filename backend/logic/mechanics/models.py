from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class DecayProfile:
    half_life_hours: float
    floor_ratio: float
    inactivity_grace_hours: float


@dataclass(frozen=True)
class EngagementProfile:
    effort_weight: float
    consistency_weight: float
    novelty_weight: float
    anti_spam_penalty: float


@dataclass(frozen=True)
class EnergyState:
    node_id: str
    voltage: float
    rpm: float
    distortion: float
    updated_at: datetime
    effective_voltage: float


@dataclass(frozen=True)
class FlowState:
    edge_id: str
    source_id: str
    target_id: str
    direction: str
    magnitude: float
    efficiency: float
    loss: float
    blocked_factor: float


@dataclass(frozen=True)
class NodeMetrics:
    node_id: str
    input_energy: float
    output_energy: float
    net_energy: float
    bottleneck_score: float
    distortion_score: float
    debug: dict = field(default_factory=dict)
