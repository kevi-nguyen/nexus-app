import unittest
from unittest.mock import AsyncMock, patch

from logic.context_priming import GroundedContextBuilder


class TestContextPriming(unittest.IsolatedAsyncioTestCase):
    async def test_build_returns_structured_context(self):
        mock_results = [
            {"id": "1", "name": "Project A", "label": "Anchor", "description": "Primary project", "score": 0.99},
            {"id": "2", "name": "Workout", "label": "Engine", "description": "", "score": 0.92},
            {"id": "3", "name": "Weekly Sync", "label": "Pulse", "description": "Team sync", "score": 0.88},
        ]
        builder = GroundedContextBuilder()
        with patch("logic.context_priming.VectorIndex.search_similar_nodes", AsyncMock(return_value=mock_results)):
            result = await builder.build("working on project", k=2)

        self.assertEqual(len(result.items), 2)
        self.assertEqual(result.items[0].node_id, "1")
        self.assertIn("Project A", result.items[0].summary)
        self.assertIn("Project A", result.existing_names)

    async def test_build_handles_failures(self):
        builder = GroundedContextBuilder()
        with patch("logic.context_priming.VectorIndex.search_similar_nodes", AsyncMock(side_effect=RuntimeError("boom"))):
            result = await builder.build("x", k=3)
        self.assertEqual(result.items, [])
        self.assertEqual(result.existing_names, set())


if __name__ == "__main__":
    unittest.main()
