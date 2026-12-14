import time
import unittest
from unittest.mock import AsyncMock, patch

from services.graph_reader import GraphReader


class _FakeRel:
    def __init__(self, rel_id: int, rel_type: str = "FUELS", weight: float = 1.0):
        self.id = rel_id
        self.type = rel_type
        self._weight = weight

    def get(self, key, default=None):
        if key == "weight":
            return self._weight
        return default


class TestGraphReaderLoad(unittest.IsolatedAsyncioTestCase):
    @patch("services.graph_reader.db_client")
    async def test_full_graph_large_response_shape_and_latency(self, mock_db):
        rows = []
        node_count = 300
        for i in range(node_count):
            props = {
                "id": f"n{i}",
                "name": f"Node {i}",
                "voltage": 40 + (i % 20),
                "rpm": 20 + (i % 10),
                "distortion_penalty": 0.1,
                "archived": False,
            }
            rel = _FakeRel(i, "FUELS", 0.9)
            rows.append(
                {
                    "props": props,
                    "labels": ["Entity", "ANCHOR"],
                    "r": rel,
                    "target_id": f"n{(i + 1) % node_count}",
                }
            )

        mock_db.execute_query = AsyncMock(return_value=rows)

        start = time.perf_counter()
        result = await GraphReader.get_full_graph()
        elapsed = time.perf_counter() - start

        self.assertIn("nodes", result)
        self.assertIn("links", result)
        self.assertEqual(len(result["nodes"]), node_count)
        self.assertEqual(len(result["links"]), node_count)
        self.assertLess(elapsed, 1.5)


if __name__ == "__main__":
    unittest.main()
