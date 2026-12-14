"""Nexus Companion API — FastAPI entry point.

All route logic is in routers/ modules. This file only handles
app creation, middleware, lifespan, and router registration.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from db.neo4j_client import db_client
from db.vector_index import get_embedding_model
from utils.log import Log


# ─── Lifespan ────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    try:
        Log.configure()
        if await db_client.check_connectivity():
            Log.success("Neo4j Connected")
        else:
            raise RuntimeError("Neo4j connection failed — aborting startup")
        get_embedding_model()
    except Exception as e:
        Log.error(f"Startup error: {e}")
        raise  # Fail fast — don't serve requests with broken dependencies
    yield
    # Shutdown
    await db_client.close()


# ─── App ─────────────────────────────────────────────────────────────────

app = FastAPI(title="Nexus Companion API (LangGraph)", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Routers ─────────────────────────────────────────────────────────────

from routers.actions import router as actions_router
from routers.chat import router as chat_router
from routers.nodes import router as nodes_router
from routers.commit import router as commit_router
from routers.user import router as user_router

app.include_router(actions_router)
app.include_router(chat_router)
app.include_router(nodes_router)
app.include_router(commit_router)
app.include_router(user_router)

