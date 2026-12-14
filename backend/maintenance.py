"""
Maintenance utilities for Nexus knowledge graph.

This module provides tools for graph refactoring, including:
- Merging duplicate nodes while preserving all history
- Finding potential duplicates
- Bulk cleanup operations

These utilities will be used by:
1. A future "Gardener" agent for automated cleanup
2. Manual UI for node merging
3. CLI for debugging and maintenance

Usage:
    python maintenance.py merge <primary_id> <secondary_id>
    python maintenance.py duplicates [threshold]
    python maintenance.py list
    
Note: Requires APOC plugin to be enabled in Neo4j.
"""

from neo4j import GraphDatabase
import os
import sys
import json

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "")


def get_driver():
    """Create Neo4j driver instance."""
    return GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))


def merge_nodes(primary_id: str, secondary_id: str) -> dict:
    """
    Merge secondary node into primary node using APOC.
    
    This preserves:
    - All relationships (moved to primary)
    - All properties (combined)
    - History arrays (concatenated)
    
    Args:
        primary_id: ID of the node to keep
        secondary_id: ID of the node to merge into primary
        
    Returns:
        dict with merge result
    """
    driver = get_driver()
    
    try:
        with driver.session() as session:
            # First, manually combine the history/updates arrays
            result = session.run("""
                MATCH (p:Entity {id: $primary_id})
                MATCH (s:Entity {id: $secondary_id})
                
                // Get current updates
                WITH p, s,
                     coalesce(p.updates_json, '[]') as p_updates,
                     coalesce(s.updates_json, '[]') as s_updates
                
                // Use APOC to merge nodes. 
                // We discard the 'id' from the secondary node to avoid list creation.
                CALL apoc.refactor.mergeNodes([p, s], {
                    properties: {id: 'discard', updates_json: 'discard', '*': 'overwrite'},
                    mergeRels: true
                })
                YIELD node
                
                // Manually merge the JSON history arrays
                WITH node, p_updates, s_updates
                SET node.updates_json = apoc.convert.toJson(
                    apoc.convert.fromJsonList(p_updates) + apoc.convert.fromJsonList(s_updates)
                )
                
                RETURN node.id as id, node.name as name
            """, primary_id=primary_id, secondary_id=secondary_id)
            
            record = result.single()
            if record:
                print(f"✅ Successfully merged '{secondary_id}' into '{primary_id}'")
                return {"success": True, "merged_into": record["id"], "name": record["name"]}
            else:
                print(f"❌ Merge failed - nodes may not exist")
                return {"success": False, "error": "Nodes not found"}
                
    except Exception as e:
        print(f"❌ Merge error: {e}")
        return {"success": False, "error": str(e)}
    finally:
        driver.close()


def find_potential_duplicates(threshold: float = 0.85) -> list[dict]:
    """
    Find nodes that might be duplicates based on embedding similarity.
    
    Uses cosine similarity between node embeddings to identify
    candidates for merging.
    
    Args:
        threshold: Minimum similarity score (0-1) to consider as duplicate
        
    Returns:
        List of potential duplicate pairs for review
    """
    driver = get_driver()
    
    try:
        with driver.session() as session:
            # Use GDS if available, otherwise skip
            result = session.run("""
                MATCH (n1:Entity), (n2:Entity)
                WHERE n1.embedding IS NOT NULL 
                  AND n2.embedding IS NOT NULL
                  AND id(n1) < id(n2)
                WITH n1, n2, 
                     reduce(dot = 0.0, i IN range(0, size(n1.embedding)-1) | 
                         dot + n1.embedding[i] * n2.embedding[i]) /
                     (sqrt(reduce(l1 = 0.0, i IN range(0, size(n1.embedding)-1) | 
                         l1 + n1.embedding[i] * n1.embedding[i])) *
                      sqrt(reduce(l2 = 0.0, i IN range(0, size(n2.embedding)-1) | 
                         l2 + n2.embedding[i] * n2.embedding[i]))) as similarity
                WHERE similarity > $threshold
                RETURN n1.id as id1, n1.name as name1,
                       n2.id as id2, n2.name as name2,
                       similarity
                ORDER BY similarity DESC
                LIMIT 20
            """, threshold=threshold)
            
            duplicates = []
            for record in result:
                duplicates.append({
                    "node1": {"id": record["id1"], "name": record["name1"]},
                    "node2": {"id": record["id2"], "name": record["name2"]},
                    "similarity": record["similarity"]
                })
            
            return duplicates
            
    except Exception as e:
        print(f"Error finding duplicates: {e}")
        return []
    finally:
        driver.close()


def list_all_nodes() -> list[dict]:
    """
    List all nodes for debugging.
    
    Shows node ID, name, labels, and whether it has an embedding.
    """
    driver = get_driver()
    
    try:
        with driver.session() as session:
            result = session.run("""
                MATCH (n:Entity)
                RETURN n.id as id, n.name as name, 
                       [l IN labels(n) WHERE l <> 'Entity'] as labels,
                       n.embedding IS NOT NULL as has_embedding,
                       n.created_at as created_at
                ORDER BY n.name
            """)
            
            return [dict(r) for r in result]
            
    finally:
        driver.close()


