"""Node mutation handlers: create, update, delete."""
from __future__ import annotations

import json
import uuid
from typing import Any, Dict

from db.neo4j_client import db_client
from logic.handlers._shared import _sanitize_properties, _capture_node_state
from logic.metadata_schema import normalize_label
from models.action_models import (
    CreateNodePayload,
    UpdateNodePayload,
    DeleteNodePayload,
    UserAction,
)


async def handle_create_node(action: UserAction) -> Dict[str, Any]:
    p = CreateNodePayload(**action.payload)
    label = normalize_label(p.label).upper()
    label = "".join(x for x in label if x.isalnum()) or "ENTITY"

    node_id = str(uuid.uuid4())

    metadata = _sanitize_properties(p.metadata or {})
    properties = p.properties if isinstance(p.properties, dict) else {}
    merged_props = _sanitize_properties({**properties, **metadata})
    description = (p.description or "").strip()

    query_params = {
        "id": node_id,
        "name": p.name.strip(),
        "description": description,
        "metadata_json": json.dumps(p.metadata or {}),
        "props": merged_props,
        "archived": False,
        "label": label,
    }

    cypher = """
        CREATE (n:Entity)
        SET n.id = $id,
            n.name = $name,
            n.description = $description,
            n.metadata_json = $metadata_json,
            n.archived = $archived,
            n.voltage = 0,
            n.created_at = datetime(),
            n.updated_at = datetime()
        SET n += $props
        WITH n
        CALL apoc.create.addLabels(n, [$label]) YIELD node
        RETURN node.id as id, node.name as name, labels(node) as labels
    """

    result = await db_client.execute_query(cypher, query_params)
    if not result:
        raise RuntimeError("Node creation returned no data.")

    data = result[0]
    return {
        "success": True,
        "message": f"Created node '{p.name}'",
        "data": data,
    }


async def handle_update_node(action: UserAction) -> Dict[str, Any]:
    p = UpdateNodePayload(**action.payload)

    # Capture pre-state for undo
    action.previous_state = await _capture_node_state(p.node_id)

    # Get current node
    result = await db_client.execute_query(
        "MATCH (n:Entity {id: $id}) RETURN properties(n) as props, labels(n) as labels",
        {"id": p.node_id},
    )
    if not result:
        raise RuntimeError("Node not found.")

    props = result[0]["props"]
    current_labels = result[0].get("labels", [])

    # Build SET clauses dynamically
    set_clauses = ["n.updated_at = datetime()"]
    params: Dict[str, Any] = {"id": p.node_id}
    label_change = None

    updates: Dict[str, Any] = {}
    if isinstance(p.updates, dict):
        updates.update(p.updates)
    # Backward-compatible support for top-level update fields.
    if p.name is not None:
        updates["name"] = p.name
    if p.description is not None:
        updates["description"] = p.description
    if p.label is not None:
        updates["label"] = p.label
    if p.metadata is not None:
        updates["metadata"] = p.metadata
    clean = _sanitize_properties(updates)

    # Extract special fields
    if "name" in clean:
        set_clauses.append("n.name = $name")
        params["name"] = clean.pop("name")
    if "description" in clean:
        set_clauses.append("n.description = $description")
        params["description"] = clean.pop("description")
    if "metadata" in updates and isinstance(updates.get("metadata"), dict):
        set_clauses.append("n.metadata_json = $metadata_json")
        params["metadata_json"] = json.dumps(updates["metadata"])
        clean.pop("metadata", None)
    if "label" in clean:
        new_label = normalize_label(str(clean.pop("label"))).upper()
        new_label = "".join(x for x in new_label if x.isalnum()) or "ENTITY"
        if new_label not in current_labels:
            label_change = new_label
    if "archived" in clean:
        set_clauses.append("n.archived = $archived")
        params["archived"] = bool(clean.pop("archived"))
        if params["archived"]:
            set_clauses.append("n.archived_at = datetime()")

    # Remaining properties
    for key, value in clean.items():
        set_clauses.append(f"n.{key} = ${key}")
        params[key] = value

    cypher = f"MATCH (n:Entity {{id: $id}}) SET {', '.join(set_clauses)}"

    if label_change:
        # Remove old non-Entity labels, add new one
        old_labels = [l for l in current_labels if l != "Entity"]
        if old_labels:
            cypher += f"\nREMOVE n:{':'.join(old_labels)}"
        cypher += f"\nSET n:{label_change}"

    cypher += "\nRETURN properties(n) as props, labels(n) as labels"

    result = await db_client.execute_query(cypher, params)
    if not result:
        raise RuntimeError("Update failed.")

    return {
        "success": True,
        "message": f"Updated node '{p.node_id}'",
        "data": result[0],
    }


async def handle_delete_node(action: UserAction) -> Dict[str, Any]:
    p = DeleteNodePayload(**action.payload)

    # Capture pre-state
    action.previous_state = await _capture_node_state(p.node_id)

    # Soft-delete: archive the node
    result = await db_client.execute_query(
        """
        MATCH (n:Entity {id: $id})
        SET n.archived = true,
            n.deleted_at = datetime(),
            n.archived_at = datetime(),
            n.updated_at = datetime(),
            n.access_count = 0,
            n.compression = 1.0
        REMOVE n:ANCHOR:ENGINE:PULSE:DISTORTION
        SET n:ARCHIVE
        RETURN n.name as name
        """,
        {"id": p.node_id},
    )
    if not result:
        raise RuntimeError("Node not found for deletion.")

    return {
        "success": True,
        "message": f"Archived node '{result[0].get('name', p.node_id)}'",
        "data": result[0],
    }
