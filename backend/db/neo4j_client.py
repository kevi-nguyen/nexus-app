"""Neo4j async client with transaction support."""
from neo4j import AsyncGraphDatabase
from typing import Any, Callable, Dict, List, Optional
from config import settings
from utils.log import Log


class Neo4jClient:
    def __init__(self):
        self.driver = None

    def connect(self):
        if not self.driver:
            try:
                self.driver = AsyncGraphDatabase.driver(
                    settings.NEO4J_URI,
                    auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
                )
                Log.success("Connected to Neo4j")
            except Exception as e:
                Log.error(f"Failed to connect to Neo4j: {e}")
                raise e

    async def close(self):
        if self.driver:
            await self.driver.close()
            Log.info("Neo4j driver closed")

    async def execute_query(
        self, query: str, parameters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Execute a Cypher query in auto-commit mode (read or simple write)."""
        if not self.driver:
            self.connect()

        try:
            async with self.driver.session() as session:
                result = await session.run(query, parameters or {})
                records = [record.data() async for record in result]
                return records
        except Exception as e:
            Log.error(f"Query execution failed: {e}")
            raise e

    async def execute_write(
        self, query: str, parameters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Execute a single write query inside an explicit transaction.

        Uses execute_write to ensure proper transaction semantics with
        automatic retry on transient errors (deadlocks, leader switches).
        """
        if not self.driver:
            self.connect()

        async def _work(tx):
            result = await tx.run(query, parameters or {})
            return [record.data() async for record in result]

        try:
            async with self.driver.session() as session:
                return await session.execute_write(_work)
        except Exception as e:
            Log.error(f"Write transaction failed: {e}")
            raise e

    async def execute_read(
        self, query: str, parameters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Execute a read query inside an explicit read transaction.

        Uses execute_read for routing to read replicas in a cluster.
        """
        if not self.driver:
            self.connect()

        async def _work(tx):
            result = await tx.run(query, parameters or {})
            return [record.data() async for record in result]

        try:
            async with self.driver.session() as session:
                return await session.execute_read(_work)
        except Exception as e:
            Log.error(f"Read transaction failed: {e}")
            raise e

    async def execute_write_batch(
        self,
        operations: List[Dict[str, Any]],
    ) -> List[List[Dict[str, Any]]]:
        """Execute multiple write queries atomically in a single transaction.

        Each operation should be a dict with 'query' and optional 'parameters' keys.
        If any operation fails, the entire transaction is rolled back.
        """
        if not self.driver:
            self.connect()

        async def _work(tx):
            results = []
            for op in operations:
                query = op["query"]
                params = op.get("parameters", {})
                result = await tx.run(query, params)
                records = [record.data() async for record in result]
                results.append(records)
            return results

        try:
            async with self.driver.session() as session:
                return await session.execute_write(_work)
        except Exception as e:
            Log.error(f"Batch write transaction failed: {e}")
            raise e

    async def check_connectivity(self):
        try:
            await self.execute_query("RETURN 1")
            return True
        except Exception:
            return False


# Global instance
db_client = Neo4jClient()
