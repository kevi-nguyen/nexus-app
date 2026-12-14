# Tuning Parameters

Centralized in `backend/logic/mechanics/config.py`.

## AnchorConfig
- `base_gain`
- `effort_norm_max`
- `consistency_weight`
- `quality_cap`
- `anti_spam_coeff`
- `min_spam_penalty`
- `stability_gain_coeff`

## DecayConfig
- `half_life_hours`
- `floor_ratio`
- `inactivity_grace_hours`

## RpmConfig
- `rpm_max`
- `rpm_scale`
- `rpm_tau_hours`
- `activity_decay_tau_hours`
- `passive_coeff`
- `fire_activity_boost`
- `inject_activity_coeff`

## DistortionConfig
- `severity_scale`
- `penalty_coeff`
- `max_penalty`
- `half_life_hours`
- `recovery_coeff`
- `severity_map`
- `severity_penalty_map`

## PulseConfig
- `charge_gain_coeff`
- `anchor_effect_coeff`
- `anchor_consistency_baseline`
- `engine_effect_coeff`
- `pulse_effect_coeff`
- `default_effect_coeff`

## FlowConfig
- `base_efficiency`
- `default_relation_quality`
- `max_congestion`
- `relation_quality`

## PolicyThresholdConfig
- `proposal_threshold`
- `low_confidence_threshold`
- `router_fallback_confidence`
- `create_intent_gate`
- certainty weight terms