def backfill_embeddings() -> int:
    """
    Generate embeddings for nodes that don't have them.
    
    Useful for migrating existing data to use vector search.
    
    Returns:
        Number of nodes updated
    """
    try:
        from resolver import get_embedding
    except ImportError:
        print("❌ Resolver not available. Run from backend directory.")
        return 0
    
    driver = get_driver()
    count = 0
    
    try:
        with driver.session() as session:
            # Find nodes without embeddings
            result = session.run("""
                MATCH (n:Entity)
                WHERE n.embedding IS NULL AND n.name IS NOT NULL
                RETURN n.id as id, n.name as name
            """)
            
            nodes = list(result)
            print(f"Found {len(nodes)} nodes without embeddings")
            
            for record in nodes:
                node_id = record["id"]
                name = record["name"]
                
                try:
                    embedding = get_embedding(name)
                    session.run(
                        "MATCH (n:Entity {id: $id}) SET n.embedding = $embedding",
                        id=node_id, embedding=embedding
                    )
                    count += 1
                    print(f"  ✅ {name}")
                except Exception as e:
                    print(f"  ❌ {name}: {e}")
                    
    finally:
        driver.close()
    
    print(f"\nBackfilled {count} nodes with embeddings")
    return count


def normalize_metadata() -> int:
    """
    One-time metadata normalization:
    - move stringified metadata into metadata_json
    - ensure archived flag exists
    """
    driver = get_driver()
    updated = 0

    try:
        with driver.session() as session:
            result = session.run(
                """
                MATCH (n:Entity)
                RETURN n.id as id, n.metadata as metadata, n.metadata_json as metadata_json,
                       n.archived as archived, labels(n) as labels
                """
            )
            records = list(result)

            for row in records:
                node_id = row["id"]
                metadata_json = row.get("metadata_json")
                metadata_raw = row.get("metadata")
                archived = row.get("archived")
                labels = row.get("labels") or []

                normalized_meta = {}
                if isinstance(metadata_json, str) and metadata_json.strip():
                    try:
                        normalized_meta = json.loads(metadata_json)
                    except Exception:
                        normalized_meta = {}
                elif isinstance(metadata_raw, str) and metadata_raw.strip():
                    try:
                        normalized_meta = json.loads(metadata_raw)
                    except Exception:
                        normalized_meta = {"legacy_metadata": metadata_raw}
                elif isinstance(metadata_raw, dict):
                    normalized_meta = metadata_raw

                is_archive = "ARCHIVE" in labels
                archived_value = bool(archived) if archived is not None else is_archive

                session.run(
                    """
                    MATCH (n:Entity {id: $id})
                    SET n.metadata_json = $metadata_json,
                        n.archived = $archived
                    """,
                    id=node_id,
                    metadata_json=json.dumps(normalized_meta),
                    archived=archived_value,
                )
                updated += 1

        print(f"✅ Normalized metadata on {updated} nodes")
        return updated
    finally:
        driver.close()


# CLI interface
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("""
Nexus Graph Maintenance CLI

Usage:
    python maintenance.py merge <primary_id> <secondary_id>
        Merge secondary node into primary, preserving all data
        
    python maintenance.py duplicates [threshold]
        Find potential duplicate nodes (default threshold: 0.85)
        
    python maintenance.py list
        List all nodes in the graph
        
    python maintenance.py backfill
        Generate embeddings for nodes that don't have them

    python maintenance.py normalize
        Normalize metadata_json and archived flags
        """)
        sys.exit(1)
    
    command = sys.argv[1]
    
    if command == "merge" and len(sys.argv) == 4:
        merge_nodes(sys.argv[2], sys.argv[3])
        
    elif command == "duplicates":
        threshold = float(sys.argv[2]) if len(sys.argv) > 2 else 0.85
        dupes = find_potential_duplicates(threshold)
        if dupes:
            print(f"\nFound {len(dupes)} potential duplicate pairs:\n")
            for d in dupes:
                print(f"  {d['node1']['name']} ↔ {d['node2']['name']} ({d['similarity']:.2%})")
                print(f"    IDs: {d['node1']['id']} / {d['node2']['id']}")
        else:
            print("\nNo potential duplicates found above threshold.")
            
    elif command == "list":
        nodes = list_all_nodes()
        print(f"\n{len(nodes)} nodes in graph:\n")
        for n in nodes:
            emoji = "🔢" if n["has_embedding"] else "⚠️ "
            labels_str = ", ".join(n["labels"]) if n["labels"] else "Entity"
            print(f"  {emoji} [{n['id']}] {n['name']} ({labels_str})")
            
    elif command == "backfill":
        backfill_embeddings()

    elif command == "normalize":
        normalize_metadata()
            
    else:
        print(f"Unknown command: {command}")
        print("Use: merge, duplicates, list, backfill, or normalize")
