# Nexus Knowledge Orbit

Nexus is a mobile prototype for keeping track of goals, the habits that support them, and the obstacles that get in the way. A conversation can lead to a proposed change in a personal knowledge graph. You can review that change in chat, then explore the saved nodes and their relationships in the Orbit view.

## Inside the app

A goal such as learning guitar is an *Anchor*. A practice routine is an *Engine*. Keeping them as separate, connected nodes lets you record progress on the routine while keeping the longer-term goal in view.

- **Orbit** draws the graph on a Skia canvas using a D3 force simulation. Pan, pinch to zoom, or tap a node to inspect it.
- **Chat** uses the existing graph to interpret a message. When several nodes could match, the app can ask which one you meant. When it has enough information, it can offer a change for you to review.
- **Nodes** gives you a searchable list for finding and editing individual entries. **Today** brings together routines that are due, goals losing stability, active blockers, and recent check-ins.

## From message to graph change

The Expo client sends a message and its conversation history to the FastAPI chat endpoint. A LangGraph workflow retrieves graph context, classifies the request, matches references to existing entities, and extracts attributes. Entity matching uses names and embedding similarity to recognize related wording.

The workflow can return a conversational reply, a clarification, or a structured proposal. The chat response includes the proposal separately from the reply text so the mobile client can render a review card. Accepting a proposal sends a separate request to the backend action executor, which applies the change in Neo4j.

| To explore | Start here |
| --- | --- |
| How messages branch into replies, questions, and proposals | [LangGraph workflow](backend/agent/graph.py) |
| How a phrase is matched to an existing node | [Entity resolver](backend/logic/resolution/entity_resolver.py) |
| How approved changes reach the database | [Action executor](backend/logic/action_executor.py) |
| How the mobile graph is laid out and drawn | [Force simulation](mobile/src/hooks/useGraphSimulation.ts) and [Orbit view](mobile/src/components/KnowledgeOrbit.tsx) |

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
