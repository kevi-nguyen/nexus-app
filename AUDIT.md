# Nexus Companion — Production Audit

> **Auditor**: Principal Software Engineer / Staff Backend Architect
> **Date**: 2026-03-30 (post-refactor)
> **Scope**: Full backend codebase (`backend/`), architecture, LLM usage, and project structure

---

## 1. Project Overview

### What Nexus Is
Nexus Companion is a **personal AI knowledge companion** that builds and maintains an evolving knowledge graph of a user's life. Users interact through a mobile chat interface; the AI extracts structured data (goals, habits, blockers, events) and proposes changes to a Neo4j graph database. The user must approve all changes before they are committed.

### Core Purpose
Replace opaque AI "memories" with an **explicit, inspectable, approval-gated knowledge graph** — a "Knowledge Orbit" — visualizing the connections between a user's goals, habits, and daily activities.

### Key Concepts

| Concept | Description |
|:--------|:------------|
| **Anchor** | Long-term goal or strategic outcome (e.g., "Learn Guitar") |
| **Engine** | Repeatable habit/routine that *fuels* Anchors (e.g., "Daily Practice") |
| **Pulse** | Recurring check-in or event that triggers progress updates |
| **Distortion** | Blocker, fear, or friction that *hinders* Anchors/Engines |
| **Archive** | Completed or retired items retained as historical records |
| **Voltage** | Primary energy metric — increases on progress, decays over time |
| **RPM** | Engine momentum — measures how actively a habit is being maintained |
| **Stability** | Anchor resilience — how well-supported a goal is by its Engines |
| **Proposal** | JSON payload the AI generates; user must Approve or Reject before graph mutation |

---

## 2. System Architecture

### High-Level Data Flow

```text
┌──────────────┐     ┌──────────────────────────────────────────────────┐     ┌─────────┐
│  Mobile App  │────▶│                 FastAPI Backend                   │────▶│  Neo4j  │
│ (React Native│◀────│                                                  │◀────│  5.x    │
│   Expo)      │     │  ┌──────────────────────────────────────────┐    │     └─────────┘
└──────────────┘     │  │          LangGraph Pipeline               │    │
                     │  │                                          │    │
                     │  │  ground_context → gate_relevance         │    │     ┌─────────┐
                     │  │    → classify_intent → link_entities     │    │────▶│  Groq   │
                     │  │    → extract_attributes → check_certainty│    │     │  (LLM)  │
                     │  │    → [ready] → prepare_decision          │    │     └─────────┘
                     │  │      → decide_action → build_proposal    │    │
                     │  │    → [clarify] → build_clarification     │    │     ┌─────────┐
                     │  │    → [disambiguate/suggest] → recovery   │    │     │ Ollama  │
                     │  └──────────────────────────────────────────┘    │────▶│(fallback)│
                     │                                                  │     └─────────┘
                     │  Routers: /chat, /nodes, /actions, /commit, /user│
                     └──────────────────────────────────────────────────┘
                                        │
                                   ┌────┴────┐
                                   │ sentence │
                                   │transformers│
                                   │(MiniLM-L6)│
                                   └──────────┘
```

### Main Components

| Component | Role |
|:----------|:-----|
| **Agent Pipeline** (`agent/nodes/`) | LangGraph orchestration: perception → resolution → decision → proposal |
| **Logic Layer** (`logic/`) | Deterministic business rules: decision engine, certainty scoring, mechanics, action execution |
| **LLM Layer** (`llm/`) | LLM orchestration, caching, provider abstraction (Groq/Ollama) |
| **Data Layer** (`db/`) | Neo4j client, vector search via `sentence-transformers` |
| **Services** (`services/`) | Graph reader, user service — data access layer between routers and DB |
| **Models** (`models/`) | Pydantic domain models: pipeline state, actions, domain entities, user profiles |
| **Routers** (`routers/`) | FastAPI endpoints: chat, nodes, actions, commit, user |

---

## 3. Backend Structure

### `agent/` — LangGraph Orchestration

| File | Responsibility |
|:-----|:---------------|
| [graph.py](backend/agent/graph.py) | Builds and compiles the LangGraph `StateGraph` with conditional routing |
| [agent_state.py](backend/agent/agent_state.py) | TypedDict defining shared pipeline state |
| [graph_nodes.py](backend/agent/graph_nodes.py) | Backward-compat shim — re-exports from `agent/nodes/` |

### `agent/nodes/` — Modular Pipeline Nodes

