"""Action pipeline routes — unified mutation API."""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional

from logic.action_executor import action_executor
from logic.action_history import action_history
from models.action_models import (
    ActionRequest,
    ActionResponse,
    ActionSource,
    ActionType,
    UndoRequest,
    UserAction,
)

router = APIRouter(prefix="/actions", tags=["actions"])


@router.post("", response_model=ActionResponse)
async def submit_action(req: ActionRequest):
    """Unified action submission — every graph mutation flows through here."""
    action = UserAction(
        type=req.type,
        payload=req.payload,
        source=req.source,
        actor=req.actor,
    )
    return await action_executor.execute(action)


@router.get("/{action_id}")
async def get_action(action_id: str):
    """Fetch a single action by ID."""
    record = await action_history.get_by_id(action_id)
    if not record:
        raise HTTPException(status_code=404, detail="Action not found")
    return record


@router.get("/history")
async def get_action_history(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    node_id: Optional[str] = None,
    action_type: Optional[str] = None,
    source: Optional[str] = None,
):
    """Paginated action history with optional filters."""
    return await action_history.get_history(
        limit=limit,
        offset=offset,
        node_id=node_id,
        action_type=action_type,
        source=source,
    )


@router.post("/undo", response_model=ActionResponse)
async def undo_action(req: UndoRequest):
    """Undo a previously executed action."""
    action = UserAction(
        type=ActionType.UNDO_ACTION,
        payload={"target_action_id": req.action_id},
        source=ActionSource.UI,
    )
    return await action_executor.execute(action)


@router.get("/node/{node_id}/timeline")
async def get_node_timeline(node_id: str, limit: int = Query(100, ge=1, le=500)):
    """Action timeline for a specific node."""
    return await action_history.get_node_timeline(node_id, limit=limit)
