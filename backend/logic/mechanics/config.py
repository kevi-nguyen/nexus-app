from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict


@dataclass(frozen=True)
class AnchorConfig:
    base_gain: float = 5.5
    effort_norm_max: float = 100.0
    consistency_weight: float = 0.35
    quality_cap: float = 0.35
    anti_spam_coeff: float = 0.3
    min_spam_penalty: float = 0.25
    stability_gain_coeff: float = 0.02


@dataclass(frozen=True)
class DecayConfig:
    half_life_hours: float = 96.0
    floor_ratio: float = 0.15
    inactivity_grace_hours: float = 6.0


@dataclass(frozen=True)
class RpmConfig:
    rpm_max: float = 100.0
    rpm_scale: float = 30.0
    rpm_tau_hours: float = 8.0
    activity_decay_tau_hours: float = 72.0
    passive_coeff: float = 0.018
    fire_activity_boost: float = 12.0
    inject_activity_coeff: float = 0.35


@dataclass(frozen=True)
class DistortionConfig:
    severity_scale: float = 10.0
    penalty_coeff: float = 0.6
    max_penalty: float = 0.9
    half_life_hours: float = 120.0
    recovery_coeff: float = 0.08
    severity_map: Dict[str, float] = field(
        default_factory=lambda: {
            "low": 2.5,
            "medium": 5.0,
            "high": 8.0,
            "critical": 10.0,
        }
    )
    severity_penalty_map: Dict[str, float] = field(
        default_factory=lambda: {
            "low": 0.15,
            "medium": 0.35,
            "high": 0.6,
            "critical": 0.8,
        }
    )


@dataclass(frozen=True)
class PulseConfig:
    charge_gain_coeff: float = 0.8
    anchor_effect_coeff: float = 1.0
    anchor_consistency_baseline: float = 0.5
    engine_effect_coeff: float = 0.25
    pulse_effect_coeff: float = 0.5
    default_effect_coeff: float = 0.6


@dataclass(frozen=True)
class FlowConfig:
    base_efficiency: float = 0.82
    default_relation_quality: float = 0.75
    max_congestion: float = 0.8
    relation_quality: Dict[str, float] = field(
        default_factory=lambda: {
            "FUELS": 1.0,
            "BOOSTS": 0.95,
            "RELATED_TO": 0.8,
            "ARCHIVES": 0.45,
            "BLOCKS": 0.9,
        }
    )


@dataclass(frozen=True)
class PolicyThresholdConfig:
    proposal_threshold: float = 0.90
    low_confidence_threshold: float = 0.45
    router_fallback_confidence: float = 0.70
    create_intent_gate: float = 0.55
    certainty_intent_weight: float = 0.40
    certainty_resolution_weight: float = 0.25
    certainty_slot_weight: float = 0.25
    certainty_conflict_weight: float = 0.10


@dataclass(frozen=True)
class MechanicsConfig:
    anchor: AnchorConfig = field(default_factory=AnchorConfig)
    decay: DecayConfig = field(default_factory=DecayConfig)
    rpm: RpmConfig = field(default_factory=RpmConfig)
    distortion: DistortionConfig = field(default_factory=DistortionConfig)
    pulse: PulseConfig = field(default_factory=PulseConfig)
    flow: FlowConfig = field(default_factory=FlowConfig)
    policy: PolicyThresholdConfig = field(default_factory=PolicyThresholdConfig)


MECHANICS = MechanicsConfig()
