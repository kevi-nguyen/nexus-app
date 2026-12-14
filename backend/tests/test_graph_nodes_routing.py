import unittest
from unittest.mock import AsyncMock, patch

from agent.graph_nodes import node_classify_intent


class TestGraphNodesRouting(unittest.IsolatedAsyncioTestCase):
    async def test_router_fallback_on_exception_uses_regex_fallback(self):
        """When LLM fails and no heuristic matches, classify_intent falls back to regex."""
        # Use input that doesn't match any heuristic pattern but regex detects "delete"
        state = {
            "input_message": "please delete the old task from last week",
            "trace_events": [],
            "request_id": "r1",
            "turn_id": "t1",
            "chat_history": [],
            "grounded_context": None,
            "turn_state": None,
            "is_followup": False,
        }

        with patch("agent.nodes.intent.call_llm", new_callable=AsyncMock) as mock_call_llm:
            mock_call_llm.side_effect = RuntimeError("router offline")
            out = await node_classify_intent(state)

        intent_result = out["intent_result"]
        self.assertEqual(intent_result.intent, "delete")
        self.assertEqual(intent_result.source, "fallback")
        self.assertTrue(out.get("trace_events"))
        self.assertEqual(out["trace_events"][-1]["graph_node"], "classify_intent")

    async def test_heuristic_catches_explicit_delete(self):
        """Explicit 'delete X' is caught by heuristic before LLM."""
        state = {
            "input_message": "delete my old task",
            "trace_events": [],
            "request_id": "r1",
            "turn_id": "t1",
            "chat_history": [],
            "grounded_context": None,
            "turn_state": None,
            "is_followup": False,
        }

        # No need to mock call_llm — heuristic should catch it
        out = await node_classify_intent(state)
        intent_result = out["intent_result"]
        self.assertEqual(intent_result.intent, "delete")
        self.assertEqual(intent_result.source, "heuristic")


if __name__ == "__main__":
    unittest.main()
