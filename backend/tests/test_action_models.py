"""Tests for models.action_models — payload parsing, enums, and model construction."""
import unittest
import uuid

from models.action_models import (
    ActionRequest,
    ActionResponse,
    ActionSource,
    ActionStatus,
    ActionType,
    CreateEdgePayload,
    CreateNodePayload,
    DeleteEdgePayload,
    DeleteNodePayload,
    FireEnginePayload,
    InjectVoltagePayload,
    LogProgressPayload,
    StabilizeDistortionPayload,
    UndoActionPayload,
    UpdateNodePayload,
    UserAction,
)


class TestActionType(unittest.TestCase):
    def test_all_types_exist(self):
        expected = [
            "create_node", "update_node", "delete_node",
            "create_edge", "delete_edge",
            "fire_engine", "inject_voltage", "stabilize_distortion",
            "log_progress", "add_note", "undo_action",
        ]
        for val in expected:
            self.assertIn(val, [t.value for t in ActionType])

    def test_action_source_values(self):
        self.assertEqual(ActionSource.UI.value, "ui")
        self.assertEqual(ActionSource.CHAT.value, "chat")
        self.assertEqual(ActionSource.API.value, "api")

    def test_action_status_values(self):
        self.assertEqual(ActionStatus.PENDING.value, "pending")
        self.assertEqual(ActionStatus.VALIDATED.value, "validated")
        self.assertEqual(ActionStatus.EXECUTED.value, "executed")
        self.assertEqual(ActionStatus.FAILED.value, "failed")
        self.assertEqual(ActionStatus.REVERTED.value, "reverted")


class TestUserAction(unittest.TestCase):
    def test_default_fields(self):
        action = UserAction(type=ActionType.CREATE_NODE, payload={"name": "Test"})
        self.assertEqual(action.type, ActionType.CREATE_NODE)
        self.assertEqual(action.actor, "user")
        self.assertEqual(action.source, ActionSource.UI)
        self.assertEqual(action.status, ActionStatus.PENDING)
        self.assertIsNotNone(action.id)
        self.assertIsNotNone(action.timestamp)

    def test_get_typed_payload_create_node(self):
        action = UserAction(
            type=ActionType.CREATE_NODE,
            payload={"name": "Goal X", "label": "ANCHOR", "description": "My goal"},
        )
        typed = action.get_typed_payload()
        self.assertIsInstance(typed, CreateNodePayload)
        self.assertEqual(typed.name, "Goal X")
        self.assertEqual(typed.label, "ANCHOR")

    def test_get_typed_payload_update_node(self):
        action = UserAction(
            type=ActionType.UPDATE_NODE,
            payload={"node_id": "abc-123", "name": "Updated Name"},
        )
        typed = action.get_typed_payload()
        self.assertIsInstance(typed, UpdateNodePayload)
        self.assertEqual(typed.node_id, "abc-123")

    def test_get_typed_payload_fire_engine(self):
        action = UserAction(
            type=ActionType.FIRE_ENGINE,
            payload={"node_id": "eng-1", "message": "Progress"},
        )
        typed = action.get_typed_payload()
        self.assertIsInstance(typed, FireEnginePayload)


class TestPayloads(unittest.TestCase):
    def test_create_node_defaults(self):
        p = CreateNodePayload(name="Test", label="PULSE")
        self.assertEqual(p.description, "")
        self.assertEqual(p.metadata, {})

    def test_delete_node_defaults(self):
        p = DeleteNodePayload(node_id="x")
        self.assertFalse(p.hard_delete)

    def test_inject_voltage_defaults(self):
        p = InjectVoltagePayload(node_id="x", message="test")
        self.assertEqual(p.voltage_boost, 20)

    def test_create_edge_required_fields(self):
        p = CreateEdgePayload(source="a", target="b", relation_type="BOOSTS")
        self.assertEqual(p.source, "a")
        self.assertEqual(p.relation_type, "BOOSTS")

    def test_log_progress_defaults(self):
        p = LogProgressPayload(node_id="x", message="did stuff")
        self.assertEqual(p.voltage, 10)

    def test_stabilize_distortion(self):
        p = StabilizeDistortionPayload(node_id="d1", solution="Fixed it")
        self.assertEqual(p.solution, "Fixed it")

    def test_undo_action(self):
        target = str(uuid.uuid4())
        p = UndoActionPayload(target_action_id=target)
        self.assertEqual(p.target_action_id, target)


class TestActionRequest(unittest.TestCase):
    def test_minimal_request(self):
        req = ActionRequest(type=ActionType.CREATE_NODE, payload={"name": "X"})
        self.assertEqual(req.source, ActionSource.UI)
        self.assertEqual(req.actor, "user")


class TestActionResponse(unittest.TestCase):
    def test_success_response(self):
        resp = ActionResponse(success=True, action_id="a1", message="Done")
        self.assertTrue(resp.success)
        self.assertIsNone(resp.data)

    def test_failure_response(self):
        resp = ActionResponse(success=False, action_id="a1", message="Oops", data={"detail": "err"})
        self.assertFalse(resp.success)
        self.assertEqual(resp.data["detail"], "err")


if __name__ == "__main__":
    unittest.main()
