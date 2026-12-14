# Nexus Knowledge Orbit

Nexus is a mobile prototype for keeping track of goals, the habits that support them, and the obstacles that get in the way. A conversation can lead to a proposed change in a personal knowledge graph. You can review that change in chat, then explore the saved nodes and their relationships in the Orbit view.

## Inside the app

A goal such as learning guitar is an *Anchor*. A practice routine is an *Engine*. Keeping them as separate, connected nodes lets you record progress on the routine while keeping the longer-term goal in view.

- **Orbit** draws the graph on a Skia canvas using a D3 force simulation. Pan, pinch to zoom, or tap a node to inspect it.
- **Chat** uses the existing graph to interpret a message. When several nodes could match, the app can ask which one you meant. When it has enough information, it can offer a change for you to review.
- **Nodes** gives you a searchable list for finding and editing individual entries. **Today** brings together routines that are due, goals losing stability, active blockers, and recent check-ins.

## How Nexus works

### From a chat message to a proposal

The React Native client sends the message and chat history to `POST /chat`. FastAPI starts a LangGraph workflow that retrieves relevant graph context and decides whether the message calls for a graph operation. For an actionable request, the workflow classifies intent, links mentions to nodes, and extracts the fields needed for the proposed change. [Chat endpoint](backend/routers/chat.py) · [Workflow and routing](backend/agent/graph.py)

Consider an update that mentions “guitar.” The entity resolver first looks for an exact name, then runs a case-insensitive substring query. If the graph contains both “Guitar practice” and “Guitar lessons,” that query returns candidates and the workflow can ask the user to choose. If neither name lookup succeeds, the resolver searches a Neo4j cosine index of 384-dimensional embeddings. A single strong semantic match can resolve the reference. Weaker or competing matches remain ambiguous. [Entity resolver](backend/logic/resolution/entity_resolver.py) · [Vector index setup](backend/init_db.py)

Before building a proposal, the workflow checks for missing fields, ambiguous references, and missing targets. For example, an update with an unknown target can return alternatives. The certainty scorer combines intent confidence, match quality, field completeness, and conflicts. The chat endpoint returns proposal data separately from the reply text so the mobile client can render a review card. [Certainty checks](backend/agent/nodes/certainty.py) · [Scoring rules](backend/logic/certainty.py)

### Graph changes and progress tracking

Accepting a proposal triggers a separate API request. The backend translates the proposal into typed actions, validates each action, and dispatches it to a handler. Handlers implement node and edge edits, merges, and progress updates in Neo4j. The executor also records action history. For supported edits, undo uses the saved state to restore previous values or unarchive a deleted node. [Action executor](backend/logic/action_executor.py) · [Undo handler](backend/logic/handlers/undo.py)

Progress has its own rules. Logging activity on an Engine updates its momentum, called *RPM*. The handler accounts for elapsed time and recent activity, so two practice sessions on consecutive days can affect the graph differently from two sessions close together. These calculations are implemented in Python and have dedicated simulation tests. [Progress handlers](backend/logic/handlers/domain_ops.py) · [Mechanics tests](backend/tests/test_mechanics_simulation.py)

### Rendering the Orbit

D3 computes the layout using charge, centering, and link forces. React holds the nodes and links, while each simulation tick writes coordinates into a Reanimated shared value. Skia draws the graph using those coordinates, so moving a node on screen does not require a React state update on every tick. When the graph changes, existing nodes start from their previous positions. [Force simulation](mobile/src/hooks/useGraphSimulation.ts) · [Orbit view](mobile/src/components/KnowledgeOrbit.tsx)

## Run locally

The backend stack uses Docker Compose. From the repository root, copy the example configuration.

```sh
cp .env.example .env
```

Set `NEO4J_PASSWORD` in `.env` and supply a `GROQ_API_KEY` for model-backed chat. The backend sends prompts to Groq by default. Some extraction and classification tasks can fall back to a local Ollama instance.

```sh
docker compose up --build -d
docker compose exec backend python init_db.py
```

The initialization script creates constraints and indexes, including the vector index used for semantic matching. Once the backend is ready, explore the [FastAPI endpoints](http://localhost:8000/docs) or inspect the graph in [Neo4j Browser](http://localhost:7474).

For the mobile client, use a local iOS simulator with Xcode or an Android emulator with the Android SDK. Run these commands from the repository root.

```sh
cd mobile
npm ci
npm run ios
```

For Android, use `npm run android` as the last command.

## Project status

Nexus is an undeployed prototype published for study. Use sample data on a trusted local network. Graph read and write routes lack authentication, profile routes trust a caller-supplied user ID, and the pinned dependencies have known security advisories. A shared deployment would need authentication, per-user access controls, and dependency updates.

## License

MIT
