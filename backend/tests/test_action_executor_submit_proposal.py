import unittest

from logic.action_executor import ActionExecutor
from models.action_models import ActionType


class TestSubmitProposalIdMapping(unittest.IsolatedAsyncioTestCase):
    async def test_maps_temp_node_ids_to_created_ids_for_edges(self):
        executor = ActionExecutor()
        captured_edge_payload = {}

        async def fake_exec(action_type, payload):
            nonlocal captured_edge_payload
            if action_type == ActionType.CREATE_NODE:
                # Simulate nested handler response shape returned by _exec_action.
                if payload.get("name") == "Main Anchor":
                    return {"success": True, "data": {"success": True, "data": {"id": "db-main"}}}
                if payload.get("name") == "Main Anchor Session":
                    return {"success": True, "data": {"success": True, "data": {"id": "db-engine"}}}
                return {"success": True, "data": {"success": True, "data": {"id": "db-other"}}}

            if action_type == ActionType.CREATE_EDGE:
                captured_edge_payload = payload
                return {"success": True, "data": {"ok": True}}

            return {"success": True, "data": {"ok": True}}

        executor._exec_action = fake_exec  # type: ignore[assignment]

        proposal = {
            "new_nodes": [
                {"id": "tmp-main", "name": "Main Anchor", "label": "Anchor", "description": "", "metadata": {}},
                {"id": "tmp-engine", "name": "Main Anchor Session", "label": "Engine", "description": "", "metadata": {}},
            ],
            "new_edges": [
                {"id": "tmp-edge", "source": "tmp-engine", "target": "tmp-main", "type": "FUELS", "metadata": {}}
            ],
            "updates": [],
            "deletions": [],
            "progress": [],
        }

        out = await executor.submit_proposal(proposal)
        self.assertTrue(out.get("success"))
        self.assertEqual(captured_edge_payload.get("source"), "db-engine")
        self.assertEqual(captured_edge_payload.get("target"), "db-main")


if __name__ == "__main__":
    unittest.main()
