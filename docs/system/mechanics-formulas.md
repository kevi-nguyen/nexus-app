# Mechanics Formulas

## Anchor Voltage Accumulation

```
delta_v = base_gain * log1p(effort_norm) * quality_factor * spam_penalty
quality_factor = 1 + min(quality_cap, consistency_score * consistency_weight)
spam_penalty = max(min_spam_penalty, 1 / (1 + burst_events_last_24h * anti_spam_coeff))
```

## Time Decay

```
decay_multiplier(dt) = floor_ratio + (1 - floor_ratio) * exp(-ln(2) * dt_hours / half_life_hours)
voltage_t = voltage_prev * decay_multiplier(dt)
```

## Engine RPM and Passive Voltage

```
rpm_target = rpm_max * (1 - exp(-activity_ema / rpm_scale))
rpm_t = rpm_prev + (rpm_target - rpm_prev) * (1 - exp(-dt_hours / rpm_tau_hours))
passive_gain = passive_coeff * rpm_t * dt_hours
```

## Distortion Penalty and Recovery

```
distortion_load = sum(severity_score / severity_scale)
penalty_factor = clamp(1 / (1 + distortion_load * penalty_coeff), 1 - max_penalty, 1)
distortion_t = max(0, distortion_prev * exp(-dt_hours / distortion_half_life) - recovery_coeff * addressed_events)
```

## Effective Voltage

```
effective_voltage = (voltage_t + passive_gain) * penalty_factor
```

## Edge Flow

```
raw_flow = source_effective_voltage * edge_weight * direction_sign
efficiency = base_efficiency * relation_quality * (1 - congestion_factor)
transmitted = raw_flow * efficiency * penalty_factor
loss = |raw_flow| - |transmitted|
```

`direction_sign = -1` for `BLOCKS`, otherwise `+1`.
