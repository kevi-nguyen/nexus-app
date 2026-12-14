# Debug Playbook

## 1) Verify Decision Outcome

- Inspect `decision_meta` in chat response.
- Check `reason_codes`, `thresholds`, and `feature_snapshot`.
- Confirm policy reason codes align with expected mode.

## 2) Verify LangGraph Trace

- Inspect `trace.events` in response.
- Confirm node order and per-node summary fields.
- Correlate with `request_id` and `turn_id` in logs.

## 3) Verify Mechanics Drift

- Compare node `voltage`, `effective_voltage`, `distortion_penalty`.
- Verify edge `flow` fields: direction, magnitude, efficiency, loss.
- Run mechanics tests:

```bash
cd backend
../.venv/bin/python -m pytest tests/test_mechanics_engine.py tests/test_mechanics_simulation.py -q
```

## 4) Verify Proposal Execution Audit

- Query action history for latest `Action` nodes.
- Confirm `decision_meta_json` persisted.
- Ensure `ACTED_ON` relationship exists for target nodes.
