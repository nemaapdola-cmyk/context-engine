"""Main Context Engine orchestrator."""

import asyncio
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.analyzers.dependency_analyzer import DependencyAnalyzer
from src.core.config import get_settings
from src.core.logger import get_logger
from src.indexing.embedder import CodeEmbedder
from src.indexing.graph_store import GraphStore
from src.indexing.vector_store import VectorStore
from src.parsers.tree_sitter_parser import ParserRegistry
from src.retrieval.context_assembler import AssembledContext, ContextAssembler

logger = get_logger()
settings = get_settings()


class ContextEngine:
    """
    Main Context Engine for code understanding and retrieval.

    This orchestrates all components: parsing, analysis, indexing, and retrieval.
    """

    def __init__(self) -> None:
        """Initialize Context Engine."""
        logger.info("Initializing Context Engine")

        # Initialize components
        self.parser_registry = ParserRegistry()
        self.dependency_analyzer = DependencyAnalyzer()
        self.embedder = CodeEmbedder()
        self.vector_store = VectorStore()
        self.graph_store = GraphStore()
        self.context_assembler = ContextAssembler()

        # Create collections/indexes
        self.vector_store.create_collection(dimension=settings.embedding_dimension)
        self.graph_store.create_indexes()

        logger.info("Context Engine initialized successfully")

    async def index_repository(
        self,
        repo_path: Path,
        languages: Optional[List[str]] = None,
        incremental: bool = False,
    ) -> str:
        """
        Index a complete repository.

        Args:
            repo_path: Path to repository
            languages: Optional list of languages to filter
            incremental: Whether to do incremental indexing

        Returns:
            Repository ID
        """
        logger.info(f"Indexing repository: {repo_path}")

        if not repo_path.exists():
            raise ValueError(f"Repository path does not exist: {repo_path}")

        # Generate repo ID
        repo_id = str(repo_path.name)

        # Find all code files
        code_files = self._discover_files(repo_path, languages)
        logger.info(f"Found {len(code_files)} code files")

        # Parse all files
        parse_results = []
        for file_path in code_files:
            try:
                parser = self.parser_registry.get_parser_for_file(file_path)
                if not parser:
                    continue

                content = file_path.read_text(encoding="utf-8")
                result = parser.parse(content, file_path)
                parse_results.append(result)

            except Exception as e:
                logger.warning(f"Failed to parse {file_path}: {e}")

        logger.info(f"Successfully parsed {len(parse_results)} files")

        # Build dependency graph
        dependency_graph = self.dependency_analyzer.analyze(parse_results, repo_path)

        # Index in graph database
        for result in parse_results:
            try:
                # Add file node
                self.graph_store.add_file(
                    result.file_path,
                    result.language,
                    result.metadata,
                )

                # Add symbols
                for symbol in result.symbols:
                    self.graph_store.add_symbol(result.file_path, symbol)

                # Add imports
                for imp in result.imports:
                    # Try to resolve import to file
                    # (simplified - in production would use dependency graph)
                    pass

            except Exception as e:
                logger.warning(f"Failed to index {result.file_path} in graph: {e}")

        # Generate embeddings and index in vector store
        embeddings_batch = []
        metadatas_batch = []

        for result in parse_results:
            try:
                # Embed each symbol
                for symbol in result.symbols:
                    embedding = self.embedder.embed_symbol(symbol, result.content)

                    embeddings_batch.append(embedding)
                    metadatas_batch.append(
                        {
                            "repo_id": repo_id,
                            "file_path": str(result.file_path),
                            "language": result.language,
                            "symbol_name": symbol.name,
                            "symbol_kind": symbol.kind,
                            "start_line": symbol.start_line,
                            "end_line": symbol.end_line,
                            "code": result.content.split("\n")[
                                symbol.start_line - 1 : symbol.end_line
                            ]
                            if result.content
                            else "",
                        }
                    )

                # Also embed file-level chunks
                file_chunks = self.embedder.embed_file(result.content)
                for chunk_text, chunk_embedding in file_chunks:
                    embeddings_batch.append(chunk_embedding)
                    metadatas_batch.append(
                        {
                            "repo_id": repo_id,
                            "file_path": str(result.file_path),
                            "language": result.language,
                            "code": chunk_text,
                        }
                    )

            except Exception as e:
                logger.warning(f"Failed to embed {result.file_path}: {e}")

        # Batch upload to vector store
        if embeddings_batch:
            self.vector_store.add_embeddings(embeddings_batch, metadatas_batch)
            logger.info(f"Indexed {len(embeddings_batch)} embeddings")

        logger.info(f"Repository indexing complete: {repo_id}")
        return repo_id

    async def query(
        self,
        query: str,
        repo_id: Optional[str] = None,
        limit: int = 10,
        include_dependencies: bool = True,
    ) -> AssembledContext:
        """
        Query for relevant code context.

        Args:
            query: Natural language query
            repo_id: Optional repository ID to filter
            limit: Maximum number of results
            include_dependencies: Whether to include dependencies

        Returns:
            Assembled context
        """
        logger.info(f"Processing query: {query}")

        # Generate query embedding
        query_embedding = self.embedder.embed_code(query)

        # Search vector store
        filters = {"repo_id": repo_id} if repo_id else None
        search_results = self.vector_store.search(
            query_vector=query_embedding,
            limit=limit,
            score_threshold=settings.retrieval_min_score,
            filters=filters,
        )

        logger.debug(f"Found {len(search_results)} search results")

        # Assemble context
        context = self.context_assembler.assemble(
            query=query,
            search_results=search_results,
            include_dependencies=include_dependencies,
        )

        return context

    def _discover_files(
        self,
        root_path: Path,
        languages: Optional[List[str]] = None,
    ) -> List[Path]:
        """
        Discover all code files in repository.

        Args:
            root_path: Root directory
            languages: Optional language filter

        Returns:
            List of file paths
        """
        files = []

        # Get supported extensions
        supported_extensions = set()
        for lang in self.parser_registry.supported_languages():
            if languages and lang not in languages:
                continue

            parser = self.parser_registry.get_parser(lang)
            if parser:
                supported_extensions.update(parser.file_extensions)

        # Walk directory tree
        for path in root_path.rglob("*"):
            # Skip ignored directories
            if any(ignored in path.parts for ignored in settings.ignored_directories):
                continue

            # Check if file
            if not path.is_file():
                continue

            # Check extension
            if path.suffix.lower() in supported_extensions:
                # Check file size
                if path.stat().st_size <= settings.max_file_size_mb * 1024 * 1024:
                    files.append(path)

        return files

    def close(self) -> None:
        """Clean up resources."""
        if hasattr(self, "graph_store"):
            self.graph_store.close()
        logger.info("Context Engine closed")

    def __enter__(self) -> "ContextEngine":
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit."""
        self.close()
