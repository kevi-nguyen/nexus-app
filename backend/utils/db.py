from neo4j import AsyncGraphDatabase
import re
from config import settings

# Neo4j Async Connection
driver = AsyncGraphDatabase.driver(
    settings.NEO4J_URI, 
    auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD)
)


def slugify(text: str) -> str:
    """Generate a URL-safe slug from text (e.g. 'Travel Asia' -> 'travel-asia')."""
    text = text.lower().strip()
    text = re.sub(r'[^\w\s-]', '', text)
    text = re.sub(r'[\s_]+', '-', text)
    return text[:50]
