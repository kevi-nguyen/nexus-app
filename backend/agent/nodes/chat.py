"""Pipeline node: respond_chat — generate conversational chat response."""

from typing import Any, Dict

from agent.agent_state import AgentState
from agent.nodes._helpers import trace_event
from llm.chat import chat_llm
from utils.log import Log


async def node_respond_chat(state: AgentState) -> Dict[str, Any]:
    """Generate conversational chat response."""
    user_input = state["input_message"]
    history = state.get("chat_history", [])
    user_preferences = state.get("user_preferences")

    Log.stage("Chat Response")
    response_text = await chat_llm.generate_response(
        user_input, history, preferences=user_preferences
    )
    Log.info("[respond]", reply_len=len(response_text), history_len=len(history))

    return {
        "chat_response": response_text,
        "trace_events": trace_event(state, "respond", reply_len=len(response_text), history_len=len(history)),
    }
