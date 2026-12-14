import unittest
from unittest.mock import AsyncMock, patch

from routers.chat import chat_endpoint
from models.domain import ChatRequest
from models.pipeline import Mention, PerceptionResult


# Mock patches must target the modules where the names are looked up.
# After the graph_nodes split, call_llm is imported within individual
# node modules (e.g., agent.nodes.intent, agent.nodes.linking, etc.)
# and entity_resolver in agent.nodes.linking.


class TestChatPipeline(unittest.IsolatedAsyncioTestCase):
    async def test_chat_pipeline_create_flow(self):
        """Full create flow: intent → link → extract → decide → propose."""
        mock_call_llm = AsyncMock()
        from logic.extraction.router import IntentClassification
        from agent.nodes._helpers import LLMLinkResponse, LLMEntityMention, LLMAttributeResponse

        # 1. Intent classification
        mock_intent = IntentClassification(intent="create", confidence=0.9, reasoning="test")
        # 2. Entity linking
        mock_link = LLMLinkResponse(
            mentions=[
                LLMEntityMention(
                    text="Project Beta",
                    normalized="Project Beta",
                    label="Anchor",
                    is_new=True,
                )
            ],
            confidence=0.9,
            reasoning="test",
        )
        # 3. Attribute extraction
        mock_attrs = LLMAttributeResponse(
            attributes={
                "outcome": "Launch beta",
                "horizon": "Q3",
                "success_metric": "100 active users",
            },
            description="Launch the beta version",
            confidence=0.9,
            reasoning="test",
        )
        mock_call_llm.side_effect = [mock_intent, mock_link, mock_attrs]

        mock_resolver = AsyncMock()
        mock_resolver.resolve_entities.return_value = {
            "Project Beta": {"status": "not_found", "node": None}
        }

        with patch("agent.nodes.intent.call_llm", mock_call_llm), \
             patch("agent.nodes.linking.call_llm", mock_call_llm), \
             patch("agent.nodes.extraction.call_llm", mock_call_llm), \
             patch("agent.nodes.linking.entity_resolver", mock_resolver):

             req = ChatRequest(message="Could you help me set up Project Beta as a new initiative?")
             res = await chat_endpoint(req)

             self.assertEqual(res["intent"], "create")
             self.assertEqual(res["proposal"]["type"], "create_node")
             self.assertEqual(res["proposal"]["new_nodes"][0]["name"], "Project Beta")
             self.assertEqual(res["proposal"]["new_nodes"][0]["label"], "Anchor")
             self.assertIn("next_suggestions", res["proposal"])

    async def test_chat_pipeline_ambiguous_flow(self):
        """Update flow with ambiguous entity resolution → disambiguation."""
        mock_call_llm = AsyncMock()
        from logic.extraction.router import IntentClassification
        from agent.nodes._helpers import LLMLinkResponse, LLMEntityMention, LLMAttributeResponse

        mock_intent = IntentClassification(intent="update", confidence=0.9, reasoning="testing")
        mock_link = LLMLinkResponse(
            mentions=[
                LLMEntityMention(text="Project Beta", normalized="Project Beta", label="Anchor", is_new=False)
            ],
            confidence=0.9,
            reasoning="testing",
        )
        # Attribute extraction (may or may not be called depending on flow)
        mock_attrs = LLMAttributeResponse(attributes={}, confidence=0.5, reasoning="testing")
        mock_call_llm.side_effect = [mock_intent, mock_link, mock_attrs]

        mock_resolver = AsyncMock()
        mock_resolver.resolve_entities.return_value = {
            "Project Beta": {
                "status": "ambiguous",
                "candidates": [{"id": "1", "name": "A"}, {"id": "2", "name": "B"}]
            }
        }

        with patch("agent.nodes.intent.call_llm", mock_call_llm), \
             patch("agent.nodes.linking.call_llm", mock_call_llm), \
             patch("agent.nodes.extraction.call_llm", mock_call_llm), \
             patch("agent.nodes.linking.entity_resolver", mock_resolver):

             req = ChatRequest(message="Update Project Beta")
             res = await chat_endpoint(req)

             # Ambiguous resolution should trigger disambiguation
             self.assertIn("proposal", res)
             self.assertEqual(res["proposal"]["type"], "disambiguation")
             self.assertIn("candidates", res["proposal"]["params"])

    async def test_chat_pipeline_create_with_missing_metadata_returns_blocking_clarification(self):
        """Create with implicit goal → missing fields → clarification."""
        # This test uses the heuristic path: "I want to sleep earlier" matches implicit goal regex
        # Heuristic sets intent=create, label=Anchor with no metadata
        # extract_attributes finds missing fields → check_certainty → build_clarification

        mock_call_llm = AsyncMock()
        from agent.nodes._helpers import LLMAttributeResponse, LLMClarificationResponse

        # Only attribute extraction LLM call expected (heuristic handles intent + linking)
        mock_attrs = LLMAttributeResponse(attributes={}, confidence=0.5, reasoning="no values found")
        mock_clarification = LLMClarificationResponse(
            question="That sounds like a great goal! What would better sleep look like for you — and is there a timeframe you're aiming for?",
            fields_addressed=["outcome", "horizon"],
        )
        mock_call_llm.side_effect = [mock_attrs, mock_clarification]

        mock_resolver = AsyncMock()
        mock_resolver.resolve_entities.return_value = {
            "Sleep Earlier": {"status": "not_found", "node": None}
        }

        with patch("agent.nodes.intent.call_llm", mock_call_llm), \
             patch("agent.nodes.linking.call_llm", mock_call_llm), \
             patch("agent.nodes.extraction.call_llm", mock_call_llm), \
             patch("agent.nodes.recovery.call_llm", mock_call_llm), \
             patch("agent.nodes.linking.entity_resolver", mock_resolver):
            req = ChatRequest(message="I want to sleep earlier")
            res = await chat_endpoint(req)

            self.assertIn("clarification", res)
            self.assertEqual(res["clarification"]["mode"], "blocking")
            self.assertGreater(len(res["clarification"]["questions"]), 0)

    async def test_create_followup_slots_reuse_original_subject(self):
        """Follow-up after clarification should reuse original subject name."""
        from logic.extraction.router import IntentClassification
        from agent.nodes._helpers import LLMLinkResponse, LLMEntityMention, LLMAttributeResponse

        # Intent mock (may not be called if heuristic catches follow-up)
        mock_intent_llm = AsyncMock(return_value=IntentClassification(
            intent="create", confidence=0.8, reasoning="testing"
        ))
        # Link LLM mock
        mock_link_llm = AsyncMock(return_value=LLMLinkResponse(
            mentions=[
                LLMEntityMention(text="Reading Books", normalized="Start Reading Books Regularly", label="Anchor", is_new=True),
            ],
            confidence=0.9,
            reasoning="testing",
        ))
        # Attribute extraction mock
        mock_extract_llm = AsyncMock(return_value=LLMAttributeResponse(
            attributes={
                "horizon": "30 days",
                "outcome": "being more knowledgeable",
                "success_metric": "Books read per week",
            },
            confidence=0.92,
            reasoning="extracted from user message",
        ))

        mock_resolver = AsyncMock()
        mock_resolver.resolve_entities.return_value = {
            "Start Reading Books Regularly": {"status": "not_found", "node": None}
        }

        history = [
            {"role": "user", "content": "I want to start Reading Books regularly"},
            {"role": "assistant", "content": "What outcome, horizon, and success metric should we use?"},
        ]

        with patch("agent.nodes.intent.call_llm", mock_intent_llm), \
             patch("agent.nodes.linking.call_llm", mock_link_llm), \
             patch("agent.nodes.extraction.call_llm", mock_extract_llm), \
             patch("agent.nodes.linking.entity_resolver", mock_resolver):
            req = ChatRequest(
                message="30 days, being more knowledgeable, measure in Books read per week",
                history=history,
            )
            res = await chat_endpoint(req)

            self.assertIn("proposal", res)
            self.assertEqual(res["proposal"]["type"], "create_node")
            self.assertEqual(res["proposal"]["new_nodes"][0]["name"], "Start Reading Books Regularly")
            self.assertEqual(res["proposal"]["new_nodes"][0]["label"], "Anchor")
            metadata = res["proposal"]["new_nodes"][0]["metadata"]
            self.assertEqual(metadata.get("horizon"), "30 days")
            self.assertEqual(metadata.get("outcome"), "being more knowledgeable")
            self.assertEqual(metadata.get("success_metric"), "Books read per week")
            self.assertIn("engines", res["proposal"].get("next_suggestions", {}))

if __name__ == '__main__':
    unittest.main()
