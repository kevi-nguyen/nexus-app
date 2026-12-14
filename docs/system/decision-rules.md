# Decision Rules

## Policy Layer

Policy is deterministic and code-owned in `backend/logic/proposal_policy.py`.

Main reason codes:
- `LOW_CONFIDENCE`
- `AMBIGUOUS_TARGET`
- `TYPE_CONFLICT`
- `HIGH_RISK_ACTION`
- `NO_ACTIONABLE_SIGNAL`
- `IMPLICIT_NON_LOW_RISK`
- `EXPLICIT_OR_LOW_RISK`
- `USER_PREF_*`

Policy returns:
- `mode`
- `reasons`
- `thresholds`
- `feature_snapshot`

## Certainty Layer

Certainty is weighted by configured values in `MECHANICS.policy`:
- intent confidence
- resolution quality
- required slot completeness
- type conflict signal

## Decision Layer

Decision output (`ActionDecisionV2`) includes:
- action
- reason
- reason_codes
- thresholds
- feature_snapshot
- confidence_breakdown

This metadata is propagated into proposal `decision_meta` and trace logs.