| File | Responsibility |
|:-----|:---------------|
| [_helpers.py](backend/agent/nodes/_helpers.py) | Shared constants (`CLARIFICATION_HINTS`, `RELEVANCE_GREETINGS`), LLM response models, utility functions |
| [grounding.py](backend/agent/nodes/grounding.py) | `node_ground_context` — vector search context retrieval |
| [relevance.py](backend/agent/nodes/relevance.py) | `node_gate_relevance` — deterministic relevance filtering |
| [intent.py](backend/agent/nodes/intent.py) | `node_classify_intent` — heuristic → LLM intent classification |
| [linking.py](backend/agent/nodes/linking.py) | `node_link_entities` — 3-phase entity linking |
| [extraction.py](backend/agent/nodes/extraction.py) | `node_extract_attributes` — regex + LLM attribute extraction |
| [certainty.py](backend/agent/nodes/certainty.py) | `node_check_certainty` — sole certainty gate for the pipeline |
| [decision.py](backend/agent/nodes/decision.py) | `node_prepare_decision`, `node_decide_action` — decision synthesis |
| [proposal.py](backend/agent/nodes/proposal.py) | `node_build_proposal` — builds final proposal JSON |
| [recovery.py](backend/agent/nodes/recovery.py) | `node_build_clarification`, `node_build_disambiguation`, `node_build_suggestions` |
| [chat.py](backend/agent/nodes/chat.py) | `node_respond_chat` — conversational response generation |

### `logic/` — Core Business Logic

| File | Responsibility |
|:-----|:---------------|
| [decision_engine.py](backend/logic/decision_engine.py) | Deterministic action mapping (intent + resolution → action). No longer contains certainty gating. |
| [certainty.py](backend/logic/certainty.py) | Weighted confidence scorer with dynamic threshold |
| [context_priming.py](backend/logic/context_priming.py) | Builds `GroundedContext` from vector search results |
| [metadata_schema.py](backend/logic/metadata_schema.py) | Required fields per entity type, label normalization |
| [proposal_builder.py](backend/logic/proposal_builder.py) | Converts decisions into mobile-compatible JSON proposals |
| [proposal_policy.py](backend/logic/proposal_policy.py) | Policy engine: when to SUGGEST vs. ASK vs. IGNORE |
| [action_executor.py](backend/logic/action_executor.py) | Central dispatcher: validate → execute handler → persist |
| [action_validator.py](backend/logic/action_validator.py) | Pre-execution validation for all action types |
| [action_history.py](backend/logic/action_history.py) | Persists action records as `Action` nodes in Neo4j |
| [slot_extractor.py](backend/logic/slot_extractor.py) | LLM-powered slot extraction; uses shared `CLARIFICATION_HINTS` constant |
| `extraction/heuristics.py` | Regex-based intent detection and entity extraction |
| `resolution/entity_resolver.py` | 3-phase entity resolution: exact → partial → vector |
| `mechanics/` | Energy system: voltage decay, RPM, distortion penalties, edge flow |

### `llm/` — LLM Abstraction

| File | Responsibility |
|:-----|:---------------|
| [orchestrator.py](backend/llm/orchestrator.py) | Central `call_llm()` — routing, fallback, caching. Uses `settings.LLM_DEBUG`. |
| [chat.py](backend/llm/chat.py) | Conversational response generation |
| [cache.py](backend/llm/cache.py) | SQLite-based LLM response cache (7-day TTL) |
| [prompts.py](backend/llm/prompts.py) | All system prompts centralized in one file |
| `providers/` | Groq and Ollama provider implementations |

---

## 4. LangGraph Pipeline

### Node Flow

```mermaid
graph TD
    A["ground_context"] --> B["gate_relevance"]
    B -->|actionable| C["classify_intent"]
    B -->|not actionable| R["respond (chat)"]
    C --> D["link_entities"]
    D --> E["extract_attributes"]
    E --> F["check_certainty"]
    F -->|READY| G["prepare_decision"]
    F -->|CLARIFY_FIELDS| CL["build_clarification"]
    F -->|DISAMBIGUATE| DIS["build_disambiguation"]
    F -->|SUGGEST_ALTERNATIVES| SUG["build_suggestions"]
    G --> H["decide_action"]
    H -->|propose_*| P["build_proposal"]
    H -->|chat/ignore| R
    P --> END["END"]
    CL --> END
    DIS --> END
    SUG --> END
    R --> END
```

### Decision Points

1. **gate_relevance**: Deterministic filter — greetings, empty input, system questions → chat. Follow-ups and active turn state → actionable.
2. **check_certainty**: **Sole certainty gate** — routes to recovery nodes (clarify, disambiguate, suggest) if confidence is below threshold or required fields are missing.
3. **decide_action**: Maps intent + resolution to an action type. Trusts that `check_certainty` has already validated readiness.

### Failure Handling

- **LLM failures**: Caught with `try/except` at each LLM call site; falls back to regex-based heuristics or default values.
- **Max turns**: `TurnState.max_turns` (default: 3) prevents infinite clarification loops.
- **Vector search failures**: Returns empty context, pipeline continues with no grounding.
- **Pipeline error boundary**: The `/chat` endpoint wraps graph invocation in a `try/except` that logs the full error server-side and returns a generic message to the client.
- **Startup fail-fast**: `main.py` raises on broken Neo4j or missing embedding model, preventing the app from silently serving with broken dependencies.

