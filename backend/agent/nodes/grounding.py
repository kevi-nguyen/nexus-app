"""Pipeline node: ground_context — structured context grounding via vector search."""

import time
from typing import Any, Dict

from agent.agent_state import AgentState
from agent.nodes._helpers import trace_event, wants_archived_view
from config import settings
from logic.context_priming import grounded_context_builder
from utils.log import Log


async def node_ground_context(state: AgentState) -> Dict[str, Any]:
    """Structured context grounding via vector search."""
    Log.stage("1. Ground Context")
    start = time.monotonic()
    user_input = state["input_message"]
    include_archived = wants_archived_view(user_input, state.get("chat_history") or [])
    top_k = getattr(settings, "CONTEXT_PRIMING_TOPK", 5)

    grounded = await grounded_context_builder.build(
        user_input, top_k, include_archived=include_archived
    )

    latency = int((time.monotonic() - start) * 1000)
    Log.info(
        "[ground_context]",
        latency_ms=latency,
        top_k=top_k,
        include_archived=include_archived,
        retrieved=len(grounded.items),
        existing_names=len(grounded.existing_names),
        context_confidence=round(grounded.context_confidence, 3),
    )

    return {
        "grounded_context": grounded,
        "include_archived": include_archived,
        "trace_events": trace_event(
            state,
            "ground_context",
            include_archived=include_archived,
            retrieved=len(grounded.items),
            latency_ms=latency,
        ),
    }
