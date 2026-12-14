"""Tests for logic.action_validator — validation dispatch and error handling."""
import unittest
import asyncio

from models.action_models import ActionType, UserAction
from logic.action_validator import ActionValidator, ValidationError


def _run(coro):
    """Helper to run async test coroutines."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


class TestValidationError(unittest.TestCase):
    def test_error_message(self):
        err = ValidationError("Something went wrong")
        self.assertEqual(err.message, "Something went wrong")
        self.assertEqual(str(err), "Something went wrong")


class TestCreateNodeValidation(unittest.TestCase):
    def test_missing_name_raises(self):
        action = UserAction(
            type=ActionType.CREATE_NODE,
            payload={"label": "ANCHOR"},
        )
        with self.assertRaises((ValidationError, Exception)):
            _run(ActionValidator.validate(action))

    def test_missing_label_raises(self):
        action = UserAction(
            type=ActionType.CREATE_NODE,
            payload={"name": "Test"},
        )
        with self.assertRaises((ValidationError, Exception)):
            _run(ActionValidator.validate(action))

    def test_valid_create_node(self):
        action = UserAction(
            type=ActionType.CREATE_NODE,
            payload={"name": "Test Node", "label": "PULSE"},
        )
        # Should not raise
        _run(ActionValidator.validate(action))

    def test_empty_name_raises(self):
        action = UserAction(
            type=ActionType.CREATE_NODE,
            payload={"name": "   ", "label": "ANCHOR"},
        )
        with self.assertRaises((ValidationError, Exception)):
            _run(ActionValidator.validate(action))


class TestUpdateNodeValidation(unittest.TestCase):
    def test_missing_node_id_raises(self):
        action = UserAction(
            type=ActionType.UPDATE_NODE,
            payload={"name": "New Name"},
        )
        with self.assertRaises((ValidationError, Exception)):
            _run(ActionValidator.validate(action))


class TestDeleteNodeValidation(unittest.TestCase):
    def test_missing_node_id_raises(self):
        action = UserAction(
            type=ActionType.DELETE_NODE,
            payload={},
        )
        with self.assertRaises((ValidationError, Exception)):
            _run(ActionValidator.validate(action))


class TestCreateEdgeValidation(unittest.TestCase):
    def test_missing_source_raises(self):
        action = UserAction(
            type=ActionType.CREATE_EDGE,
            payload={"target": "b", "relation_type": "BOOSTS"},
        )
        with self.assertRaises((ValidationError, Exception)):
            _run(ActionValidator.validate(action))

    def test_missing_target_raises(self):
        action = UserAction(
            type=ActionType.CREATE_EDGE,
            payload={"source": "a", "relation_type": "BOOSTS"},
        )
        with self.assertRaises((ValidationError, Exception)):
            _run(ActionValidator.validate(action))

    def test_self_loop_raises(self):
        action = UserAction(
            type=ActionType.CREATE_EDGE,
            payload={"source": "same_id", "target": "same_id", "relation_type": "BOOSTS"},
        )
        with self.assertRaises((ValidationError, Exception)) as ctx:
            _run(ActionValidator.validate(action))


class TestFireEngineValidation(unittest.TestCase):
    def test_missing_node_id_raises(self):
        action = UserAction(
            type=ActionType.FIRE_ENGINE,
            payload={"message": "go"},
        )
        with self.assertRaises((ValidationError, Exception)):
            _run(ActionValidator.validate(action))


class TestInjectVoltageValidation(unittest.TestCase):
    def test_missing_node_id_raises(self):
        action = UserAction(
            type=ActionType.INJECT_VOLTAGE,
            payload={"message": "boost"},
        )
        with self.assertRaises((ValidationError, Exception)):
            _run(ActionValidator.validate(action))


class TestStabilizeDistortionValidation(unittest.TestCase):
    def test_missing_node_id_raises(self):
        action = UserAction(
            type=ActionType.STABILIZE_DISTORTION,
            payload={"solution": "fix"},
        )
        with self.assertRaises((ValidationError, Exception)):
            _run(ActionValidator.validate(action))

    def test_missing_solution_raises(self):
        action = UserAction(
            type=ActionType.STABILIZE_DISTORTION,
            payload={"node_id": "x"},
        )
        with self.assertRaises((ValidationError, Exception)):
            _run(ActionValidator.validate(action))


class TestLogProgressValidation(unittest.TestCase):
    def test_missing_message_raises(self):
        action = UserAction(
            type=ActionType.LOG_PROGRESS,
            payload={"node_id": "x"},
        )
        with self.assertRaises((ValidationError, Exception)):
            _run(ActionValidator.validate(action))


if __name__ == "__main__":
    unittest.main()
