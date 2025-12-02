"""Neo4j graph database integration for code relationships."""

from pathlib import Path
from typing import Any, Dict, List, Optional

from neo4j import GraphDatabase, Session

from src.core.config import get_settings
from src.core.logger import get_logger
from src.parsers.base_parser import Symbol, Import

logger = get_logger()
settings = get_settings()


class GraphStore:
    """Neo4j graph database client for code relationships."""

    def __init__(self) -> None:
        """Initialize Neo4j connection."""
        logger.info(f"Connecting to Neo4j at {settings.neo4j_uri}")

        try:
            self.driver = GraphDatabase.driver(
                settings.neo4j_uri,
                auth=(settings.neo4j_user, settings.neo4j_password),
            )

            # Test connection
            self.driver.verify_connectivity()
            logger.info("Connected to Neo4j successfully")

        except Exception as e:
            logger.error(f"Failed to connect to Neo4j: {e}")
            raise

    def close(self) -> None:
        """Close Neo4j connection."""
        if self.driver:
            self.driver.close()
            logger.info("Neo4j connection closed")

    def _run_query(self, query: str, parameters: Optional[Dict[str, Any]] = None) -> List[Any]:
        """Execute Cypher query."""
        with self.driver.session(database=settings.neo4j_database) as session:
            result = session.run(query, parameters or {})
            return [record.data() for record in result]

    def create_indexes(self) -> None:
        """Create graph indexes for performance."""
        indexes = [
            "CREATE INDEX file_path_idx IF NOT EXISTS FOR (f:File) ON (f.path)",
            "CREATE INDEX symbol_name_idx IF NOT EXISTS FOR (s:Symbol) ON (s.name)",
            "CREATE INDEX symbol_kind_idx IF NOT EXISTS FOR (s:Symbol) ON (s.kind)",
        ]

        for index_query in indexes:
            try:
                self._run_query(index_query)
                logger.debug(f"Created index: {index_query}")
            except Exception as e:
                logger.warning(f"Index creation warning: {e}")

    def add_file(self, file_path: Path, language: str, metadata: Dict[str, Any]) -> None:
        """
        Add file node to graph.

        Args:
            file_path: Path to file
            language: Programming language
            metadata: Additional metadata
        """
        query = """
        MERGE (f:File {path: $path})
        SET f.language = $language,
            f.metadata = $metadata
        RETURN f
        """

        self._run_query(
            query,
            {
                "path": str(file_path),
                "language": language,
                "metadata": metadata,
            },
        )

        logger.debug(f"Added file node: {file_path}")

    def add_symbol(self, file_path: Path, symbol: Symbol) -> None:
        """
        Add symbol node and link to file.

        Args:
            file_path: File containing the symbol
            symbol: Symbol to add
        """
        query = """
        MATCH (f:File {path: $file_path})
        MERGE (s:Symbol {name: $name, file: $file_path, kind: $kind})
        SET s.signature = $signature,
            s.docstring = $docstring,
            s.start_line = $start_line,
            s.end_line = $end_line,
            s.parent = $parent
        MERGE (f)-[:CONTAINS]->(s)
        RETURN s
        """

        self._run_query(
            query,
            {
                "file_path": str(file_path),
                "name": symbol.name,
                "kind": symbol.kind,
                "signature": symbol.signature,
                "docstring": symbol.docstring,
                "start_line": symbol.start_line,
                "end_line": symbol.end_line,
                "parent": symbol.parent,
            },
        )

        # Add parent relationship if exists
        if symbol.parent:
            self._add_parent_relationship(file_path, symbol.name, symbol.parent)

    def _add_parent_relationship(self, file_path: Path, child_name: str, parent_name: str) -> None:
        """Create parent-child relationship between symbols."""
        query = """
        MATCH (parent:Symbol {name: $parent_name, file: $file_path})
        MATCH (child:Symbol {name: $child_name, file: $file_path})
        MERGE (parent)-[:HAS_MEMBER]->(child)
        """

        self._run_query(
            query,
            {
                "file_path": str(file_path),
                "child_name": child_name,
                "parent_name": parent_name,
            },
        )

    def add_import(self, from_file: Path, to_file: Path, import_stmt: Import) -> None:
        """
        Add import relationship.

        Args:
            from_file: File containing the import
            to_file: Imported file
            import_stmt: Import statement details
        """
        query = """
        MATCH (from:File {path: $from_file})
        MATCH (to:File {path: $to_file})
        MERGE (from)-[i:IMPORTS {module: $module}]->(to)
        SET i.imported_names = $imported_names
        RETURN i
        """

        self._run_query(
            query,
            {
                "from_file": str(from_file),
                "to_file": str(to_file),
                "module": import_stmt.module,
                "imported_names": import_stmt.imported_names,
            },
        )

    def add_call_relationship(self, caller: str, callee: str, file_path: Path) -> None:
        """
        Add function call relationship.

        Args:
            caller: Calling function name
            callee: Called function name
            file_path: File path
        """
        query = """
        MATCH (caller:Symbol {name: $caller, file: $file_path})
        MATCH (callee:Symbol {name: $callee})
        MERGE (caller)-[:CALLS]->(callee)
        """

        self._run_query(
            query,
            {
                "caller": caller,
                "callee": callee,
                "file_path": str(file_path),
            },
        )

    def find_dependencies(self, file_path: Path, max_depth: int = 3) -> List[Dict[str, Any]]:
        """
        Find all dependencies of a file.

        Args:
            file_path: File to analyze
            max_depth: Maximum depth of dependency traversal

        Returns:
            List of dependency file paths
        """
        query = f"""
        MATCH path = (f:File {{path: $file_path}})-[:IMPORTS*1..{max_depth}]->(dep:File)
        RETURN DISTINCT dep.path AS path, dep.language AS language
        """

        results = self._run_query(query, {"file_path": str(file_path)})
        return results

    def find_dependents(self, file_path: Path) -> List[Dict[str, Any]]:
        """
        Find all files that depend on this file.

        Args:
            file_path: File to analyze

        Returns:
            List of dependent file paths
        """
        query = """
        MATCH (f:File {path: $file_path})<-[:IMPORTS]-(dependent:File)
        RETURN DISTINCT dependent.path AS path, dependent.language AS language
        """

        results = self._run_query(query, {"file_path": str(file_path)})
        return results

    def find_symbol_references(self, symbol_name: str) -> List[Dict[str, Any]]:
        """
        Find all references to a symbol.

        Args:
            symbol_name: Symbol name to search

        Returns:
            List of files and locations referencing the symbol
        """
        query = """
        MATCH (s:Symbol {name: $symbol_name})
        MATCH (f:File)-[:CONTAINS]->(s)
        RETURN f.path AS file_path,
               s.kind AS kind,
               s.start_line AS start_line,
               s.end_line AS end_line
        """

        results = self._run_query(query, {"symbol_name": symbol_name})
        return results

    def get_file_symbols(self, file_path: Path) -> List[Dict[str, Any]]:
        """Get all symbols in a file."""
        query = """
        MATCH (f:File {path: $file_path})-[:CONTAINS]->(s:Symbol)
        RETURN s.name AS name,
               s.kind AS kind,
               s.signature AS signature,
               s.start_line AS start_line,
               s.end_line AS end_line
        ORDER BY s.start_line
        """

        results = self._run_query(query, {"file_path": str(file_path)})
        return results

    def clear_repository(self, repo_path: Path) -> None:
        """
        Clear all data for a repository.

        Args:
            repo_path: Repository root path
        """
        query = """
        MATCH (f:File)
        WHERE f.path STARTS WITH $repo_path
        DETACH DELETE f
        """

        self._run_query(query, {"repo_path": str(repo_path)})
        logger.info(f"Cleared repository data for {repo_path}")
