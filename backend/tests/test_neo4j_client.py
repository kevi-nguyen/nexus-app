"""Tests for db.neo4j_client — connection and transaction API surface."""
import unittest
from unittest.mock import AsyncMock, MagicMock, patch


class TestNeo4jClientInit(unittest.TestCase):
    """Verify client initialization and connection behavior."""

    def test_initial_state(self):
        """Client starts with no driver."""
        from db.neo4j_client import Neo4jClient
        client = Neo4jClient()
        self.assertIsNone(client.driver)

    @patch("db.neo4j_client.AsyncGraphDatabase")
    def test_connect_creates_driver(self, mock_agd):
        """connect() creates a driver via AsyncGraphDatabase."""
        from db.neo4j_client import Neo4jClient
        mock_agd.driver.return_value = MagicMock()
        client = Neo4jClient()
        client.connect()
        self.assertIsNotNone(client.driver)
        mock_agd.driver.assert_called_once()


class TestNeo4jClientMethods(unittest.IsolatedAsyncioTestCase):
    """Verify the transaction API surface with mocked sessions."""

    async def asyncSetUp(self):
        from db.neo4j_client import Neo4jClient
        self.client = Neo4jClient()

        # Mock the driver and session
        self.mock_session = AsyncMock()
        self.mock_driver = MagicMock()
        self.mock_driver.session.return_value.__aenter__ = AsyncMock(return_value=self.mock_session)
        self.mock_driver.session.return_value.__aexit__ = AsyncMock(return_value=False)
        self.client.driver = self.mock_driver

    async def test_execute_query_calls_session_run(self):
        """execute_query uses auto-commit via session.run."""
        mock_result = AsyncMock()
        mock_result.__aiter__ = lambda self: self
        mock_result.__anext__ = AsyncMock(side_effect=StopAsyncIteration)
        self.mock_session.run.return_value = mock_result

        result = await self.client.execute_query("RETURN 1", {})
        self.mock_session.run.assert_called_once_with("RETURN 1", {})
        self.assertEqual(result, [])

    async def test_execute_write_uses_execute_write(self):
        """execute_write uses session.execute_write for explicit transactions."""
        self.mock_session.execute_write.return_value = [{"n": 1}]

        result = await self.client.execute_write("CREATE (n) RETURN n", {})
        self.mock_session.execute_write.assert_called_once()
        self.assertEqual(result, [{"n": 1}])

    async def test_execute_read_uses_execute_read(self):
        """execute_read uses session.execute_read for routing to read replicas."""
        self.mock_session.execute_read.return_value = [{"n": 1}]

        result = await self.client.execute_read("MATCH (n) RETURN n", {})
        self.mock_session.execute_read.assert_called_once()
        self.assertEqual(result, [{"n": 1}])

    async def test_execute_write_batch_atomic(self):
        """execute_write_batch runs all operations in a single transaction."""
        self.mock_session.execute_write.return_value = [[{"a": 1}], [{"b": 2}]]

        ops = [
            {"query": "CREATE (a) RETURN a", "parameters": {}},
            {"query": "CREATE (b) RETURN b", "parameters": {}},
        ]
        result = await self.client.execute_write_batch(ops)
        self.mock_session.execute_write.assert_called_once()
        self.assertEqual(result, [[{"a": 1}], [{"b": 2}]])

    async def test_close_closes_driver(self):
        """close() calls driver.close()."""
        self.mock_driver.close = AsyncMock()
        await self.client.close()
        self.mock_driver.close.assert_called_once()

    async def test_close_when_no_driver(self):
        """close() is safe to call when no driver exists."""
        self.client.driver = None
        await self.client.close()  # Should not raise


if __name__ == "__main__":
    unittest.main()
