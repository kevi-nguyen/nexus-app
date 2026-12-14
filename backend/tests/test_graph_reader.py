"""Tests for services.graph_reader — response shape consistency."""
import unittest
from unittest.mock import AsyncMock, patch

from services.graph_reader import GraphReader


class TestGraphReaderErrorResponses(unittest.IsolatedAsyncioTestCase):
    """Verify that error responses use consistent field names."""

    @patch("services.graph_reader.db_client")
    async def test_get_full_graph_error_returns_links_not_edges(self, mock_db):
        """On failure, get_full_graph should return 'links' (not 'edges') for consistency."""
        mock_db.execute_query = AsyncMock(side_effect=Exception("Neo4j down"))

        result = await GraphReader.get_full_graph()

        self.assertIn("nodes", result)
        self.assertIn("links", result)
        self.assertNotIn("edges", result)
        self.assertEqual(result["nodes"], [])
        self.assertEqual(result["links"], [])

    @patch("services.graph_reader.db_client")
    async def test_get_node_details_returns_none_when_not_found(self, mock_db):
        """get_node_details returns None for non-existent nodes."""
        mock_db.execute_query = AsyncMock(return_value=[])

        result = await GraphReader.get_node_details("nonexistent-id")
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
