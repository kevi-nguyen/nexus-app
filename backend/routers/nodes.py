"""Node endpoints — graph reads, convenience actions, inline progress, bulk ops, legacy CRUD."""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional, Dict, Any

from services.graph_reader import graph_reader
from logic.action_executor import action_executor
from models.action_models import ActionSource, ActionType, UserAction
from models.domain import (
    NodeListParams,
    NodeListResponse,
    NodeStatsResponse,
    EngineFireRequest,
    InjectVoltageRequest,
    LogProgressRequest,
    StabilizeRequest,
    BulkNodeRequest,
    BulkUpdateRequest,
    NodeUpdateRequest,
)
from utils.log import Log

router = APIRouter(tags=["nodes"])


# ═══════════════════════════════════════════════════════════════════════════
#  GRAPH READ
# ═══════════════════════════════════════════════════════════════════════════

@router.get("/graph")
async def get_graph_endpoint():
    return await graph_reader.get_full_graph()


# ═══════════════════════════════════════════════════════════════════════════
#  NODE LIST / INDEX
# ═══════════════════════════════════════════════════════════════════════════

@router.get("/nodes", response_model=NodeListResponse)
async def list_nodes(
    type: Optional[str] = Query(None, description="Filter by node type (Anchor, Engine, etc.)"),
    status: Optional[str] = Query(None, description="Filter by status (active, archived)"),
    min_voltage: Optional[float] = Query(None, ge=0, description="Minimum voltage"),
    max_voltage: Optional[float] = Query(None, le=200, description="Maximum voltage"),
    search: Optional[str] = Query(None, description="Search name/description"),
    sort: str = Query("updated_at", description="Sort field"),
    order: str = Query("desc", description="Sort order (asc/desc)"),
    limit: int = Query(50, ge=1, le=200, description="Page size"),
    offset: int = Query(0, ge=0, description="Offset"),
):
    """Paginated, filtered node list for the list view."""
    params = NodeListParams(
        type=type, status=status, min_voltage=min_voltage,
        max_voltage=max_voltage, search=search, sort=sort,
        order=order, limit=limit, offset=offset,
    )
    return await graph_reader.get_node_list(params)


@router.get("/nodes/stats", response_model=NodeStatsResponse)
async def get_node_stats():
    """Aggregate graph statistics."""
    return await graph_reader.get_node_stats()


@router.get("/nodes/today")
async def get_today_nodes():
    """Today's attention items — server-computed smart view."""
    return await graph_reader.get_today_nodes()


@router.get("/nodes/{node_id}/summary")
async def get_node_summary(node_id: str):
    """Single node summary with relation count."""
    summary = await graph_reader.get_node_summary(node_id)
    if not summary:
        raise HTTPException(status_code=404, detail="Node not found")
    return summary


# ═══════════════════════════════════════════════════════════════════════════
#  CONVENIENCE PROGRESS ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════════

@router.post("/nodes/{node_id}/fire")
async def fire_node_endpoint(node_id: str, req: EngineFireRequest = EngineFireRequest()):
    """Fire an engine node — convenience route."""
    action = UserAction(
        type=ActionType.FIRE_ENGINE,
        payload={"node_id": node_id, "message": req.message},
        source=ActionSource.API,
    )
    return await action_executor.execute(action)


@router.post("/nodes/{node_id}/inject")
async def inject_node_endpoint(node_id: str, req: InjectVoltageRequest = InjectVoltageRequest()):
    """Inject voltage into any node — convenience route."""
    action = UserAction(
        type=ActionType.INJECT_VOLTAGE,
        payload={"node_id": node_id, "message": req.message, "voltage_boost": req.voltage_boost},
        source=ActionSource.API,
    )
    return await action_executor.execute(action)


@router.post("/nodes/{node_id}/log")
async def log_node_endpoint(
    node_id: str,
    req: LogProgressRequest = LogProgressRequest(message="Progress logged."),
):
    """Log progress on a node — convenience route."""
    action = UserAction(
        type=ActionType.INJECT_VOLTAGE,
        payload={"node_id": node_id, "message": req.message, "voltage_boost": req.voltage_boost},
        source=ActionSource.API,
    )
    return await action_executor.execute(action)


# ═══════════════════════════════════════════════════════════════════════════
#  BULK OPERATIONS
# ═══════════════════════════════════════════════════════════════════════════

@router.post("/nodes/bulk/archive")
async def bulk_archive_nodes(req: BulkNodeRequest):
    """Archive multiple nodes in a single request."""
    results = []
    for nid in req.node_ids:
        action = UserAction(
            type=ActionType.UPDATE_NODE,
            payload={"node_id": nid, "updates": {"archived": True, "status": "archived"}},
            source=ActionSource.API,
        )
        resp = await action_executor.execute(action)
        results.append({"node_id": nid, "success": resp.success, "message": resp.message})
    return {"success": all(r["success"] for r in results), "results": results}


@router.post("/nodes/bulk/delete")
async def bulk_delete_nodes(req: BulkNodeRequest):
    """Soft-delete multiple nodes in a single request."""
    results = []
    for nid in req.node_ids:
        action = UserAction(
            type=ActionType.DELETE_NODE,
            payload={"node_id": nid},
            source=ActionSource.API,
        )
        resp = await action_executor.execute(action)
        results.append({"node_id": nid, "success": resp.success, "message": resp.message})
    return {"success": all(r["success"] for r in results), "results": results}