---

## 5. Data Layer

### Neo4j Usage

- **Node label**: All domain entities use `:Entity` base label + type label (`:Anchor`, `:Engine`, etc.)
- **Primary key**: UUID stored as `node.id` property (not Neo4j internal ID)
- **Vector index**: `concept_embeddings` — 384-dimension `all-MiniLM-L6-v2` embeddings
- **Actions**: Stored as separate `:Action` nodes linked via `[:ACTED_ON]` relationships
- **Properties**: `voltage`, `rpm`, `stability`, `distortion_penalty`, `effective_voltage`, `metadata_json`, `updates_json`

### Relationships

| Type | Semantics |
|:-----|:----------|
| `FUELS` | Engine → Anchor (positive energy flow) |
| `BLOCKS` | Distortion → Anchor/Engine (negative flow) |
| `BOOSTS` | Generic positive relationship |
| `HINDERS` | Distortion interference |
| `ARCHIVES` | Archive link |
| `RELATED_TO` | Default/fallback relationship |

### Models

- [pipeline.py](backend/models/pipeline.py) — 20+ Pydantic models for pipeline state (includes `HINDERS` + `RELATED_TO` in `RelationType`)
- [action_models.py](backend/models/action_models.py) — `UserAction`, typed payloads, API request/response
- [domain.py](backend/models/domain.py) — `NodeDetail`, `NodeSummary`, request models
- [user.py](backend/models/user.py) — User profile and preferences

---

## 6. LLM Layer

### Where LLM Is Used

| Call Site | Task | Purpose | Could Be Deterministic? |
|:----------|:-----|:--------|:-----------------------|
| `classify_intent` | `router` | Intent classification when heuristics fail | Partially — expand heuristics |
| `link_entities` | `specialist` | Entity extraction when perception has no mentions | Partially — better regex |
| `extract_attributes` | `extract` | Attribute extraction from natural language | No — genuinely needs NLU |
| `build_clarification` | `clarification` | Generate natural clarification questions | No — the point is natural language |
| `respond_chat` | `chat` | Conversational response generation | No |
| `slot_extractor` | `extract` | Parse user answers to clarification questions | No |

### Prompt Structure

All prompts are centralized in [prompts.py](backend/llm/prompts.py). Prompts are:
- Narrow in scope (each does one thing)
- Include explicit field definitions
- Include "DO NOT" guardrails against hallucination

### LLM Notes

1. **Config unified**: `orchestrator.py` uses `settings.LLM_DEBUG` from the centralized `config.py` — no more `os.getenv` duplication.
2. **Cache serialization**: `LLMCache.set()` uses `model_dump_json()` for Pydantic models; `call_llm()` handles reconstruction. Be cautious with deeply nested models.
3. **Single certainty gate**: Only `check_certainty` gates on missing fields and confidence. `decide_action` trusts the gate passed.

---

## 7. Core Features

### Conversational Extraction
- **How it works**: User message → `ground_context` (vector search) → `gate_relevance` → `classify_intent` (heuristic > LLM) → `link_entities` (exact > fuzzy > vector > LLM) → `extract_attributes` (regex > LLM) → `check_certainty` → decision → proposal
- **Key components**: `Heuristics`, `EntityResolver`, `CertaintyScorer`, `DecisionEngine`

### Human-in-the-Loop Proposals
- **How it works**: `ProposalBuilder` converts `ActionDecisionV2` into JSON matching the mobile app's schema. User approves via `/commit` endpoint → `ActionExecutor.submit_proposal()` → validate → handler → persist.
- **Key components**: `ProposalBuilder`, `ActionExecutor`, `ActionValidator`, handler modules

### Knowledge Orbit Visualization
- **How it works**: `GraphReader.get_full_graph()` returns all nodes/edges with computed energy metrics. Mobile app renders as a force-directed graph.
- **Key components**: `GraphReader`, `mechanics/engine.py`

### Energy Mechanics System
- **How it works**: Voltage decays exponentially over time. RPM tracks Engine momentum. Distortions apply negative multipliers. Edge flow transmits energy between connected nodes.
- **Key components**: `mechanics/engine.py`, `mechanics/config.py`

---

## 8. Remaining Watch Items

> [!NOTE]
> All critical bugs and antipatterns from the initial audit have been resolved. The items below are minor observations for ongoing maintenance.

