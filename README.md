# Nexus: Personal AI Knowledge Companion

Nexus is a high-fidelity conversational agent that explicitly builds and maintains a personal, evolving knowledge graph of your life. Unlike opaque AI "memories," Nexus allows you to see, approve, and explore the connections the AI makes about your goals, habits, and interests.

## Project status

Nexus is an undeployed prototype published for reference. The API accepts unauthenticated graph reads and writes, and profile routes trust a caller-supplied user ID. The mobile and backend dependencies have known security advisories. Keep any local instance on a trusted network. Before exposing the service, add authentication and per-user authorization and update the affected dependencies.

## 🚀 Key Features

- **Conversational Extraction**: Natural chat interface that extracts structured data (Goals, Habits, Tasks, Interests) using cloud or local LLMs.
- **Explicit Memory**: A visual, interactive Knowledge Orbit (Force-Directed Graph) built on Neo4j.
- **Human-in-the-Loop**: The AI always proposes memory updates for your approval before saving them to the database.
- **🛡️ Vector-Based Deduplication**: Automatically detects if a new node (e.g., "Gym") is semantically identical to an existing one (e.g., "The Gym") and merges them.
- **🧠 Semantic GraphRAG**: Uses vector similarity (384-dimension `all-MiniLM-L6-v2`) to retrieve relevant context even without exact keyword matches.
- **Schema Enforcement**: Strictly enforces node types (Goal, Habit, Task, Interest, Person, Topic) to keep your graph clean.
- **Privacy-First**: Runs locally using Docker, Ollama (optional), and Neo4j.

## 🛠 Tech Stack

- **Frontend**: React Native (Expo) - Mobile First
- **Backend**: FastAPI + LangGraph (Python 3.12)
- **AI Engine**: Groq (Llama 3.3-70b) with Ollama fallback
- **Vector Engine**: `sentence-transformers` + Neo4j Vector Index
- **Database**: Neo4j 5.x with APOC Plugin
- **Containerization**: Docker Compose

## 🏃 Getting Started

### Prerequisites
- Docker & Docker Compose installed
- [Ollama](https://ollama.com/) (optional, for local fallback)

### Setup & Run
1. **Launch the Stack** (Rebuild is required for ML dependencies):
   ```bash
   docker-compose down && docker-compose up --build
   ```

2. **Access the App**:
   - Backend API: [http://localhost:8000/docs](http://localhost:8000/docs)
   - Neo4j Browser: [http://localhost:7474](http://localhost:7474) (Username: `neo4j`; use the password configured in your local environment)
   - Mobile App: Run via Expo (`npx expo run:ios`)

## 🧠 How It Works (The Core Logic)

1. **Step 1: Classify & Retrieve**: The agent first classifies intent. If "Actionable," it runs **GraphRAG** (Semantic Search) to find relevant existing nodes.
2. **Step 2: Extract**: The `extract_nodes` step uses the retrieved context + user prompt to propose new nodes or updates. It follows an **UPDATE-FIRST** policy.
3. **Step 3: Resolve**: Before saving, the **Resolver Engine** checks for duplicates using high-threshold vector similarity (0.85+).
4. **Step 4: Commit**: Once approved by you, the backend executes `MERGE` queries to update the graph.

## 🧹 Maintenance & Utilities

Nexus includes a CLI tool for graph hygiene.

**1. Merge Duplicates (APOC)**
If you spot two nodes that should be one (e.g., "Run" and "Running"), use the maintenance script inside the container:
```bash
docker-compose exec backend python maintenance.py merge <keep_id> <merge_id>
```

**2. List Nodes**
See all nodes and their embedding status:
```bash
docker-compose exec backend python maintenance.py list
```

## 📁 Project Structure

```text
nexus-companion/
├── backend/
│   ├── main.py              # FastAPI entry point & lifespan
│   ├── config.py            # Pydantic settings (env variables)
│   ├── agent/               # LangGraph pipeline orchestration
│   │   ├── graph.py         # Graph wiring & conditional routing
│   │   ├── agent_state.py   # Pipeline state (TypedDict)
│   │   └── nodes/           # Per-concern pipeline node modules
│   ├── logic/               # Deterministic business rules
│   │   ├── decision_engine.py
│   │   ├── certainty.py
│   │   ├── extraction/      # Heuristic intent detection
│   │   ├── resolution/      # Entity resolution (exact/fuzzy/vector)
│   │   ├── handlers/        # Action handlers (create, update, delete)
│   │   └── mechanics/       # Energy system (voltage, RPM, flow)
│   ├── llm/                 # LLM orchestration & caching
│   ├── db/                  # Neo4j client & vector index
│   ├── models/              # Pydantic domain models
│   ├── routers/             # FastAPI endpoints
│   ├── services/            # Graph reader, user service
│   └── tests/               # Unit & integration tests
├── mobile/                  # React Native App (Expo)
├── docker-compose.yml       # System orchestration
└── README.md                # This file
```

## 🛡 License
MIT
