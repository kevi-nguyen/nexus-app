"""Undo handler — restores pre-mutation state for reversible actions."""
from __future__ import annotations

from typing import Any, Dict

from db.neo4j_client import db_client
from logic.action_history import action_history
from models.action_models import (
    ActionStatus,
    ActionType,
    UndoActionPayload,
    UserAction,
)


async def handle_undo_action(action: UserAction) -> Dict[str, Any]:
    """Undo a previous action by restoring pre-mutation state."""
    p = UndoActionPayload(**action.payload)

    # Get the original action
    original = await action_history.get_by_id(p.target_action_id)
    if not original:
        raise RuntimeError(f"Action '{p.target_action_id}' not found.")

    if original.get("status") == ActionStatus.REVERTED.value:
        raise RuntimeError("Action has already been reverted.")

    prev = original.get("previous_state")
    orig_type = original.get("type")

    if prev is None:
        raise RuntimeError("Action has no previous state to restore.")

    node_id = prev.get("node_id")

    if orig_type == ActionType.CREATE_NODE.value:
        # Undo create → soft-delete the created node
        created_id = None
        if original.get("result") and original["result"].get("data"):
            created_id = original["result"]["data"].get("id")
        if created_id:
            await db_client.execute_query(
                """
                MATCH (n:Entity {id: $id})
                SET n.archived = true, n.deleted_at = datetime(), n.updated_at = datetime()
                """,
                {"id": created_id},
            )
            msg = f"Undone: node '{created_id}' archived."
        else:
            msg = "Undo: no created node ID found."

    elif orig_type == ActionType.UPDATE_NODE.value:
        # Undo update → restore previous property values
        if node_id and prev:
            restore_props = {k: v for k, v in prev.items() if k not in ("node_id", "labels")}
            if restore_props:
                set_parts = [f"n.{k} = ${k}" for k in restore_props]
                set_parts.append("n.updated_at = datetime()")
                cypher = f"MATCH (n:Entity {{id: $id}}) SET {', '.join(set_parts)}"
                await db_client.execute_query(cypher, {"id": node_id, **restore_props})
        msg = f"Undone: node '{node_id}' restored to previous state."

    elif orig_type == ActionType.DELETE_NODE.value:
        # Undo delete → un-archive
        if node_id:
            await db_client.execute_query(
                """
                MATCH (n:Entity {id: $id})
                SET n.archived = false,
                    n.deleted_at = null,
                    n.archived_at = null,
                    n.updated_at = datetime()
                """,
                {"id": node_id},
            )
        msg = f"Undone: node '{node_id}' restored."

    elif orig_type == ActionType.FIRE_ENGINE.value:
        # Undo fire → restore previous RPM
        if node_id:
            await db_client.execute_query(
                """
                MATCH (n:Entity {id: $id})
                SET n.rpm = $rpm, n.updates_json = $updates_json, n.updated_at = datetime()
                """,
                {
                    "id": node_id,
                    "rpm": prev.get("rpm", 0),
                    "updates_json": prev.get("updates_json", "[]"),
                },
            )
        msg = f"Undone: engine '{node_id}' RPM restored."

    elif orig_type == ActionType.INJECT_VOLTAGE.value:
        # Undo voltage injection → restore previous metrics
        if node_id:
            await db_client.execute_query(
                """
                MATCH (n:Entity {id: $id})
                SET n.voltage = $voltage,
                    n.rpm = $rpm,
                    n.stability = $stability,
                    n.charge = $charge,
                    n.updates_json = $updates_json,
                    n.updated_at = datetime()
                """,
                {
                    "id": node_id,
                    "voltage": prev.get("voltage", 0),
                    "rpm": prev.get("rpm", 0),
                    "stability": prev.get("stability", 1.0),
                    "charge": prev.get("charge", 0),
                    "updates_json": prev.get("updates_json", "[]"),
                },
            )
        msg = f"Undone: voltage injection on '{node_id}' reverted."

    else:
        msg = f"Undo not supported for action type: {orig_type}"

    # Mark original action as reverted
    await action_history.update_status(p.target_action_id, ActionStatus.REVERTED)

    return {"success": True, "message": msg}
