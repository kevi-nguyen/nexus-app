"""
ActionExecutor — Central dispatcher for the UserAction pipeline.

All graph mutations flow through here:
  1. Validate the action
  2. Capture pre-mutation state (for undo)
  3. Execute the type-specific handler
  4. Persist the action to history
  5. Return the result

Handler implementations live in logic/handlers/ sub-modules.
Pulse scheduling lives in logic/pulse_scheduler.
"""
from __future__ import annotations

from typing import Any, Dict, List

from logic.action_history import action_history
from logic.action_validator import ActionValidator, ValidationError
from logic.handlers import (
    handle_create_node,
    handle_update_node,
    handle_delete_node,
    handle_create_edge,
    handle_delete_edge,
    handle_merge_nodes,
    handle_fire_engine,
    handle_inject_voltage,
    handle_stabilize_distortion,
    handle_log_progress,
    handle_undo_action,
)
from models.action_models import (
    ActionResponse,
    ActionSource,
    ActionStatus,
    ActionType,
    UserAction,
)
from utils.log import Log

# Re-export for backward compatibility (routers import from here)
from logic.pulse_scheduler import run_due_pulses, _advance_next_at  # noqa: F401


# ── Handler registry ─────────────────────────────────────────────────────

_HANDLERS = {
    ActionType.CREATE_NODE: handle_create_node,
    ActionType.UPDATE_NODE: handle_update_node,
    ActionType.DELETE_NODE: handle_delete_node,
    ActionType.CREATE_EDGE: handle_create_edge,
    ActionType.DELETE_EDGE: handle_delete_edge,
    ActionType.FIRE_ENGINE: handle_fire_engine,
    ActionType.INJECT_VOLTAGE: handle_inject_voltage,
    ActionType.STABILIZE_DISTORTION: handle_stabilize_distortion,
    ActionType.LOG_PROGRESS: handle_log_progress,
    ActionType.UNDO_ACTION: handle_undo_action,
    ActionType.MERGE_NODES: handle_merge_nodes,
}


