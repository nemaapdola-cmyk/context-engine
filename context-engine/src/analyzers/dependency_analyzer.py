"""Dependency graph analyzer."""

from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Set, Optional

from src.core.logger import get_logger
from src.parsers.base_parser import ParseResult, Symbol

logger = get_logger()


@dataclass
class DependencyNode:
    """Represents a node in the dependency graph."""

    file_path: Path
    symbol: Optional[Symbol] = None
    dependencies: Set[str] = field(default_factory=set)  # Files this depends on
    dependents: Set[str] = field(default_factory=set)  # Files that depend on this
    imports: List[str] = field(default_factory=list)
    exports: List[str] = field(default_factory=list)


@dataclass
class DependencyGraph:
    """Represents the complete dependency graph."""

    nodes: Dict[str, DependencyNode] = field(default_factory=dict)
    call_graph: Dict[str, List[str]] = field(default_factory=lambda: defaultdict(list))
    inheritance_graph: Dict[str, List[str]] = field(default_factory=lambda: defaultdict(list))

    def add_node(self, file_path: Path, parse_result: ParseResult) -> None:
        """Add a file node to the graph."""
        key = str(file_path)

        node = DependencyNode(
            file_path=file_path,
            imports=[imp.module for imp in parse_result.imports],
            exports=parse_result.exports,
        )

        self.nodes[key] = node

    def add_dependency(self, from_file: Path, to_file: Path) -> None:
        """Add a dependency edge."""
        from_key = str(from_file)
        to_key = str(to_file)

        if from_key in self.nodes:
            self.nodes[from_key].dependencies.add(to_key)

        if to_key in self.nodes:
            self.nodes[to_key].dependents.add(from_key)

    def get_dependencies(self, file_path: Path) -> List[Path]:
        """Get all direct dependencies of a file."""
        key = str(file_path)
        if key not in self.nodes:
            return []

        return [Path(dep) for dep in self.nodes[key].dependencies]

    def get_dependents(self, file_path: Path) -> List[Path]:
        """Get all files that depend on this file."""
        key = str(file_path)
        if key not in self.nodes:
            return []

        return [Path(dep) for dep in self.nodes[key].dependents]

    def get_transitive_dependencies(self, file_path: Path, max_depth: int = 10) -> Set[Path]:
        """Get all transitive dependencies (recursive)."""
        visited: Set[str] = set()

        def dfs(path: Path, depth: int = 0) -> None:
            if depth > max_depth:
                return

            key = str(path)
            if key in visited:
                return

            visited.add(key)
            for dep in self.get_dependencies(path):
                dfs(dep, depth + 1)

        dfs(file_path)
        return {Path(p) for p in visited if p != str(file_path)}

    def get_file_rank(self, file_path: Path) -> float:
        """
        Calculate importance rank based on dependencies (like PageRank).

        Files that are depended upon by many others have higher rank.
        """
        key = str(file_path)
        if key not in self.nodes:
            return 0.0

        # Simple ranking: count of dependents
        return float(len(self.nodes[key].dependents))


class DependencyAnalyzer:
    """Analyzes code dependencies and builds dependency graph."""

    def __init__(self) -> None:
        """Initialize dependency analyzer."""
        self.graph = DependencyGraph()
        logger.info("Initialized dependency analyzer")

    def analyze(self, parse_results: List[ParseResult], project_root: Path) -> DependencyGraph:
        """
        Build dependency graph from parse results.

        Args:
            parse_results: List of parsed files
            project_root: Root directory of the project

        Returns:
            Complete dependency graph
        """
        logger.info(f"Analyzing dependencies for {len(parse_results)} files")

        # First pass: Add all nodes
        for result in parse_results:
            self.graph.add_node(result.file_path, result)

        # Second pass: Resolve dependencies
        for result in parse_results:
            self._resolve_dependencies(result, parse_results, project_root)

        logger.info(f"Built dependency graph with {len(self.graph.nodes)} nodes")
        return self.graph

    def _resolve_dependencies(
        self, result: ParseResult, all_results: List[ParseResult], project_root: Path
    ) -> None:
        """Resolve import statements to actual file paths."""
        for import_stmt in result.imports:
            # Try to resolve module to file path
            resolved_path = self._resolve_import(
                import_stmt.module, result.file_path, project_root, result.language
            )

            if resolved_path:
                self.graph.add_dependency(result.file_path, resolved_path)

    def _resolve_import(
        self, module: str, source_file: Path, project_root: Path, language: str
    ) -> Optional[Path]:
        """
        Resolve import module name to file path.

        Args:
            module: Module name (e.g., 'utils.parser')
            source_file: File containing the import
            project_root: Project root directory
            language: Programming language

        Returns:
            Resolved file path or None
        """
        # Language-specific resolution
        if language == "python":
            return self._resolve_python_import(module, source_file, project_root)
        elif language in ["javascript", "typescript"]:
            return self._resolve_js_import(module, source_file, project_root)

        return None

    def _resolve_python_import(
        self, module: str, source_file: Path, project_root: Path
    ) -> Optional[Path]:
        """Resolve Python import to file path."""
        # Convert module path to file path
        # e.g., 'utils.parser' -> 'utils/parser.py' or 'utils/parser/__init__.py'

        module_parts = module.split(".")
        possible_paths = [
            project_root / f"{'/'.join(module_parts)}.py",
            project_root / "/".join(module_parts) / "__init__.py",
            source_file.parent / f"{'/'.join(module_parts)}.py",
        ]

        for path in possible_paths:
            if path.exists():
                return path

        return None

    def _resolve_js_import(
        self, module: str, source_file: Path, project_root: Path
    ) -> Optional[Path]:
        """Resolve JavaScript/TypeScript import to file path."""
        # Handle relative imports
        if module.startswith("."):
            base_dir = source_file.parent
            module_path = (base_dir / module).resolve()

            # Try different extensions
            for ext in [".js", ".ts", ".jsx", ".tsx"]:
                if module_path.with_suffix(ext).exists():
                    return module_path.with_suffix(ext)

        return None

    def analyze_call_graph(self, parse_results: List[ParseResult]) -> Dict[str, List[str]]:
        """
        Build call graph showing which functions call which.

        Args:
            parse_results: List of parsed files

        Returns:
            Call graph mapping function names to called functions
        """
        # TODO: Implement detailed call graph analysis
        # This requires deeper AST analysis to find function calls
        return {}