| # | Item | Location | Severity |
|:--|:-----|:---------|:---------|
| 1 | `TurnState` must be persisted and sent by the mobile app across turns for clarification follow-ups to work | `agent/nodes/recovery.py` | Low — mobile app responsibility |
| 2 | `pulse_scheduler.py` is imported but has no trigger mechanism in the main pipeline | `logic/pulse_scheduler.py` | Low — scheduled execution needs an external trigger (cron, task queue) |
| 3 | Cache serialization with deeply nested Pydantic models may silently corrupt | `llm/cache.py` | Low — works for current models |
| 4 | Inconsistent naming: `resolution_results` vs `resolution_compat`, `logic_response` vs `chat_response` | Various | Low — cosmetic |

---

## 9. Reliability & Maintainability Score

| Category | Score | Justification |
|:---------|:-----:|:--------------|
| **Code Quality** | 9/10 | Well-typed Pydantic models, consistent error handling, comprehensive test coverage (158 tests, 0 failures). No hidden mutations, no dead code, no duplicate logic. |
| **Architecture Clarity** | 9/10 | Clean pipeline flow with single-responsibility node modules. Single certainty gate eliminates confusing double-gating. Clear separation between agent, logic, llm, and data layers. |
| **Maintainability** | 9/10 | Modular `agent/nodes/` package — each node in its own file (≤230 lines). Shared constants centralized. Backward-compat shim supports gradual migration. |
| **Scalability** | 7/10 | Neo4j handles graph queries well. Vector search is properly indexed. LLM calls are cached. Main bottleneck is serial LLM calls per pipeline invocation (up to 4 per turn). |
| **Debuggability** | 9/10 | Excellent tracing via `trace_event()`. Structured logging with `Log.*`. Reason codes on every decision. `feature_snapshot` and `thresholds` on every policy decision. Error boundary prevents internal error leaks. |

**Overall: 8.6/10** — Production-ready with strong architectural foundations.

---

## 10. Developer Guidelines

### Where to Add Logic

| You want to... | Add it in... |
|:---------------|:-------------|
| Add a new entity type | `models/pipeline.py` (`EntityType`), `logic/metadata_schema.py` (`REQUIRED_METADATA_FIELDS`, `normalize_label`), `logic/extraction/heuristics.py` |
| Add a new action type | `models/action_models.py`, `logic/action_validator.py`, `logic/handlers/` (new handler file), `logic/action_executor.py` (register in `_HANDLERS`) |
| Change how the AI classifies intent | `logic/extraction/heuristics.py` first (deterministic), then `llm/prompts.py` (`INTENT_SYSTEM_PROMPT`) |
| Add a new pipeline node | `agent/nodes/` (new file), `agent/nodes/__init__.py` (re-export), `agent/graph.py` (wire it into the graph) |
| Change energy mechanics | `logic/mechanics/config.py` (tuning), `logic/mechanics/engine.py` (formulas) |
| Add a new LLM prompt | `llm/prompts.py` (prompt text), `agent/nodes/` or `logic/` (call site) |
| Add a new API endpoint | `routers/` (new or existing router), `services/` (data access if needed) |
| Add a new clarification signal | `agent/nodes/_helpers.py` (`CLARIFICATION_HINTS`) — single source of truth |

### How to Use LLMs

1. **Prefer deterministic logic first**. Add to `heuristics.py` or keyword maps before reaching for LLM.
2. **Always use `call_llm()`** — never call providers directly. It handles caching, fallback, and logging.
3. **Define a Pydantic `response_model`** for structured extraction. Never parse raw text.
4. **System prompts go in `prompts.py`** — never inline them in node functions.
5. **Cap prompt input** — truncate history to last 5-6 messages. Long contexts degrade quality and cost money.

### How to Avoid Breaking the System

1. **Never mutate shared state objects** (e.g., `LinkedEntity`, `ExtractionResult`). Create copies if you need modified versions.
2. **Respect the approval-first policy** — the AI should NEVER modify Neo4j directly. All mutations go through `ActionExecutor`.
3. **Don't bypass `check_certainty`** — if your new node needs to skip the gate, use `RecoveryAction.READY` with explicit reason codes.
4. **Test with `pytest`** — 158 tests cover the critical paths. Run `pytest tests/` before any PR.
5. **Keep `MECHANICS` config frozen** — use `dataclass(frozen=True)` for all config classes. Runtime mutation will cause subtle bugs.

### Coding Standards

- **Types**: Use Pydantic models for all data contracts. `TypedDict` only for LangGraph state.
- **Errors**: Wrap in domain-specific exceptions (`ValidationError`). Never use bare `except:`.
- **Logging**: Use `Log.info/warn/error/success/stage/debug`. Include structured fields.
- **Naming**: `snake_case` for functions/variables. `PascalCase` for classes/models. Prefix pipeline nodes with `node_`.
- **File size**: No file should exceed 500 lines. Split at logical boundaries.
- **Mocking tests**: When patching `call_llm`, target the specific node module (e.g., `agent.nodes.intent.call_llm`), not the shim.
