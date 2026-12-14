"""
ActionValidator — Pre-execution validation for every UserAction.

Validates:
- Schema correctness (required fields, value bounds)
- Node existence (for update/delete/fire/inject targets)
- Archived-node guard
- Edge type constraints
- Energy metric bounds
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Set

from models.action_models import (
    ActionType,
    CreateEdgePayload,
    CreateNodePayload,
    DeleteEdgePayload,
    DeleteNodePayload,
    FireEnginePayload,
    InjectVoltagePayload,
    LogProgressPayload,
    MergeNodesPayload,
    StabilizeDistortionPayload,
    UpdateNodePayload,
    UserAction,
)
from logic.metadata_schema import REQUIRED_METADATA_FIELDS, normalize_label
from db.neo4j_client import db_client
from utils.log import Log


# Allowed relationship types
ALLOWED_REL_TYPES: Set[str] = {"FUELS", "BLOCKS", "BOOSTS", "ARCHIVES"}

# Allowed node labels
ALLOWED_LABELS: Set[str] = {"ANCHOR", "ENGINE", "PULSE", "DISTORTION", "ARCHIVE", "ENTITY", "DEFAULT"}


class ValidationError(Exception):
    """Raised when validation fails."""
    def __init__(self, message: str, field: str | None = None):
        self.message = message
        self.field = field
        super().__init__(message)


class ActionValidator:
    """Pre-execution validation. Raises ValidationError on failure."""

    @staticmethod
    async def validate(action: UserAction) -> None:
        """Dispatch to the appropriate validator based on action type."""
        validators = {
            ActionType.CREATE_NODE: ActionValidator._validate_create_node,
            ActionType.UPDATE_NODE: ActionValidator._validate_update_node,
            ActionType.DELETE_NODE: ActionValidator._validate_delete_node,
            ActionType.CREATE_EDGE: ActionValidator._validate_create_edge,
            ActionType.DELETE_EDGE: ActionValidator._validate_delete_edge,
            ActionType.FIRE_ENGINE: ActionValidator._validate_fire_engine,
            ActionType.INJECT_VOLTAGE: ActionValidator._validate_inject_voltage,
            ActionType.STABILIZE_DISTORTION: ActionValidator._validate_stabilize_distortion,
            ActionType.LOG_PROGRESS: ActionValidator._validate_log_progress,
            ActionType.MERGE_NODES: ActionValidator._validate_merge_nodes,
        }
        validator = validators.get(action.type)
        if validator:
            await validator(action.payload)

    # ── Node Creation ────────────────────────────────────────────────────

    @staticmethod
    async def _validate_create_node(payload: Dict[str, Any]) -> None:
        p = CreateNodePayload(**payload)

        if not p.name or not p.name.strip():
            raise ValidationError("Node name is required.", field="name")

        label = normalize_label(p.label).upper()
        if label not in ALLOWED_LABELS:
            raise ValidationError(f"Invalid label: {p.label}", field="label")

        # Check for required metadata per type
        canonical = normalize_label(p.label)
        required = REQUIRED_METADATA_FIELDS.get(canonical, ())
        metadata = p.metadata or {}
        missing = [f for f in required if not metadata.get(f)]
        if missing:
            Log.warn(f"Create node '{p.name}': missing optional metadata {missing}")
            # Note: we warn but don't block — metadata can be added later

    # ── Node Update ──────────────────────────────────────────────────────

    @staticmethod
    async def _validate_update_node(payload: Dict[str, Any]) -> None:
        p = UpdateNodePayload(**payload)

        if not p.node_id:
            raise ValidationError("node_id is required.", field="node_id")

        node = await ActionValidator._require_node_exists(p.node_id)
        await ActionValidator._require_not_archived(p.node_id, node)

        candidate_label = p.label
        if not candidate_label and isinstance(p.updates, dict):
            candidate_label = p.updates.get("label")
        if candidate_label:
            label = normalize_label(str(candidate_label)).upper()
            if label not in ALLOWED_LABELS:
                raise ValidationError(f"Invalid label: {candidate_label}", field="label")

    # ── Node Deletion ────────────────────────────────────────────────────

    @staticmethod
    async def _validate_delete_node(payload: Dict[str, Any]) -> None:
        p = DeleteNodePayload(**payload)

        if not p.node_id:
            raise ValidationError("node_id is required.", field="node_id")

        await ActionValidator._require_node_exists(p.node_id)

    # ── Edge Creation ────────────────────────────────────────────────────

    @staticmethod
    async def _validate_create_edge(payload: Dict[str, Any]) -> None:
        p = CreateEdgePayload(**payload)

        if not p.source or not p.target:
            raise ValidationError("Both source and target are required.", field="source")

        rel_type = p.relation_type.upper().strip()
        if rel_type not in ALLOWED_REL_TYPES:
            raise ValidationError(
                f"Unsupported relation type: {p.relation_type}. Allowed: {ALLOWED_REL_TYPES}",
                field="relation_type",
            )

        if p.source == p.target:
            raise ValidationError("Self-loops are not allowed.", field="source")

    # ── Edge Deletion ────────────────────────────────────────────────────

    @staticmethod
    async def _validate_delete_edge(payload: Dict[str, Any]) -> None:
        p = DeleteEdgePayload(**payload)

        if not p.source_id or not p.target_id:
            raise ValidationError("source_id and target_id are required.", field="source_id")

        rel_type = p.relation_type.upper().strip()
        if rel_type not in ALLOWED_REL_TYPES:
            raise ValidationError(f"Unsupported relation type: {p.relation_type}", field="relation_type")

    # ── Fire Engine ──────────────────────────────────────────────────────

    @staticmethod
    async def _validate_fire_engine(payload: Dict[str, Any]) -> None:
        p = FireEnginePayload(**payload)

        if not p.node_id:
            raise ValidationError("node_id is required.", field="node_id")

        node = await ActionValidator._require_node_exists(p.node_id)
        await ActionValidator._require_not_archived(p.node_id, node)

        labels = node.get("labels", [])
        if "ENGINE" not in labels:
            raise ValidationError(
                f"Node {p.node_id} is not an ENGINE. Cannot fire.",
                field="node_id",
            )

    # ── Inject Voltage ───────────────────────────────────────────────────

    @staticmethod
    async def _validate_inject_voltage(payload: Dict[str, Any]) -> None:
        p = InjectVoltagePayload(**payload)

        if not p.node_id:
            raise ValidationError("node_id is required.", field="node_id")

        if p.voltage_boost < 0 or p.voltage_boost > 100:
            raise ValidationError("voltage_boost must be between 0 and 100.", field="voltage_boost")

        node = await ActionValidator._require_node_exists(p.node_id)
        await ActionValidator._require_not_archived(p.node_id, node)

    # ── Stabilize Distortion ─────────────────────────────────────────────

    @staticmethod
    async def _validate_stabilize_distortion(payload: Dict[str, Any]) -> None:
        p = StabilizeDistortionPayload(**payload)

        if not p.node_id:
            raise ValidationError("node_id is required.", field="node_id")

        if not p.solution or not p.solution.strip():
            raise ValidationError("solution is required.", field="solution")

        node = await ActionValidator._require_node_exists(p.node_id)
        await ActionValidator._require_not_archived(p.node_id, node)

        labels = node.get("labels", [])
        if "DISTORTION" not in labels:
            raise ValidationError(
                f"Node {p.node_id} is not a DISTORTION. Cannot stabilize.",
                field="node_id",
            )

    # ── Log Progress ─────────────────────────────────────────────────────

    @staticmethod
    async def _validate_log_progress(payload: Dict[str, Any]) -> None:
        p = LogProgressPayload(**payload)

        if not p.node_id:
            raise ValidationError("node_id is required.", field="node_id")

        if not p.message or not p.message.strip():
            raise ValidationError("message is required.", field="message")

        node = await ActionValidator._require_node_exists(p.node_id)
        await ActionValidator._require_not_archived(p.node_id, node)

    # ── Merge Nodes ─────────────────────────────────────────────────────

    @staticmethod
    async def _validate_merge_nodes(payload: Dict[str, Any]) -> None:
        p = MergeNodesPayload(**payload)
        if not p.source or not p.target:
            raise ValidationError("source and target are required.", field="source")

        rel_type = p.relation_type.upper().strip()
        if rel_type not in ALLOWED_REL_TYPES and rel_type != "RELATED_TO":
            raise ValidationError(
                f"Unsupported relation type: {p.relation_type}. Allowed: {ALLOWED_REL_TYPES | {'RELATED_TO'}}",
                field="relation_type",
            )

    # ── Helpers ──────────────────────────────────────────────────────────

    @staticmethod
    async def _require_node_exists(node_id: str) -> Dict[str, Any]:
        """Fetch node and return its data, or raise if not found."""
        result = await db_client.execute_query(
            "MATCH (n:Entity {id: $id}) RETURN properties(n) as props, labels(n) as labels LIMIT 1",
            {"id": node_id},
        )
        if not result:
            raise ValidationError(f"Node '{node_id}' not found.", field="node_id")
        row = result[0]
        return {**row.get("props", {}), "labels": row.get("labels", [])}

    @staticmethod
    async def _require_not_archived(node_id: str, node: Dict[str, Any]) -> None:
        """Raise if node is archived."""
        if bool(node.get("archived", False)):
            raise ValidationError(
                f"Node '{node_id}' is archived and cannot be modified.",
                field="node_id",
            )
