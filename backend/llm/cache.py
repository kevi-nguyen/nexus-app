
import sqlite3
import hashlib
import json
import time
import os
from pathlib import Path
from typing import Optional, Any, Dict

from utils.log import Log

class LLMCache:
    """Simple SQLite-based cache for LLM responses."""
    
    def __init__(self, db_path: str = "llm_cache.db", ttl_seconds: int = 86400 * 7):
        """
        Initialize the cache.
        
        Args:
            db_path: Path to the SQLite database file.
            ttl_seconds: Time to live for cache entries in seconds (default: 7 days).
        """
        self.db_path = db_path
        self.ttl_seconds = ttl_seconds
        self._init_db()

    def _init_db(self):
        """Initialize the database table."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS cache (
                        hash TEXT PRIMARY KEY,
                        response TEXT,
                        created_at REAL,
                        expires_at REAL
                    )
                """)
                # Create index on expiration for cleanup
                conn.execute("CREATE INDEX IF NOT EXISTS idx_expires_at ON cache(expires_at)")
                conn.commit()
        except Exception as e:
            Log.error(f"Failed to initialize LLM cache: {e}")

    def _compute_hash(self, task: str, prompt: str, **kwargs) -> str:
        """Compute SHA256 hash of the request parameters."""
        # Sort kwargs to ensure deterministic hashing
        kwargs_str = json.dumps(kwargs, sort_keys=True)
        content = f"{task}:{prompt}:{kwargs_str}"
        return hashlib.sha256(content.encode("utf-8")).hexdigest()

    def get(self, task: str, prompt: str, **kwargs) -> Optional[Dict[str, Any]]:
        """Retrieve a response from the cache if it exists and hasn't expired."""
        request_hash = self._compute_hash(task, prompt, **kwargs)
        now = time.time()
        
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(
                    "SELECT response, expires_at FROM cache WHERE hash = ?", 
                    (request_hash,)
                )
                row = cursor.fetchone()
                
                if row:
                    response_json, expires_at = row
                    
                    if now > expires_at:
                        # Expired entry
                        self.delete(request_hash)
                        return None
                    
                    Log.debug(f"Cache HIT for task '{task}'")
                    return json.loads(response_json)
        except Exception as e:
            Log.warn(f"Cache read error: {e}")
            
        return None

    def set(self, task: str, prompt: str, response: Any, **kwargs):
        """Store a response in the cache."""
        request_hash = self._compute_hash(task, prompt, **kwargs)
        now = time.time()
        expires_at = now + self.ttl_seconds
        
        # Serialize response (handle Pydantic models if necessary, though simplistic approach here assumes dict/str)
        # Note: The router should pass serializable data here (e.g. model_dump() if pydantic)
        if hasattr(response, "model_dump_json"):
             response_data = response.model_dump_json()
        elif hasattr(response, "json") and callable(response.json):
             response_data = response.json()
        else:
             try:
                 response_data = json.dumps(response)
             except TypeError:
                 Log.warn("Could not serialize response for caching")
                 return

        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO cache (hash, response, created_at, expires_at) VALUES (?, ?, ?, ?)",
                    (request_hash, response_data, now, expires_at)
                )
                conn.commit()
        except Exception as e:
            Log.warn(f"Cache write error: {e}")

    def delete(self, request_hash: str):
        """Delete an entry by hash."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("DELETE FROM cache WHERE hash = ?", (request_hash,))
                conn.commit()
        except Exception as e:
            Log.warn(f"Cache delete error: {e}")

    def clear(self):
        """Clear the entire cache."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("DELETE FROM cache")
                conn.commit()
        except Exception as e:
            Log.error(f"Failed to clear cache: {e}")

    def cleanup(self):
        """Remove expired entries."""
        now = time.time()
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("DELETE FROM cache WHERE expires_at < ?", (now,))
                conn.commit()
        except Exception as e:
            Log.error(f"Cache cleanup error: {e}")

# Global instance
# We can use an environment variable to set the path if needed
DB_PATH = os.getenv("LLM_CACHE_PATH", "llm_cache.db")
cache = LLMCache(db_path=DB_PATH)
