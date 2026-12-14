import time
from sentence_transformers import SentenceTransformer
from typing import List, Dict, Any, Optional, Tuple
from functools import lru_cache
from config import settings
from db.neo4j_client import db_client
from utils.log import Log

# Lazy-load embedding model
_model = None

def get_embedding_model() -> SentenceTransformer:
    global _model
    if _model is None:
        Log.info(f"Loading embedding model '{settings.EMBEDDING_MODEL}'...")
        _model = SentenceTransformer(settings.EMBEDDING_MODEL)
        Log.success("Embedding model loaded.")
    return _model

@lru_cache(maxsize=1024)
def get_embedding(text: str) -> Tuple[float, ...]:
    """Generate 384-dim embedding, cached."""
    model = get_embedding_model()
    return tuple(model.encode(text, show_progress_bar=False).tolist())

class VectorIndex:
    """Handles semantic search operations using Neo4j vector indexes."""
    
    @staticmethod
    async def search_similar_nodes(
        query: str, 
        limit: int = 5, 
        min_score: float = 0.5,
        include_archived: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        Search for nodes semantically similar to the query string.
        """
        Log.info(
            f"[rag] vector_search start query_len={len(query)} "
            f"limit={limit} min_score={min_score}"
        )
        start = time.monotonic()
        embedding = get_embedding(query)
        
        cypher = """
            CALL db.index.vector.queryNodes('concept_embeddings', $limit, $embedding)
            YIELD node, score
            WHERE score >= $min_score
              AND ($include_archived = true OR coalesce(node.archived, false) = false)
            RETURN 
                node.id as id, 
                node.name as name, 
                labels(node) as labels, 
                node.description as description,
                score
            ORDER BY score DESC
        """
        
        try:
            results = await db_client.execute_query(
                cypher, 
                {
                    "embedding": embedding,
                    "limit": limit,
                    "min_score": min_score,
                    "include_archived": include_archived,
                }
            )
            
            # Normalize results
            normalized = []
            for r in results:
                # Handle APOC list returns if any
                r_id = r.get("id")
                if isinstance(r_id, list): r_id = r_id[0] if r_id else ""
                
                labels = [l for l in r.get("labels", []) if l != "Entity"]
                label = labels[0] if labels else "Entity"
                
                normalized.append({
                    "id": r_id,
                    "name": r.get("name"),
                    "label": label,
                    "description": r.get("description", ""),
                    "score": r.get("score")
                })
            
            latency_ms = int((time.monotonic() - start) * 1000)
            Log.info(
                f"[rag] vector_search end latency_ms={latency_ms} "
                f"results={len(results)} normalized={len(normalized)}"
            )
            return normalized
            
        except Exception as e:
            Log.warn(f"Vector search failed (index might be missing): {e}")
            return []

    @staticmethod
    async def find_exact_node(name: str, include_archived: bool = False) -> Optional[Dict[str, Any]]:
        """
        Find a node by exact name (case-insensitive).
        """
        cypher = """
            MATCH (n:Entity)
            WHERE toLower(n.name) = toLower($name)
              AND ($include_archived = true OR coalesce(n.archived, false) = false)
            RETURN n.id as id, n.name as name, labels(n) as labels, n.description as description
            LIMIT 1
        """
        results = await db_client.execute_query(
            cypher,
            {"name": name, "include_archived": include_archived},
        )
        if results:
            r = results[0]
            labels = [l for l in r.get("labels", []) if l != "Entity"]
            return {
                "id": r["id"],
                "name": r["name"],
                "label": labels[0] if labels else "Entity",
                "description": r.get("description", "")
            }
        return None
