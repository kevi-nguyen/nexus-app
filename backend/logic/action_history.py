"""
ActionHistory — Persist and query UserAction records in Neo4j.

Each action is stored as an `Action` node linked to the target entity node
via an `ACTED_ON` relationship.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from db.neo4j_client import db_client
from models.action_models import ActionStatus, ActionType, UserAction
from utils.log import Log


class ActionHistory:
    """Persist and query action records."""

    @staticmethod
    async def persist(action: UserAction) -> None:
        """Write an Action node to Neo4j."""
        cypher = """
            CREATE (a:Action {
                id: $id,
                type: $type,
                actor: $actor,
                timestamp: $timestamp,
                source: $source,
                payload_json: $payload_json,
                decision_meta_json: $decision_meta_json,
                status: $status,
                result_json: $result_json,
                error: $error,
                previous_state_json: $previous_state_json,
                reverse_action_id: $reverse_action_id,
                created_at: datetime()
            })
            RETURN a.id as id
        """
        params = {
            "id": action.id,
            "type": action.type.value,
            "actor": action.actor,
            "timestamp": action.timestamp.isoformat(),
            "source": action.source.value,
            "payload_json": json.dumps(action.payload),
            "decision_meta_json": json.dumps(action.payload.get("decision_meta"))
            if isinstance(action.payload.get("decision_meta"), dict)
            else None,
            "status": action.status.value,
            "result_json": json.dumps(action.result) if action.result else None,
            "error": action.error,
            "previous_state_json": json.dumps(action.previous_state) if action.previous_state else None,
            "reverse_action_id": action.reverse_action_id,
        }

        try:
            await db_client.execute_query(cypher, params)
        except Exception as exc:
            Log.error(f"ActionHistory.persist failed: {exc}")
            raise

        # Link to target node if applicable
        target_node_id = ActionHistory._extract_target_node_id(action)
        if target_node_id:
            link_cypher = """
                MATCH (a:Action {id: $action_id})
                MATCH (n:Entity {id: $node_id})
                MERGE (a)-[:ACTED_ON]->(n)
            """
            try:
                await db_client.execute_query(link_cypher, {
                    "action_id": action.id,
                    "node_id": target_node_id,
                })
            except Exception as exc:
                Log.warn(f"ActionHistory: could not link action {action.id} to node {target_node_id}: {exc}")

    @staticmethod
    async def update_status(action_id: str, status: ActionStatus,
                            result: Optional[Dict[str, Any]] = None,
                            error: Optional[str] = None,
                            previous_state: Optional[Dict[str, Any]] = None) -> None:
        """Update the status/result of an existing Action node."""
        set_clauses = ["a.status = $status", "a.updated_at = datetime()"]
        params: Dict[str, Any] = {"id": action_id, "status": status.value}

        if result is not None:
            set_clauses.append("a.result_json = $result_json")
            params["result_json"] = json.dumps(result)
        if error is not None:
            set_clauses.append("a.error = $error")
            params["error"] = error
        if previous_state is not None:
            set_clauses.append("a.previous_state_json = $previous_state_json")
            params["previous_state_json"] = json.dumps(previous_state)

        cypher = f"MATCH (a:Action {{id: $id}}) SET {', '.join(set_clauses)}"
        await db_client.execute_query(cypher, params)

    @staticmethod
    async def get_by_id(action_id: str) -> Optional[Dict[str, Any]]:
        """Fetch a single action record."""
        cypher = """
            MATCH (a:Action {id: $id})
            RETURN properties(a) as props
            LIMIT 1
        """
        result = await db_client.execute_query(cypher, {"id": action_id})
        if not result:
            return None
        return ActionHistory._parse_action_record(result[0]["props"])

    @staticmethod
    async def get_history(
        limit: int = 50,
        offset: int = 0,
        node_id: Optional[str] = None,
        action_type: Optional[str] = None,
        source: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Fetch paginated action history with optional filters."""
        where_clauses = []
        params: Dict[str, Any] = {"limit": limit, "offset": offset}

        if node_id:
            # Filter to actions that acted on this node
            where_clauses.append("EXISTS { MATCH (a)-[:ACTED_ON]->(:Entity {id: $node_id}) }")
            params["node_id"] = node_id
        if action_type:
            where_clauses.append("a.type = $action_type")
            params["action_type"] = action_type
        if source:
            where_clauses.append("a.source = $source")
            params["source"] = source

        where = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

        cypher = f"""
            MATCH (a:Action)
            {where}
            RETURN properties(a) as props
            ORDER BY a.timestamp DESC
            SKIP $offset
            LIMIT $limit
        """
        results = await db_client.execute_query(cypher, params)
        return [ActionHistory._parse_action_record(r["props"]) for r in results]

    @staticmethod
    async def get_node_timeline(node_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Fetch all actions for a specific node, ordered by time."""
        cypher = """
            MATCH (a:Action)-[:ACTED_ON]->(:Entity {id: $node_id})
            RETURN properties(a) as props
            ORDER BY a.timestamp DESC
            LIMIT $limit
        """
        results = await db_client.execute_query(cypher, {"node_id": node_id, "limit": limit})
        return [ActionHistory._parse_action_record(r["props"]) for r in results]

    # ── Helpers ──────────────────────────────────────────────────────────

    @staticmethod
    def _extract_target_node_id(action: UserAction) -> Optional[str]:
        """Extract the primary target node_id from the action payload."""
        payload = action.payload
        # Most payload types have node_id
        if "node_id" in payload:
            return payload["node_id"]
        # create_node: look for the created node id in result
        if action.type == ActionType.CREATE_NODE and action.result:
            data = action.result.get("data", {})
            return data.get("id")
        return None

    @staticmethod
    def _parse_action_record(props: Dict[str, Any]) -> Dict[str, Any]:
        """Parse raw Neo4j Action node properties into a clean dict."""
        record: Dict[str, Any] = {
            "id": props.get("id"),
            "type": props.get("type"),
            "actor": props.get("actor"),
            "timestamp": str(props.get("timestamp", "")),
            "source": props.get("source"),
            "status": props.get("status"),
            "error": props.get("error"),
            "reverse_action_id": props.get("reverse_action_id"),
        }
        # Parse JSON fields
        for json_field, out_field in [
            ("payload_json", "payload"),
            ("decision_meta_json", "decision_meta"),
            ("result_json", "result"),
            ("previous_state_json", "previous_state"),
        ]:
            raw = props.get(json_field)
            if raw and isinstance(raw, str):
                try:
                    record[out_field] = json.loads(raw)
                except Exception:
                    record[out_field] = None
            else:
                record[out_field] = raw
        return record


action_history = ActionHistory()
