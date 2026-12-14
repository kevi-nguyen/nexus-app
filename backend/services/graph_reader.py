from typing import Dict, Any, List, Optional
import uuid
import json
from db.neo4j_client import db_client
from logic.mechanics import compute_node_metrics, edge_flow
from utils.log import Log
from models.domain import NodeDetail, NodeUpdate, NodeSummary, NodeListParams, NodeListResponse, NodeStatsResponse

class GraphReader:
    @staticmethod
    async def get_full_graph() -> Dict[str, List[Dict[str, Any]]]:
        """
        Fetch all nodes and relationships for visualization.
        """
        Log.info("Fetching full graph...")
        
        # Fetch domain entities, excluding Action/Progress metadata.
        # Show ARCHIVE nodes even if archived=true, as they represent "memories".
        cypher = """
            MATCH (n:Entity)
            WHERE NOT (n.archived = true AND NOT n:ARCHIVE)
            OPTIONAL MATCH (n)-[r]->(m:Entity)
            WHERE NOT (m.archived = true AND NOT m:ARCHIVE)
            RETURN 
                properties(n) as props,
                labels(n) as labels,
                r,
                m.id as target_id
        """
        
        try:
            results = await db_client.execute_query(cypher)

            nodes: Dict[str, Dict[str, Any]] = {}
            links: List[Dict[str, Any]] = []

            for row in results:
                props = row["props"]
                n_id = props.get("id")
                if n_id and n_id not in nodes:
                    labels = [l for l in row.get("labels", []) if l != "Entity"]
                    penalty = float(props.get("distortion_penalty", 0.0) or 0.0)
                    keep = max(0.1, 1.0 - penalty)
                    effective = float(props.get("effective_voltage", 0.0) or 0.0)
                    if effective <= 0.0:
                        effective = float(props.get("voltage", 0.0) or 0.0) * keep
                    node_data = {
                        "id": n_id,
                        "name": props.get("name", "Unknown"),
                        "label": labels[0] if labels else "Entity",
                        "description": props.get("description", ""),
                        "status": "archived" if props.get("archived") else props.get("status", "active"),
                        "voltage": props.get("voltage", 0),
                        "rpm": props.get("rpm", 0),
                        "stability": props.get("stability", 1.0),
                        "charge": props.get("charge", 0),
                        "severity": props.get("severity"),
                        "distortion_penalty": round(penalty, 4),
                        "effective_voltage": round(effective, 4),
                        "updated_at": str(props.get("updated_at", "")) if props.get("updated_at") else None,
                        "created_at": str(props.get("created_at", "")) if props.get("created_at") else None,
                        "archived": bool(props.get("archived", False)),
                    }
                    nodes[n_id] = node_data

                rel = row["r"]
                if rel is not None:
                    rel_type = getattr(rel, "type", "UNKNOWN")
                    weight = 1.0
                    try:
                        weight = float(rel.get("weight", 1.0))
                    except Exception:
                        weight = 1.0
                    links.append(
                        {
                            "id": str(getattr(rel, "id", uuid.uuid4())),
                            "source": n_id,
                            "target": row["target_id"],
                            "type": rel_type,
                            "weight": weight,
                        }
                    )

            input_energy: Dict[str, float] = {nid: 0.0 for nid in nodes}
            output_energy: Dict[str, float] = {nid: 0.0 for nid in nodes}

            for link in links:
                source = str(link.get("source") or "")
                target = str(link.get("target") or "")
                if source not in nodes or target not in nodes:
                    continue
                source_eff = float(nodes[source].get("effective_voltage", 0.0) or 0.0)
                target_penalty = float(nodes[target].get("distortion_penalty", 0.0) or 0.0)
                flow = edge_flow(
                    edge_id=str(link.get("id")),
                    source_id=source,
                    target_id=target,
                    source_effective_voltage=source_eff,
                    edge_weight=float(link.get("weight", 1.0) or 1.0),
                    relation_type=str(link.get("type") or "RELATED_TO"),
                    congestion_factor=target_penalty,
                    penalty_factor=max(0.1, 1.0 - target_penalty),
                )
                link["flow"] = {
                    "direction": flow.direction,
                    "magnitude": round(flow.magnitude, 4),
                    "efficiency": round(flow.efficiency, 4),
                    "loss": round(flow.loss, 4),
                    "blocked_factor": round(flow.blocked_factor, 4),
                }
                if flow.direction == "source_to_target":
                    output_energy[source] += flow.magnitude
                    input_energy[target] += flow.magnitude
                else:
                    output_energy[target] += flow.magnitude
                    input_energy[source] += flow.magnitude

            for node_id, node in nodes.items():
                penalty = float(node.get("distortion_penalty", 0.0) or 0.0)
                metrics = compute_node_metrics(
                    node_id=node_id,
                    input_energy=input_energy.get(node_id, 0.0),
                    output_energy=output_energy.get(node_id, 0.0),
                    distortion_score=penalty,
                )
                node["metrics"] = {
                    "input_energy": round(metrics.input_energy, 4),
                    "output_energy": round(metrics.output_energy, 4),
                    "net_energy": round(metrics.net_energy, 4),
                    "bottleneck_score": round(metrics.bottleneck_score, 4),
                    "distortion_score": round(metrics.distortion_score, 4),
                    "effective_voltage": round(float(node.get("effective_voltage", 0.0)), 4),
                }

            return {"nodes": list(nodes.values()), "links": links}

        except Exception as e:
            Log.error(f"Failed to fetch graph: {e}")
            return {"nodes": [], "links": []}

    @staticmethod
    async def get_node_details(node_id: str) -> Optional[Dict[str, Any]]:
        """
        Fetch details for a single node.
        """
        cypher = """
            MATCH (n {id: $id})
            RETURN properties(n) as props, labels(n) as labels
            LIMIT 1
        """
        try:
            results = await db_client.execute_query(cypher, {"id": node_id})
            if not results:
                return None
            
            row = results[0]
            props = row["props"]
            labels = [l for l in row.get("labels", []) if l != "Entity"]
            metadata = {}
            updates: List[Dict[str, Any]] = []
            if isinstance(props.get("metadata"), dict):
                metadata = props.get("metadata", {})
            elif isinstance(props.get("metadata_json"), str):
                try:
                    metadata = json.loads(props["metadata_json"])
                except Exception:
                    metadata = {}
            if isinstance(props.get("updates_json"), str):
                try:
                    parsed = json.loads(props.get("updates_json") or "[]")
                    if isinstance(parsed, list):
                        updates = parsed
                except Exception:
                    updates = []

            penalty = float(props.get("distortion_penalty", 0.0) or 0.0)
            keep = max(0.1, 1.0 - penalty)
            effective = float(props.get("effective_voltage", 0.0) or 0.0)
            if effective <= 0.0:
                effective = float(props.get("voltage", 0.0) or 0.0) * keep
            
            return {
                "id": node_id,
                "name": props.get("name", "Unknown"),
                "label": labels[0] if labels else "Entity",
                "properties": props,
                "metadata": metadata,
                "updates": updates,
                "created_at": str(props.get("created_at", "")) if props.get("created_at") else None,
                "updated_at": str(props.get("updated_at", "")) if props.get("updated_at") else None,
                "description": props.get("description", ""),
                "status": props.get("status", "active"),
                # System Blueprint metrics
                "voltage": props.get("voltage", 0),
                "rpm": props.get("rpm", 0),
                "stability": props.get("stability", 1.0),
                "charge": props.get("charge", 0),
                "severity": props.get("severity"),
                "distortion_penalty": round(penalty, 4),
                "effective_voltage": round(effective, 4),
                "metrics": {
                    "input_energy": 0.0,
                    "output_energy": 0.0,
                    "net_energy": 0.0,
                    "bottleneck_score": 0.0,
                    "distortion_score": round(penalty, 4),
                    "effective_voltage": round(effective, 4),
                },
                "archived": bool(props.get("archived", False)),
            }
        except Exception as e:
            Log.error(f"Failed to fetch node details: {e}")
            return None

    # ─── List View Methods ───────────────────────────────────────────────

    @staticmethod
    def _row_to_summary(props: Dict[str, Any], labels: List[str], rel_count: int) -> NodeSummary:
        """Convert a Neo4j result row into a NodeSummary."""
        filtered_labels = [l for l in labels if l != "Entity"]
        node_type = filtered_labels[0] if filtered_labels else "Entity"

        return NodeSummary(
            id=props.get("id", ""),
            type=node_type,
            name=props.get("name", "Unknown"),
            description=props.get("description"),
            voltage=float(props.get("voltage", 0)),
            rpm=float(props.get("rpm", 0)),
            stability=float(props.get("stability", 1.0)),
            penalty=float(props.get("distortion_penalty", 0)),
            status="archived" if props.get("archived") else props.get("status", "active"),
            relation_count=rel_count,
            last_activity=str(props.get("updated_at", "")) if props.get("updated_at") else None,
            created_at=str(props.get("created_at", "")) if props.get("created_at") else None,
            updated_at=str(props.get("updated_at", "")) if props.get("updated_at") else None,
        )

    @staticmethod
    async def get_node_list(params: NodeListParams) -> NodeListResponse:
        """
        Paginated, filtered, sorted node list with precomputed relation counts.
        Single Cypher query — no N+1.
        """
        where_clauses = []
        cypher_params: Dict[str, Any] = {
            "limit": params.limit,
            "offset": params.offset,
        }

        # Type filter
        if params.type:
            where_clauses.append("$type IN labels(n)")
            cypher_params["type"] = params.type

        # Status filter
        if params.status:
            if params.status == "archived":
                where_clauses.append("n.archived = true")
            else:
                where_clauses.append("(n.archived IS NULL OR n.archived = false)")
                if params.status != "active":
                    where_clauses.append("n.status = $status")
                    cypher_params["status"] = params.status

        # Voltage range
        if params.min_voltage is not None:
            where_clauses.append("coalesce(n.voltage, 0) >= $min_voltage")
            cypher_params["min_voltage"] = params.min_voltage
        if params.max_voltage is not None:
            where_clauses.append("coalesce(n.voltage, 0) <= $max_voltage")
            cypher_params["max_voltage"] = params.max_voltage

        # Full-text search on name + description
        if params.search:
            where_clauses.append(
                "(toLower(n.name) CONTAINS toLower($search) OR "
                "toLower(coalesce(n.description, '')) CONTAINS toLower($search))"
            )
            cypher_params["search"] = params.search

        where = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

        # Sort mapping — only allow safe property names
        allowed_sorts = {
            "name": "n.name",
            "voltage": "coalesce(n.voltage, 0)",
            "rpm": "coalesce(n.rpm, 0)",
            "stability": "coalesce(n.stability, 1.0)",
            "updated_at": "coalesce(n.updated_at, n.created_at)",
            "created_at": "n.created_at",
            "relation_count": "rel_count",
        }
        sort_field = allowed_sorts.get(params.sort, "coalesce(n.updated_at, n.created_at)")
        sort_dir = "DESC" if params.order == "desc" else "ASC"

        # Main query — single pass with relation count
        cypher = f"""
            MATCH (n:Entity)
            {where}
            WITH n, labels(n) AS lbls, properties(n) AS props,
                 size([(n)-[r]-(:Entity) | r]) AS rel_count
            ORDER BY {sort_field} {sort_dir}
            SKIP $offset
            LIMIT $limit
            RETURN props, lbls, rel_count
        """

        # Count query for total
        count_cypher = f"""
            MATCH (n:Entity)
            {where}
            RETURN count(n) AS total
        """

        try:
            results, count_results = await db_client.execute_query(cypher, cypher_params), None
            count_results = await db_client.execute_query(count_cypher, cypher_params)

            items = [
                GraphReader._row_to_summary(row["props"], row["lbls"], row["rel_count"])
                for row in results
            ]
            total = count_results[0]["total"] if count_results else 0

            return NodeListResponse(
                items=items,
                total=total,
                limit=params.limit,
                offset=params.offset,
            )
        except Exception as e:
            Log.error(f"Failed to fetch node list: {e}")
            return NodeListResponse(items=[], total=0, limit=params.limit, offset=params.offset)

    @staticmethod
    async def get_node_summary(node_id: str) -> Optional[NodeSummary]:
        """Fetch a single NodeSummary with relation count."""
        cypher = """
            MATCH (n:Entity {id: $id})
            WITH n, labels(n) AS lbls, properties(n) AS props,
                 size([(n)-[r]-(:Entity) | r]) AS rel_count
            RETURN props, lbls, rel_count
            LIMIT 1
        """
        try:
            results = await db_client.execute_query(cypher, {"id": node_id})
            if not results:
                return None
            row = results[0]
            return GraphReader._row_to_summary(row["props"], row["lbls"], row["rel_count"])
        except Exception as e:
            Log.error(f"Failed to fetch node summary: {e}")
            return None

    @staticmethod
    async def get_node_stats() -> NodeStatsResponse:
        """Aggregate statistics for the graph dashboard."""
        cypher = """
            MATCH (n:Entity)
            WITH n, labels(n) AS lbls
            RETURN
                count(n) AS total,
                lbls,
                coalesce(n.archived, false) AS is_archived,
                coalesce(n.voltage, 0) AS voltage
        """
        try:
            results = await db_client.execute_query(cypher)
            total = 0
            by_type: Dict[str, int] = {}
            active = 0
            archived = 0
            voltage_sum = 0.0

            for row in results:
                total += 1
                voltage_sum += float(row.get("voltage", 0))
                if row.get("is_archived"):
                    archived += 1
                else:
                    active += 1
                for label in row.get("lbls", []):
                    if label != "Entity":
                        by_type[label] = by_type.get(label, 0) + 1

            return NodeStatsResponse(
                total=total,
                by_type=by_type,
                by_status={"active": active, "archived": archived},
                avg_voltage=round(voltage_sum / total, 1) if total > 0 else 0,
                active_count=active,
                archived_count=archived,
            )
        except Exception as e:
            Log.error(f"Failed to fetch node stats: {e}")
            return NodeStatsResponse()

    @staticmethod
    async def get_today_nodes() -> Dict[str, List[NodeSummary]]:
        """
        Server-computed "attention needed" items for Today view.
        Returns sections: engines_due, unstable_anchors, active_distortions, recent_pulses
        """
        # Engines with low RPM or voltage
        engines_q = """
            MATCH (n:Entity)
            WHERE 'ENGINE' IN labels(n)
              AND (n.archived IS NULL OR n.archived = false)
              AND (coalesce(n.rpm, 0) < 30 OR coalesce(n.voltage, 0) < 40)
            WITH n, labels(n) AS lbls, properties(n) AS props,
                 size([(n)-[r]-(:Entity) | r]) AS rel_count
            RETURN props, lbls, rel_count
            ORDER BY coalesce(n.voltage, 0) ASC
            LIMIT 20
        """

        # Anchors below stability threshold
        anchors_q = """
            MATCH (n:Entity)
            WHERE 'ANCHOR' IN labels(n)
              AND (n.archived IS NULL OR n.archived = false)
              AND coalesce(n.stability, 1.0) < 0.6
            WITH n, labels(n) AS lbls, properties(n) AS props,
                 size([(n)-[r]-(:Entity) | r]) AS rel_count
            RETURN props, lbls, rel_count
            ORDER BY coalesce(n.stability, 1.0) ASC
            LIMIT 20
        """

        # Active distortions
        distortions_q = """
            MATCH (n:Entity)
            WHERE 'DISTORTION' IN labels(n)
              AND (n.archived IS NULL OR n.archived = false)
            WITH n, labels(n) AS lbls, properties(n) AS props,
                 size([(n)-[r]-(:Entity) | r]) AS rel_count
            RETURN props, lbls, rel_count
            ORDER BY coalesce(n.voltage, 0) DESC
            LIMIT 20
        """

        # Recent pulses (updated in last 24 hours)
        pulses_q = """
            MATCH (n:Entity)
            WHERE 'PULSE' IN labels(n)
              AND (n.archived IS NULL OR n.archived = false)
              AND n.updated_at IS NOT NULL
              AND datetime(n.updated_at) > datetime() - duration('P1D')
            WITH n, labels(n) AS lbls, properties(n) AS props,
                 size([(n)-[r]-(:Entity) | r]) AS rel_count
            RETURN props, lbls, rel_count
            ORDER BY n.updated_at DESC
            LIMIT 20
        """

        result: Dict[str, List[NodeSummary]] = {
            "engines_due": [],
            "unstable_anchors": [],
            "active_distortions": [],
            "recent_pulses": [],
        }

        queries = [
            ("engines_due", engines_q),
            ("unstable_anchors", anchors_q),
            ("active_distortions", distortions_q),
            ("recent_pulses", pulses_q),
        ]

        for key, query in queries:
            try:
                rows = await db_client.execute_query(query)
                result[key] = [
                    GraphReader._row_to_summary(r["props"], r["lbls"], r["rel_count"])
                    for r in rows
                ]
            except Exception as e:
                Log.warn(f"Today query failed for {key}: {e}")

        return result

graph_reader = GraphReader()
