import unittest
from unittest.mock import AsyncMock, patch

from logic.slot_extractor import SlotExtractor, SlotExtractorResponse


class TestSlotExtractor(unittest.IsolatedAsyncioTestCase):
    async def test_extract_slots_from_natural_language(self):
        mock_call_llm = AsyncMock(
            return_value=SlotExtractorResponse(
                slots={
                    "outcome": "be more knowledgeable",
                    "horizon": "30 days",
                    "success_metric": "books read per week",
                },
                confidence=0.92,
                reasoning="extracted from user message",
            )
        )
        with patch("logic.slot_extractor.call_llm", mock_call_llm):
            extractor = SlotExtractor()
            result = await extractor.extract_slots(
                user_message="I want to read more, aim for 30 days, measure by books read per week",
                missing_fields=["outcome", "horizon", "success_metric"],
                entity_name="Reading Goal",
                entity_label="Anchor",
                history=[
                    {"role": "user", "content": "I want to start reading books regularly"},
                    {"role": "assistant", "content": "What outcome do you want? What's the target horizon?"},
                ],
            )
            self.assertEqual(len(result.slots), 3)
            self.assertIn("outcome", result.slots)
            self.assertIn("horizon", result.slots)
            self.assertIn("success_metric", result.slots)
            self.assertGreater(result.confidence, 0.5)

    async def test_extract_slots_llm_failure_returns_empty(self):
        mock_call_llm = AsyncMock(side_effect=Exception("LLM down"))
        with patch("logic.slot_extractor.call_llm", mock_call_llm):
            extractor = SlotExtractor()
            result = await extractor.extract_slots(
                user_message="30 days, more knowledge",
                missing_fields=["outcome", "horizon"],
                entity_name="Reading",
                entity_label="Anchor",
            )
            self.assertEqual(len(result.slots), 0)
            self.assertEqual(result.confidence, 0.0)

    def test_is_clarification_followup_detects_clarification(self):
        history = [
            {"role": "user", "content": "I want to learn guitar"},
            {"role": "assistant", "content": "I want to get this right. What outcome do you want for 'Learn Guitar'?"},
        ]
        self.assertTrue(SlotExtractor.is_clarification_followup(history))

    def test_is_clarification_followup_rejects_normal_chat(self):
        history = [
            {"role": "user", "content": "I want to learn guitar"},
            {"role": "assistant", "content": "That sounds great! I can help you set that up."},
        ]
        self.assertFalse(SlotExtractor.is_clarification_followup(history))

    def test_is_clarification_followup_empty_history(self):
        self.assertFalse(SlotExtractor.is_clarification_followup([]))
        self.assertFalse(SlotExtractor.is_clarification_followup(None))


if __name__ == "__main__":
    unittest.main()
