"""Edge and relationship handlers: create edge, delete edge, merge nodes."""
from __future__ import annotations

from typing import Any, Dict

from db.neo4j_client import db_client
from logic.handlers._shared import _sanitize_properties, _resolve_node_id
from models.action_models import (
    CreateEdgePayload,
    DeleteEdgePayload,
    MergeNodesPayload,
    UserAction,
)


# ── Relationship type whitelist (defense-in-depth against Cypher injection) ──

_ALLOWED_REL_TYPES = frozenset({"FUELS", "BLOCKS", "BOOSTS", "ARCHIVES", "RELATED_TO"})


def _validate_rel_type(rel_type: str) -> str:
    """Whitelist-validate a relationship type before interpolating into Cypher."""
    cleaned = rel_type.upper().strip()
    if cleaned not in _ALLOWED_REL_TYPES:
        raise RuntimeError(f"Invalid relationship type: {rel_type}")
    return cleaned


async def handle_create_edge(action: UserAction) -> Dict[str, Any]:
    p = CreateEdgePayload(**action.payload)
    rel_type = _validate_rel_type(p.relation_type)

    # Resolve source and target (by id or name)
    source_id = await _resolve_node_id(p.source)
    target_id = await _resolve_node_id(p.target)

    if not source_id or not target_id:
        raise RuntimeError(f"Could not resolve edge nodes '{p.source}' -> '{p.target}'")

    metadata = _sanitize_properties(p.metadata or {})

    cypher = f"""
        MATCH (s:Entity {{id: $source_id}})
        MATCH (t:Entity {{id: $target_id}})
        MERGE (s)-[r:{rel_type}]->(t)
        SET r += $metadata,
            r.updated_at = datetime(),
            r.created_at = coalesce(r.created_at, datetime())
        RETURN s.id as source_id, t.id as target_id, type(r) as type
    """
    result = await db_client.execute_query(
        cypher, {"source_id": source_id, "target_id": target_id, "metadata": metadata}
    )
    if not result:
        raise RuntimeError("Edge creation failed.")
    return {"success": True, "message": "Edge created", "data": result[0]}


async def handle_merge_nodes(action: UserAction) -> Dict[str, Any]:
    """
    Handle a MergeNodes action by creating a relationship between two nodes.
    This uses the same underlying logic as create_edge but is semantically
    distinct for tracking and UI purposes.
    """
    p = MergeNodesPayload(**action.payload)
    rel_type = _validate_rel_type(p.relation_type)

    source_id = await _resolve_node_id(p.source)
    target_id = await _resolve_node_id(p.target)

    if not source_id or not target_id:
        raise RuntimeError(f"Could not resolve nodes for merge: '{p.source}' -> '{p.target}'")

    metadata = _sanitize_properties(p.metadata or {})

    # We use MERGE to ensure we don't duplicate existing identity relationships
    cypher = f"""
        MATCH (s:Entity {{id: $source_id}})
        MATCH (t:Entity {{id: $target_id}})
        MERGE (s)-[r:{rel_type}]->(t)
        SET r += $metadata,
            r.merged_at = datetime(),
            r.updated_at = datetime(),
            r.created_at = coalesce(r.created_at, datetime())
        RETURN s.id as source_id, t.id as target_id, type(r) as type
    """
    result = await db_client.execute_query(
        cypher, {"source_id": source_id, "target_id": target_id, "metadata": metadata}
    )
    if not result:
        raise RuntimeError("Merge operation failed.")

    return {
        "success": True,
        "message": f"Nodes merged with relationship {rel_type}",
        "data": result[0],
    }


async def handle_delete_edge(action: UserAction) -> Dict[str, Any]:
    p = DeleteEdgePayload(**action.payload)
    rel_type = _validate_rel_type(p.relation_type)

    # Capture edge state for undo
    pre_cypher = f"""
        MATCH (s:Entity {{id: $source_id}})-[r:{rel_type}]->(t:Entity {{id: $target_id}})
        RETURN properties(r) as props
    """
    pre_result = await db_client.execute_query(
        pre_cypher, {"source_id": p.source_id, "target_id": p.target_id}
    )
    if pre_result:
        action.previous_state = {
            "source_id": p.source_id,
            "target_id": p.target_id,
            "relation_type": rel_type,
            "metadata": pre_result[0].get("props", {}),
        }

    cypher = f"""
        MATCH (s:Entity {{id: $source_id}})-[r:{rel_type}]->(t:Entity {{id: $target_id}})
        DELETE r
        RETURN count(r) as deleted_count
    """
    result = await db_client.execute_query(
        cypher, {"source_id": p.source_id, "target_id": p.target_id}
    )
    count = result[0].get("deleted_count", 0) if result else 0

    return {
        "success": count > 0,
        "message": f"Deleted {count} edge(s) of type {rel_type}",
        "data": {"deleted_count": count},
    }
