from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    # Neo4j
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = ""

    # Models
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"

    # LLM Services
    OLLAMA_HOST: str = "http://ollama:11434"
    GROQ_API_KEY: str = "MISSING_KEY"
    GROQ_MODEL: str = "llama3-70b-8192"
    LOCAL_MODEL: str = "llama3.2:latest"

    # Resolver Thresholds
    SIMILARITY_STRICT_THRESHOLD: float = 0.96
    SIMILARITY_FUZZY_THRESHOLD: float = 0.91
    CONTEXT_MISMATCH_THRESHOLD: float = 0.4
    VECTOR_SEARCH_LIMIT: int = 5
    VECTOR_SEARCH_MIN_SCORE: float = 0.5

    # Debug
    LLM_DEBUG: bool = True

    CONTEXT_PRIMING_TOPK: int = 3
    POLICY_MODE: str = "conservative"

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }


settings = Settings()
