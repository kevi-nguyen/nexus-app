"""
Nexus Pipeline Graph Nodes — BACKWARD COMPATIBILITY SHIM.

This module re-exports all pipeline nodes from their new modular locations
in agent/nodes/. All new code should import from agent.nodes directly.

This file exists solely for backward compatibility with tests and external
consumers that import from agent.graph_nodes.
"""

# Re-export all public names from the modular package
from agent.nodes import *  # noqa: F401, F403
from agent.nodes._helpers import (  # noqa: F401
    CLARIFICATION_HINTS,
    LLMAttributeResponse,
    LLMClarificationResponse,
    LLMEntityMention,
    LLMLinkResponse,
    RELEVANCE_GREETINGS,
    RELEVANCE_SYSTEM_QUESTIONS,
    extract_attr_from_history,
    fallback_router_intent,
    latest_assistant_message,
    looks_like_followup_answer,
    recover_recent_actionable_subject,
    trace_event,
    wants_archived_view,
)

# Legacy aliases for internal helpers (prefixed with underscore)
_trace_event = trace_event
_wants_archived_view = wants_archived_view
_fallback_router_intent = fallback_router_intent
_extract_attr_from_history = extract_attr_from_history
_recover_recent_actionable_subject = recover_recent_actionable_subject
_latest_assistant_message = latest_assistant_message
_looks_like_followup_answer = looks_like_followup_answer
_RELEVANCE_GREETINGS = RELEVANCE_GREETINGS
_RELEVANCE_SYSTEM_QUESTIONS = RELEVANCE_SYSTEM_QUESTIONS
