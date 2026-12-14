"""Shared utilities for action handlers."""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from db.neo4j_client import db_client
from logic.mechanics import MECHANICS, distortion_load, distortion_penalty_factor, severity_to_score


def _to_property_value(value: Any) -> Any:
    """Sanitize a value for Neo4j property storage."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, list):
        if all(v is None or isinstance(v, (str, int, float, bool)) for v in value):
            return value
        return json.dumps(value)
    if isinstance(value, dict):
        return json.dumps(value)
    return str(value)


def _sanitize_properties(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Clean property keys and values for Neo4j."""
    sanitized: Dict[str, Any] = {}
    for key, value in (payload or {}).items():
        safe_key = "".join(x for x in str(key) if x.isalnum() or x == "_")
        if not safe_key:
            continue
        sanitized[safe_key] = _to_property_value(value)
    return sanitized


def _extract_label(labels: List[str]) -> str:
    non_entity = [l for l in labels if l != "Entity"]
    return non_entity[0] if non_entity else "Entity"


def _parse_updates(updates_json: Any) -> List[Dict[str, Any]]:
    try:
        return json.loads(updates_json) if isinstance(updates_json, str) else list(updates_json or [])
    except Exception:
        return []


def _severity_to_penalty(value: Any) -> float:
    if isinstance(value, (int, float)):
        return min(0.9, max(0.0, float(value) / 10.0))
    text = str(value or "").strip().lower()
    mapping = MECHANICS.distortion.severity_penalty_map
    if text in mapping:
        return float(mapping[text])
    try:
        return min(0.9, max(0.0, float(text) / 10.0))
    except Exception:
        return 0.2


async def _get_distortion_penalty(node_id: str) -> Dict[str, Any]:
    """Get combined distortion penalty for a node."""
    result = await db_client.execute_query(
        """
        MATCH (d:Entity:DISTORTION)-[r:BLOCKS]->(n:Entity {id: $id})
        WHERE coalesce(d.archived, false) = false
        RETURN d.id as id,
               d.name as name,
               coalesce(d.severity, r.severity, 'medium') as severity
        """,
        {"id": node_id},
    )

    if not result:
        return {"penalty": 0.0, "distortions": []}

    load = distortion_load(result)
    keep_factor = distortion_penalty_factor(load)
    combined = min(0.9, max(0.0, 1.0 - keep_factor))

    distortions = [
        {"id": r.get("id"), "name": r.get("name"), "severity": r.get("severity")}
        for r in result
    ]
    return {"penalty": combined, "keep_factor": keep_factor, "load": load, "distortions": distortions}


async def _capture_node_state(node_id: str) -> Dict[str, Any]:
    """Capture the full state of a node for undo purposes."""
    result = await db_client.execute_query(
        "MATCH (n:Entity {id: $id}) RETURN properties(n) as props, labels(n) as labels",
        {"id": node_id},
    )
    if not result:
        return {"node_id": node_id}
    props = result[0]["props"]
    labels = result[0].get("labels", [])
    return {"node_id": node_id, "labels": labels, **props}


async def _resolve_node_id(value: str) -> Optional[str]:
    """Resolve a node by id or name."""
    if not value:
        return None
    # Try exact ID first
    result = await db_client.execute_query(
        "MATCH (n:Entity {id: $value}) RETURN n.id as id LIMIT 1",
        {"value": value},
    )
    if result:
        return result[0]["id"]
    # Fallback to name lookup
    result = await db_client.execute_query(
        "MATCH (n:Entity) WHERE toLower(n.name) = toLower($value) RETURN n.id as id LIMIT 1",
        {"value": value},
    )
    if result:
        return result[0]["id"]
    return None
