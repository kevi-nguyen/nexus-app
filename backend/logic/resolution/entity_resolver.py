from typing import List, Optional, Dict, Any
from db.neo4j_client import db_client
from db.vector_index import VectorIndex
from config import settings
from utils.log import Log

class EntityResolver:
    @staticmethod
    async def resolve_entities(
        entity_names: List[str],
        expected_types: Optional[Dict[str, str]] = None,
        include_archived: bool = False,
    ) -> Dict[str, Any]:
        """
        Resolve a list of entity names to actual graph nodes.
        
        Returns a dict mapping:
        {
            "entity_name": {
                "status": "resolved" | "ambiguous" | "not_found",
                "node": {...} | None,
                "candidates": [...]
            }
        }
        """
        results = {}
        
        expected_types = expected_types or {}
        for name in entity_names:
            resolved = await EntityResolver._resolve_single(name, include_archived=include_archived)
            expected_type = expected_types.get(name)
            if expected_type and resolved.get("node"):
                node_label = str(resolved["node"].get("label") or "").strip().lower()
                resolved["type_compatible"] = node_label == str(expected_type).strip().lower()
            else:
                resolved["type_compatible"] = None
            results[name] = resolved
            
        return results

    @staticmethod
    async def _resolve_single(name: str, include_archived: bool = False) -> Dict[str, Any]:
        """
        Resolution Strategy:
        1. Exact Match (Case-insensitive)
        2. Fuzzy Match (Levenshtein via Neo4j or Python)
        3. Vector Search (Semantic)
        """
        Log.debug(f"Resolving entity: '{name}'")

        # 1. Exact Match
        exact_node = await VectorIndex.find_exact_node(name, include_archived=include_archived)
        if exact_node:
            Log.info(f"Exact match found for '{name}': {exact_node['name']}")
            return {"status": "resolved", "node": exact_node, "candidates": []}

        # 2. Fuzzy Match
        partial_matches = await EntityResolver._find_partial_matches(name, include_archived=include_archived)
        if len(partial_matches) == 1:
            Log.success(f"Match: '{name}' -> '{partial_matches[0]['name']}' (Partial)")
            return {"status": "resolved", "node": partial_matches[0], "candidates": []}
        elif len(partial_matches) > 1:
            Log.info(f"Ambiguity: Found {len(partial_matches)} matches for '{name}'")
            return {"status": "ambiguous", "node": None, "candidates": partial_matches}

        # 3. Vector Search
        vector_candidates = await VectorIndex.search_similar_nodes(
            name, 
            limit=3, 
            min_score=settings.SIMILARITY_FUZZY_THRESHOLD,
            include_archived=include_archived,
        )
        
        if len(vector_candidates) == 1:
             match = vector_candidates[0]
             if match['score'] > settings.SIMILARITY_STRICT_THRESHOLD:
                Log.success(f"Match: '{name}' -> '{match['name']}' ({match['score']:.2f})")
                return {"status": "resolved", "node": match, "candidates": []}
             else:
                Log.info(f"Weak Match: '{name}' ({match['score']:.2f})")
                return {"status": "ambiguous", "node": None, "candidates": [match]}
        
        elif len(vector_candidates) > 1:
            Log.info(f"Ambiguity: {len(vector_candidates)} semantic matches for '{name}'")
            return {"status": "ambiguous", "node": None, "candidates": vector_candidates}

        # 4. Not Found
        Log.warn(f"Not Found: '{name}'")
        return {"status": "not_found", "node": None, "candidates": []}

    @staticmethod
    async def _find_partial_matches(name: str, include_archived: bool = False) -> List[Dict[str, Any]]:
        """
        Find nodes where name contains the search string.
        """
        cypher = """
            MATCH (n:Entity)
            WHERE toLower(n.name) CONTAINS toLower($name)
              AND ($include_archived = true OR coalesce(n.archived, false) = false)
            RETURN n.id as id, n.name as name, labels(n) as labels, n.description as description
            LIMIT 5
        """
        results = await db_client.execute_query(
            cypher,
            {"name": name, "include_archived": include_archived},
        )
        normalized = []
        for r in results:
            labels = [l for l in r.get("labels", []) if l != "Entity"]
            normalized.append({
                "id": r["id"],
                "name": r["name"],
                "label": labels[0] if labels else "Entity",
                "description": r.get("description", "")
            })
        return normalized

entity_resolver = EntityResolver()