class ActionExecutor:
    """Execute validated UserActions and persist them to history."""

    @staticmethod
    def _extract_created_node_id(result: Dict[str, Any]) -> str:
        """
        Extract created node ID from _exec_action() result payload.

        _exec_action wraps ActionResponse.data which itself wraps handler output,
        so ID can be either:
          - result["data"]["id"]                           (flat)
          - result["data"]["data"]["id"]                   (nested handler shape)
        """
        payload = result.get("data")
        if not isinstance(payload, dict):
            return ""

        node_id = payload.get("id")
        if node_id:
            return str(node_id)

        inner = payload.get("data")
        if isinstance(inner, dict) and inner.get("id"):
            return str(inner.get("id"))

        return ""

    async def execute(self, action: UserAction) -> ActionResponse:
        """
        Execute a single UserAction through the validated pipeline.
        """
        try:
            # 1. Validate
            await ActionValidator.validate(action)
            action.status = ActionStatus.VALIDATED

            # 2. Execute
            handler = _HANDLERS.get(action.type)
            if not handler:
                raise ValueError(f"No handler for action type: {action.type}")

            result = await handler(action)
            action.status = ActionStatus.EXECUTED
            action.result = result

            # 3. Persist
            try:
                await action_history.persist(action)
            except Exception as hist_exc:
                Log.warn(f"Action history persist failed (non-blocking): {hist_exc}")

            return ActionResponse(
                success=True,
                action_id=action.id,
                message=result.get("message", "Action executed."),
                data=result,
            )

        except ValidationError as ve:
            action.status = ActionStatus.FAILED
            action.error = ve.message
            Log.warn(f"Action {action.type.value} validation failed: {ve.message}")
            return ActionResponse(
                success=False,
                action_id=action.id,
                message=ve.message,
            )
        except Exception as exc:
            action.status = ActionStatus.FAILED
            action.error = str(exc)
            Log.error(f"Action {action.type.value} execution failed: {exc}")
            return ActionResponse(
                success=False,
                action_id=action.id,
                message=str(exc),
            )

    async def submit_proposal(self, proposal: Dict[str, Any]) -> Dict[str, Any]:
        """
        Legacy/Chat Proposal entry point. 
        Translates various proposal formats into UserAction objects and executes them.
        Migrated from Committer.
        """
        Log.info(f"ActionExecutor: routing proposal type={proposal.get('type') or 'Legacy/Manual'}")

        if not isinstance(proposal, dict):
            return {"success": False, "message": "Invalid proposal payload"}

        decision_meta = proposal.get("decision_meta")

        def _with_decision_meta(payload: Dict[str, Any]) -> Dict[str, Any]:
            if decision_meta:
                return {**payload, "decision_meta": decision_meta}
            return payload

        # ── Direct update payload (mobile compat) ────────────────────────
        if proposal.get("target_node_id") and (
            "new_name" in proposal
            or "new_description" in proposal
            or "new_label" in proposal
            or "metadata_updates" in proposal
        ):
            updates = {**(proposal.get("metadata_updates") or {})}
            if proposal.get("new_name"):
                updates["name"] = proposal["new_name"]
            if proposal.get("new_description"):
                updates["description"] = proposal["new_description"]
            if proposal.get("new_label"):
                updates["label"] = proposal["new_label"]

            return await self._exec_action(
                ActionType.UPDATE_NODE,
                _with_decision_meta({"node_id": proposal["target_node_id"], "updates": updates}),
            )

        # ── Direct progress payload ──────────────────────────────────────
        if proposal.get("target_node_id") and proposal.get("progress_message"):
            return await self._exec_action(
                ActionType.LOG_PROGRESS,
                _with_decision_meta({
                    "node_id": proposal["target_node_id"],
                    "message": proposal["progress_message"],
                    "voltage": (proposal.get("metadata") or {}).get("voltage", 10)
                    if isinstance(proposal.get("metadata"), dict)
                    else 10,
                }),
            )

        # ── Direct delete payload ────────────────────────────────────────
        delete_shape = {"target_node_id", "target_node_name", "reasoning", "message", "type"}
        if proposal.get("target_node_id") and (
            proposal.get("type") == "delete_node"
            or set(proposal.keys()).issubset(delete_shape)
        ):
            return await self._exec_action(
                ActionType.DELETE_NODE,
                _with_decision_meta({"node_id": proposal["target_node_id"]}),
            )

        # ── Legacy / mobile batch format ─────────────────────────────────
        if any(key in proposal for key in ["new_nodes", "updates", "deletions", "progress", "new_edges"]):
            results: List[Dict[str, Any]] = []
            created_id_map: Dict[str, str] = {}

            for node in proposal.get("new_nodes", []):
                res = await self._exec_action(
                    ActionType.CREATE_NODE,
                    _with_decision_meta({
                        "name": node.get("name"),
                        "label": node.get("label", "Entity"),
                        "description": node.get("description", ""),
                        "metadata": node.get("metadata") or {},
                        "properties": node.get("properties") or {},
                    }),
                )
                results.append(res)
                if res.get("success") and res.get("data"):
                    requested = str(node.get("id") or "")
                    created = self._extract_created_node_id(res)
                    if requested and created:
                        created_id_map[requested] = created

            for edge in proposal.get("new_edges", []):
                source_raw = str(edge.get("source") or "").strip()
                target_raw = str(edge.get("target") or "").strip()
                source = created_id_map.get(source_raw, source_raw)
                target = created_id_map.get(target_raw, target_raw)
                rel_type = str(edge.get("type") or edge.get("relation_type") or "").upper().strip()
                res = await self._exec_action(
                    ActionType.CREATE_EDGE,
                    _with_decision_meta({
                        "source": source,
                        "target": target,
                        "relation_type": rel_type,
                        "metadata": edge.get("metadata") or {},
                    }),
                )
                results.append(res)

            for update in proposal.get("updates", []):
                node_id = update.get("id") or update.get("node_id")
                updates = update.get("properties") or update.get("updates") or {}
                res = await self._exec_action(
                    ActionType.UPDATE_NODE,
                    _with_decision_meta({"node_id": node_id, "updates": updates}),
                )
                results.append(res)

            for delete_item in proposal.get("deletions", []):
                node_id = delete_item.get("id") or delete_item.get("node_id")
                results.append(await self._exec_action(ActionType.DELETE_NODE, _with_decision_meta({"node_id": node_id})))

            for progress_item in proposal.get("progress", []):
                node_id = progress_item.get("id") or progress_item.get("node_id")
                message = progress_item.get("message") or progress_item.get("progress_message")
                voltage = progress_item.get("voltage", 10)
                results.append(await self._exec_action(
                    ActionType.LOG_PROGRESS,
                    _with_decision_meta({"node_id": node_id, "message": message, "voltage": voltage}),
                ))

            success = all(r.get("success") for r in results) if results else True
            return {
                "success": success,
                "message": "Proposal processed." if success else "Some operations failed.",
                "details": results,
            }

        # ── Typed format: { type, params } ───────────────────────────────
        p_type = proposal.get("type")
        params = proposal.get("params", {})
        if p_type == "merge_nodes" and not params:
            params = {
                "source": proposal.get("source"),
                "target": proposal.get("target"),
                "relation_type": proposal.get("relation_type", "RELATED_TO"),
                "metadata": proposal.get("metadata") or {},
            }
        type_map = {
            "create_node": ActionType.CREATE_NODE,
            "update_node": ActionType.UPDATE_NODE,
            "delete_node": ActionType.DELETE_NODE,
            "log_progress": ActionType.LOG_PROGRESS,
            "merge_nodes": ActionType.MERGE_NODES,
        }
        action_type = type_map.get(p_type)
        if action_type:
            return await self._exec_action(action_type, _with_decision_meta(params))

        return {"success": False, "message": "Unknown proposal structure/type."}

    async def _exec_action(self, action_type: ActionType, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Create a UserAction from internal proposal and execute via the pipeline."""
        action = UserAction(
            type=action_type,
            payload=payload,
            source=ActionSource.CHAT,
            actor="agent",
        )
        try:
            resp = await self.execute(action)
            return {
                "success": resp.success,
                "message": resp.message,
                "data": resp.data,
                "action_id": resp.action_id,
            }
        except Exception as exc:
            Log.error(f"ActionExecutor._exec_action({action_type.value}) failed: {exc}")
            return {"success": False, "message": str(exc)}


action_executor = ActionExecutor()
