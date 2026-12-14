from pydantic import BaseModel, Field
from typing import List, Optional, Literal
from datetime import datetime


class NodeUpdate(BaseModel):
    """Represents a single update/progress entry for a node"""
    timestamp: str = Field(..., description="ISO 8601 timestamp of the update")
    message: str = Field(..., description="Description of the update or progress")
    type: Literal["created", "progress", "updated", "completed"] = Field(
        ..., 
        description="Type of update"
    )


class NodeMetadata(BaseModel):
    """Flexible metadata structure for nodes"""
    frequency: Optional[str] = None  # e.g., "daily", "weekly"
    goal: Optional[str] = None  # The goal statement
    target_duration: Optional[str] = None  # e.g., "30 minutes"
    deadline: Optional[str] = None  # ISO 8601 date
    priority: Optional[str] = None  # e.g., "high", "medium", "low"
    # Allow additional arbitrary fields
    extra: dict = Field(default_factory=dict)


class NodeDetail(BaseModel):
    """Complete node information including metadata and history"""
    id: str
    name: str
    label: str
    description: Optional[str] = None
    created_at: Optional[str] = None
    metadata: dict = Field(default_factory=dict)
    updates: List[NodeUpdate] = Field(default_factory=list)
    properties: dict = Field(default_factory=dict)
    metrics: dict = Field(default_factory=dict)


class ChatRequest(BaseModel):
    message: str
    history: List[dict] = Field(default_factory=list)


class NodeUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    label: Optional[str] = None
    metadata: Optional[dict] = None


class EngineFireRequest(BaseModel):
    message: str = "Engine fired."


class StabilizeRequest(BaseModel):
    solution: str


class LogProgressRequest(BaseModel):
    message: str
    voltage_boost: int = 20


# ─── List View Models ───────────────────────────────────────────────────────

class NodeSummary(BaseModel):
    """Flat summary model for list/table display — precomputed server-side."""
    id: str
    type: str  # label: Anchor, Engine, Pulse, Distortion, Topic, Archive
    name: str
    description: Optional[str] = None
    voltage: float = 0
    rpm: float = 0
    stability: float = 1.0
    penalty: float = 0
    status: str = "active"
    relation_count: int = 0
    last_activity: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class NodeListParams(BaseModel):
    """Query parameters for GET /nodes list endpoint."""
    type: Optional[str] = None
    status: Optional[str] = None
    min_voltage: Optional[float] = None
    max_voltage: Optional[float] = None
    search: Optional[str] = None
    sort: str = "updated_at"
    order: Literal["asc", "desc"] = "desc"
    limit: int = 50
    offset: int = 0


class NodeListResponse(BaseModel):
    """Paginated response for node list."""
    items: List[NodeSummary]
    total: int
    limit: int
    offset: int


class NodeStatsResponse(BaseModel):
    """Aggregate statistics for the graph."""
    total: int = 0
    by_type: dict = Field(default_factory=dict)
    by_status: dict = Field(default_factory=dict)
    avg_voltage: float = 0
    active_count: int = 0
    archived_count: int = 0


class BulkNodeRequest(BaseModel):
    """Request for bulk node operations."""
    node_ids: List[str]


class BulkUpdateRequest(BaseModel):
    """Request for bulk property updates."""
    node_ids: List[str]
    updates: dict = Field(default_factory=dict)


class InjectVoltageRequest(BaseModel):
    """Convenience request for POST /nodes/{id}/inject."""
    message: str = "Voltage injected."
    voltage_boost: int = 20
