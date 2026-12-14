# Data Flow

## Chat Turn Pipeline

1. `chat` endpoint builds state with `request_id` and `turn_id`.
2. LangGraph nodes execute in sequence:
   - prime context
   - heuristic extract
   - router intent
   - specialist perception
   - entity typing
   - resolution
   - policy evaluation
   - decision
   - proposal or chat response
3. Each stage appends compact trace metadata to `trace_events`.
4. Response includes proposal/chat plus optional `decision_meta` and `trace`.

## Mutation Flow

1. Approved proposal -> `ActionExecutor.submit_proposal`.
2. Proposal translated to typed `UserAction`.
3. `ActionValidator` checks payload and safety constraints.
4. Handler applies mutation.
5. `ActionHistory` persists action and optional `decision_meta_json`.

## Mechanics Source of Truth

Backend computes all mechanics in `logic/mechanics/`.
Mobile receives computed fields (`effective_voltage`, `metrics`, `flow`) and renders them.
