"""FastAPI application for Context Engine."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src import __version__
from src.api.models import (
    CodeContextItem,
    HealthCheck,
    IndexRequest,
    IndexResponse,
    QueryRequest,
    QueryResponse,
)
from src.core.engine import ContextEngine
from src.core.logger import get_logger

logger = get_logger()

# Global engine instance
engine: ContextEngine = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    global engine

    # Startup
    logger.info("Starting Context Engine API")
    engine = ContextEngine()
    yield

    # Shutdown
    logger.info("Shutting down Context Engine API")
    if engine:
        engine.close()


# Create FastAPI app
app = FastAPI(
    title="Context Engine API",
    description="Advanced Code Understanding and Retrieval System",
    version=__version__,
    lifespan=lifespan,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", response_model=Dict[str, str])
async def root():
    """Root endpoint."""
    return {
        "message": "Context Engine API",
        "version": __version__,
        "docs": "/docs",
    }


@app.get("/health", response_model=HealthCheck)
async def health_check():
    """Health check endpoint."""
    try:
        # Check vector store
        vector_info = engine.vector_store.get_collection_info()
        vector_status = "healthy" if vector_info else "unhealthy"

        return HealthCheck(
            status="healthy",
            version=__version__,
            components={
                "vector_store": vector_status,
                "graph_store": "healthy",
                "embedder": "healthy",
            },
        )
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Service unhealthy: {str(e)}",
        )


@app.post("/index", response_model=IndexResponse)
async def index_repository(request: IndexRequest):
    """
    Index a repository.

    This endpoint indexes all code files in the repository,
    extracting symbols, building dependency graphs, and creating embeddings.
    """
    try:
        logger.info(f"Indexing request for: {request.repo_path}")

        repo_path = Path(request.repo_path)

        if not repo_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Repository not found: {request.repo_path}",
            )

        # Index repository
        repo_id = await engine.index_repository(
            repo_path=repo_path,
            languages=request.languages,
            incremental=request.incremental,
        )

        # Get stats
        vector_info = engine.vector_store.get_collection_info()

        return IndexResponse(
            repo_id=repo_id,
            files_indexed=vector_info.get("points_count", 0),
            symbols_extracted=vector_info.get("points_count", 0),
            status="completed",
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Indexing error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Indexing failed: {str(e)}",
        )


@app.post("/query", response_model=QueryResponse)
async def query_code(request: QueryRequest):
    """
    Query for relevant code context.

    This endpoint performs semantic search across the indexed codebase
    and returns the most relevant code snippets.
    """
    try:
        logger.info(f"Query request: {request.query}")

        # Execute query
        context = await engine.query(
            query=request.query,
            repo_id=request.repo_id,
            limit=request.limit,
            include_dependencies=request.include_dependencies,
        )

        # Format response
        context_items = [
            CodeContextItem(
                file_path=str(ctx.file_path),
                code=ctx.code,
                language=ctx.language,
                symbol_name=ctx.symbol_name,
                symbol_kind=ctx.symbol_kind,
                score=ctx.score,
                start_line=ctx.start_line,
                end_line=ctx.end_line,
                metadata=ctx.metadata,
            )
            for ctx in context.contexts
        ]

        # Generate formatted context
        formatted_context = engine.context_assembler.format_for_prompt(context)

        return QueryResponse(
            query=context.query,
            contexts=context_items,
            total_tokens=context.total_tokens,
            total_files=context.total_files,
            languages_used=context.languages_used,
            formatted_context=formatted_context,
        )

    except Exception as e:
        logger.error(f"Query error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Query failed: {str(e)}",
        )


@app.get("/stats/{repo_id}")
async def get_stats(repo_id: str):
    """Get repository statistics."""
    try:
        # Get vector store stats
        vector_info = engine.vector_store.get_collection_info()

        return JSONResponse(
            content={
                "repo_id": repo_id,
                "vector_store": vector_info,
            }
        )

    except Exception as e:
        logger.error(f"Stats error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get stats: {str(e)}",
        )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