@router.post("/nodes/bulk/update")
async def bulk_update_nodes(req: BulkUpdateRequest):
    """Update properties on multiple nodes in a single request."""
    results = []
    for nid in req.node_ids:
        action = UserAction(
            type=ActionType.UPDATE_NODE,
            payload={"node_id": nid, **req.updates},
            source=ActionSource.API,
        )
        resp = await action_executor.execute(action)
        results.append({"node_id": nid, "success": resp.success, "message": resp.message})
    return {"success": all(r["success"] for r in results), "results": results}


# ═══════════════════════════════════════════════════════════════════════════
#  SINGLE NODE CRUD (legacy paths preserved)
# ═══════════════════════════════════════════════════════════════════════════

@router.get("/node/{node_id}")
async def get_node_endpoint(node_id: str):
    node = await graph_reader.get_node_details(node_id)
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    return node


@router.patch("/node/{node_id}")
async def update_node_endpoint(node_id: str, updates: Dict[str, Any]):
    action = UserAction(
        type=ActionType.UPDATE_NODE,
        payload={"node_id": node_id, **updates},
        source=ActionSource.API,
    )
    resp = await action_executor.execute(action)
    return resp.data if resp.success else {"success": False, "message": resp.message}


@router.delete("/node/{node_id}")
async def delete_node_endpoint(node_id: str):
    action = UserAction(
        type=ActionType.DELETE_NODE,
        payload={"node_id": node_id},
        source=ActionSource.API,
    )
    resp = await action_executor.execute(action)
    return resp.data if resp.success else {"success": False, "message": resp.message}


@router.post("/node/{node_id}/log-voltage")
async def log_voltage_endpoint(node_id: str, data: Dict[str, Any]):
    action = UserAction(
        type=ActionType.INJECT_VOLTAGE,
        payload={
            "node_id": node_id,
            "message": data.get("message", "Voltage log"),
            "voltage_boost": data.get("voltage_boost", 20),
        },
        source=ActionSource.API,
    )
    resp = await action_executor.execute(action)
    return resp.data if resp.success else {"success": False, "message": resp.message}


# ═══════════════════════════════════════════════════════════════════════════
#  LEGACY ENDPOINTS (deprecated — routed through action pipeline)
# ═══════════════════════════════════════════════════════════════════════════

@router.post("/engine/fire", deprecated=True)
async def fire_engine_endpoint(node_id: str, req: EngineFireRequest):
    """Deprecated: use POST /nodes/{node_id}/fire instead."""
    Log.info(f"Firing Engine: {node_id}")
    action = UserAction(
        type=ActionType.FIRE_ENGINE,
        payload={"node_id": node_id, "message": req.message},
        source=ActionSource.API,
    )
    resp = await action_executor.execute(action)
    return resp.data if resp.success else {"success": False, "message": resp.message}


@router.post("/engine/{node_id}/fire", deprecated=True)
async def fire_engine_path_endpoint(node_id: str, req: EngineFireRequest):
    """Deprecated: use POST /nodes/{node_id}/fire instead."""
    Log.info(f"Firing Engine: {node_id}")
    action = UserAction(
        type=ActionType.FIRE_ENGINE,
        payload={"node_id": node_id, "message": req.message},
        source=ActionSource.API,
    )
    resp = await action_executor.execute(action)
    return resp.data if resp.success else {"success": False, "message": resp.message}


@router.post("/log/progress", deprecated=True)
async def log_progress_endpoint(node_id: str, req: LogProgressRequest):
    """Deprecated: use POST /nodes/{node_id}/log instead."""
    Log.info(f"Logging Progress: {node_id}")
    action = UserAction(
        type=ActionType.INJECT_VOLTAGE,
        payload={"node_id": node_id, "message": req.message, "voltage_boost": req.voltage_boost},
        source=ActionSource.API,
    )
    resp = await action_executor.execute(action)
    return resp.data if resp.success else {"success": False, "message": resp.message}


@router.post("/distortion/stabilize", deprecated=True)
async def stabilize_endpoint(node_id: str, req: StabilizeRequest):
    """Deprecated: use POST /actions with type=stabilize_distortion instead."""
    Log.info(f"Stabilizing Distortion: {node_id}")
    action = UserAction(
        type=ActionType.STABILIZE_DISTORTION,
        payload={"node_id": node_id, "solution": req.solution},
        source=ActionSource.API,
    )
    resp = await action_executor.execute(action)
    return resp.data if resp.success else {"success": False, "message": resp.message}


@router.post("/distortion/{node_id}/stabilize", deprecated=True)
async def stabilize_path_endpoint(node_id: str, req: StabilizeRequest):
    """Deprecated: use POST /actions with type=stabilize_distortion instead."""
    Log.info(f"Stabilizing Distortion: {node_id}")
    action = UserAction(
        type=ActionType.STABILIZE_DISTORTION,
        payload={"node_id": node_id, "solution": req.solution},
        source=ActionSource.API,
    )
    resp = await action_executor.execute(action)
    return resp.data if resp.success else {"success": False, "message": resp.message}


@router.post("/pulse/run-due")
async def run_due_pulses_endpoint():
    """Run due pulses — fully migrated to ActionExecutor."""
    from logic.action_executor import run_due_pulses
    Log.info("Running due pulses")
    return await run_due_pulses()
