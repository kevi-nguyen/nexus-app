"""
UserAction Domain Models — Canonical action pipeline types.

Every graph mutation flows through a UserAction.  Each action is serializable,
persistable, and (where possible) reversible.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ─── Enums ──────────────────────────────────────────────────────────────────

class ActionType(str, Enum):
    CREATE_NODE = "create_node"
    UPDATE_NODE = "update_node"
    DELETE_NODE = "delete_node"
    CREATE_EDGE = "create_edge"
    DELETE_EDGE = "delete_edge"
    FIRE_ENGINE = "fire_engine"
    INJECT_VOLTAGE = "inject_voltage"
    STABILIZE_DISTORTION = "stabilize_distortion"
    LOG_PROGRESS = "log_progress"
    ADD_NOTE = "add_note"
    UNDO_ACTION = "undo_action"
    MERGE_NODES = "merge_nodes"


class ActionSource(str, Enum):
    UI = "ui"
    CHAT = "chat"
    API = "api"


class ActionStatus(str, Enum):
    PENDING = "pending"
    VALIDATED = "validated"
    EXECUTED = "executed"
    FAILED = "failed"
    REVERTED = "reverted"


# ─── Typed Payloads ─────────────────────────────────────────────────────────

class CreateNodePayload(BaseModel):
    name: str
    label: str
    description: str = ""
    metadata: Dict[str, Any] = Field(default_factory=dict)
    properties: Dict[str, Any] = Field(default_factory=dict)


class UpdateNodePayload(BaseModel):
    node_id: str
    updates: Dict[str, Any] = Field(default_factory=dict)
    # Individual top-level convenience fields
    name: Optional[str] = None
    description: Optional[str] = None
    label: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class DeleteNodePayload(BaseModel):
    node_id: str
    hard_delete: bool = False  # soft-delete by default


class CreateEdgePayload(BaseModel):
    source: str  # node_id or name
    target: str  # node_id or name
    relation_type: str  # FUELS, BLOCKS, BOOSTS, ARCHIVES
    metadata: Dict[str, Any] = Field(default_factory=dict)


class DeleteEdgePayload(BaseModel):
    source_id: str
    target_id: str
    relation_type: str


class FireEnginePayload(BaseModel):
    node_id: str
    message: str = "Engine fired."


class InjectVoltagePayload(BaseModel):
    node_id: str
    message: str = "Voltage injected."
    voltage_boost: int = 20


class StabilizeDistortionPayload(BaseModel):
    node_id: str
    solution: str


class LogProgressPayload(BaseModel):
    node_id: str
    message: str
    voltage: int = 10


class AddNotePayload(BaseModel):
    node_id: str
    note: str


class UndoActionPayload(BaseModel):
    target_action_id: str


class MergeNodesPayload(BaseModel):
    source: str  # id or name
    target: str  # id or name
    relation_type: str = "RELATED_TO"
    metadata: Dict[str, Any] = Field(default_factory=dict)


# ─── Payload type mapping ───────────────────────────────────────────────────

PAYLOAD_TYPE_MAP = {
    ActionType.CREATE_NODE: CreateNodePayload,
    ActionType.UPDATE_NODE: UpdateNodePayload,
    ActionType.DELETE_NODE: DeleteNodePayload,
    ActionType.CREATE_EDGE: CreateEdgePayload,
    ActionType.DELETE_EDGE: DeleteEdgePayload,
    ActionType.FIRE_ENGINE: FireEnginePayload,
    ActionType.INJECT_VOLTAGE: InjectVoltagePayload,
    ActionType.STABILIZE_DISTORTION: StabilizeDistortionPayload,
    ActionType.LOG_PROGRESS: LogProgressPayload,
    ActionType.ADD_NOTE: AddNotePayload,
    ActionType.UNDO_ACTION: UndoActionPayload,
    ActionType.MERGE_NODES: MergeNodesPayload,
}


# ─── Core Action Model ──────────────────────────────────────────────────────

class UserAction(BaseModel):
    """Canonical domain model for every system mutation."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: ActionType
    actor: str = "user"
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source: ActionSource = ActionSource.UI
    payload: Dict[str, Any] = Field(default_factory=dict)
    status: ActionStatus = ActionStatus.PENDING
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    # For undo support: stores pre-mutation state
    previous_state: Optional[Dict[str, Any]] = None
    reverse_action_id: Optional[str] = None

    def get_typed_payload(self) -> BaseModel:
        """Parse self.payload into the correct typed payload model."""
        payload_cls = PAYLOAD_TYPE_MAP.get(self.type)
        if payload_cls is None:
            raise ValueError(f"No payload type registered for {self.type}")
        return payload_cls(**self.payload)


# ─── API Request / Response Models ──────────────────────────────────────────

class ActionRequest(BaseModel):
    """Incoming request to submit an action via POST /actions."""
    type: ActionType
    payload: Dict[str, Any]
    source: ActionSource = ActionSource.UI
    actor: str = "user"


class ActionResponse(BaseModel):
    """Standard response from the action pipeline."""
    success: bool
    action_id: str
    message: str = ""
    data: Optional[Dict[str, Any]] = None


class ActionHistoryQuery(BaseModel):
    """Query parameters for GET /actions/history."""
    limit: int = 50
    offset: int = 0
    node_id: Optional[str] = None
    action_type: Optional[ActionType] = None
    source: Optional[ActionSource] = None


class UndoRequest(BaseModel):
    """Incoming request to undo an action via POST /actions/undo."""
    action_id: str
