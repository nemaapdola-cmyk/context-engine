"""Configuration management for Context Engine."""

from pathlib import Path
from typing import List, Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with environment variable support."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Application
    app_name: str = "Context Engine"
    app_version: str = "0.1.0"
    debug: bool = False

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_workers: int = 4

    # Qdrant Vector Database
    qdrant_url: str = Field(default="http://localhost:6333", validation_alias="qdrant_url")
    qdrant_api_key: Optional[str] = None
    qdrant_timeout: int = 30
    qdrant_prefer_grpc: bool = False

    # Neo4j Graph Database
    neo4j_uri: str = Field(default="bolt://localhost:7687", validation_alias="neo4j_uri")
    neo4j_user: str = Field(default="neo4j", validation_alias="neo4j_user")
    neo4j_password: str = Field(default="password123", validation_alias="neo4j_password")
    neo4j_database: str = "neo4j"

    # Redis
    redis_url: str = Field(default="redis://localhost:6379/0", validation_alias="redis_url")
    redis_max_connections: int = 50

    # Celery
    celery_broker_url: str = Field(default="redis://localhost:6379/0")
    celery_result_backend: str = Field(default="redis://localhost:6379/1")
    celery_task_serializer: str = "json"
    celery_result_serializer: str = "json"
    celery_accept_content: List[str] = ["json"]
    celery_timezone: str = "UTC"
    celery_worker_concurrency: int = 4

    # Embeddings
    embedding_model: str = "microsoft/codebert-base"
    embedding_dimension: int = 768
    embedding_batch_size: int = 32
    embedding_device: str = "cpu"  # or "cuda" for GPU

    # Chunking Strategy
    chunk_min_size: int = 100  # Minimum characters
    chunk_max_size: int = 2000  # Maximum characters
    chunk_overlap: int = 200  # Overlap between chunks

    # Indexing
    index_batch_size: int = 100
    index_max_workers: int = 8
    incremental_update_enabled: bool = True

    # Retrieval
    retrieval_top_k: int = 10
    retrieval_min_score: float = 0.5
    retrieval_max_context_tokens: int = 8000

    # Language Support (initially supported languages)
    supported_languages: List[str] = [
        "python",
        "javascript",
        "typescript",
        "java",
        "go",
        "rust",
        "dart",
        "cpp",
        "c",
        "csharp",
        "ruby",
        "php",
        "swift",
        "kotlin",
        "scala",
        "r",
        "sql",
        "html",
        "css",
        "json",
        "yaml",
    ]

    # File Processing
    max_file_size_mb: int = 10
    ignored_directories: List[str] = [
        ".git",
        ".hg",
        ".svn",
        "node_modules",
        "__pycache__",
        "venv",
        "env",
        ".venv",
        "dist",
        "build",
        ".pytest_cache",
        ".mypy_cache",
        ".tox",
        "coverage",
        ".coverage",
    ]
    ignored_extensions: List[str] = [
        ".pyc",
        ".pyo",
        ".pyd",
        ".so",
        ".dll",
        ".dylib",
        ".o",
        ".a",
        ".exe",
        ".bin",
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".svg",
        ".ico",
        ".mp4",
        ".mp3",
        ".pdf",
        ".zip",
        ".tar",
        ".gz",
    ]

    # Caching
    cache_enabled: bool = True
    cache_ttl_seconds: int = 3600  # 1 hour
    cache_max_size: int = 10000  # Maximum cached items

    # Logging
    log_level: str = "INFO"
    log_format: str = "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>"

    # Monitoring
    prometheus_enabled: bool = True
    prometheus_port: int = 9090

    # Performance
    max_concurrent_requests: int = 100
    request_timeout_seconds: int = 300


# Global settings instance
settings = Settings()


def get_settings() -> Settings:
    """Get application settings instance."""
    return settings
