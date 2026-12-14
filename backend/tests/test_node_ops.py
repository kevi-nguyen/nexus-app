import unittest
from unittest.mock import AsyncMock, patch

from logic.handlers.node_ops import handle_update_node
from models.action_models import ActionType, UserAction


class TestNodeOpsUpdateCompatibility(unittest.IsolatedAsyncioTestCase):
    @patch("logic.handlers.node_ops._capture_node_state", new_callable=AsyncMock)
    @patch("logic.handlers.node_ops.db_client")
    async def test_top_level_update_fields_are_applied(self, mock_db, mock_capture):
        mock_capture.return_value = {"node_id": "n1"}
        fetch_row = {
            "props": {
                "id": "n1",
                "name": "Old",
                "description": "Old desc",
                "metadata_json": "{}",
            },
            "labels": ["Entity", "ANCHOR"],
        }
        updated_row = {
            "props": {
                "id": "n1",
                "name": "New",
                "description": "New desc",
            },
            "labels": ["Entity", "ENGINE"],
        }

        mock_db.execute_query = AsyncMock(side_effect=[[fetch_row], [updated_row]])

        action = UserAction(
            type=ActionType.UPDATE_NODE,
            payload={
                "node_id": "n1",
                "name": "New",
                "description": "New desc",
                "label": "Engine",
                "metadata": {"cadence": "daily"},
            },
        )

        result = await handle_update_node(action)
        self.assertTrue(result["success"])
        self.assertEqual(result["data"]["props"]["name"], "New")


if __name__ == "__main__":
    unittest.main()
