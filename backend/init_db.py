from neo4j import AsyncGraphDatabase
import asyncio
import time
from config import settings
from utils.log import Log

async def init_db():
    driver = AsyncGraphDatabase.driver(
        settings.NEO4J_URI, 
        auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD)
    )
    
    # Wait for Neo4j to be ready
    retries = 10
    while retries > 0:
        try:
            await driver.verify_connectivity()
            break
        except Exception:
            Log.info(f"Waiting for Neo4j... ({retries} retries left)")
            await asyncio.sleep(5)
            retries -= 1
            
    async with driver.session() as session:
        # Create constraint for Node ID
        await session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (n:Entity) REQUIRE n.id IS UNIQUE")
        await session.run("CREATE INDEX IF NOT EXISTS FOR (n:Entity) ON (n.name)")
        await session.run("CREATE INDEX IF NOT EXISTS FOR (n:Entity) ON (n.voltage)")
        await session.run("CREATE INDEX IF NOT EXISTS FOR (n:Entity) ON (n.status)")
        await session.run("CREATE INDEX IF NOT EXISTS FOR (n:Entity) ON (n.updated_at)")

        # User node constraints
        await session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (u:User) REQUIRE u.user_id IS UNIQUE")
        await session.run("CREATE INDEX IF NOT EXISTS FOR (u:User) ON (u.username)")

        # Vector Index for semantic deduplication and GraphRAG
        # 384 dimensions matches all-MiniLM-L6-v2 output
        try:
            await session.run("""
                CREATE VECTOR INDEX concept_embeddings IF NOT EXISTS
                FOR (n:Entity) ON n.embedding
                OPTIONS {indexConfig: {
                    `vector.dimensions`: 384,
                    `vector.similarity_function`: 'cosine'
                }}
            """)
            Log.info("Vector index 'concept_embeddings' created.")
        except Exception as e:
            # Index might already exist or Neo4j version doesn't support it
            Log.info(f"Vector index creation note: {e}")
        
        Log.success("Neo4j constraints and indexes created.")
    
    await driver.close()

if __name__ == "__main__":
    asyncio.run(init_db())
