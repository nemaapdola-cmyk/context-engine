"""Pydantic models for API requests and responses."""

from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class IndexRequest(BaseModel):
    """Request to index a repository."""

    repo_path: str = Field(..., description="Path to repository")
    languages: Optional[List[str]] = Field(None, description="Languages to index")
    incremental: bool = Field(False, description="Incremental indexing")


class IndexResponse(BaseModel):
    """Response from indexing operation."""

    repo_id: str = Field(..., description="Repository ID")
    files_indexed: int = Field(..., description="Number of files indexed")
    symbols_extracted: int = Field(..., description="Number of symbols extracted")
    status: str = Field(..., description="Indexing status")


class QueryRequest(BaseModel):
    """Request to query code context."""

    query: str = Field(..., description="Natural language query")
    repo_id: Optional[str] = Field(None, description="Repository ID to filter")
    limit: int = Field(10, description="Maximum results", ge=1, le=100)
    include_dependencies: bool = Field(True, description="Include dependencies")


class CodeContextItem(BaseModel):
    """Single code context item."""

    file_path: str
    code: str
    language: str
    symbol_name: Optional[str] = None
    symbol_kind: Optional[str] = None
    score: float
    start_line: int
    end_line: int
    metadata: Dict[str, Any] = {}


class QueryResponse(BaseModel):
    """Response from query operation."""

    query: str
    contexts: List[CodeContextItem]
    total_tokens: int
    total_files: int
    languages_used: List[str]
    formatted_context: str = Field(..., description="Formatted context for LLM")


class RepositoryStats(BaseModel):
    """Repository statistics."""

    repo_id: str
    total_files: int
    total_symbols: int
    languages: Dict[str, int]
    indexed_at: str


class HealthCheck(BaseModel):
    """Health check response."""

    status: str
    version: str
    components: Dict[str, str]
