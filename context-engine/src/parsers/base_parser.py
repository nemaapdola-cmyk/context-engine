"""Base parser interface for multi-language parsing."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Dict, Any


@dataclass
class Symbol:
    """Represents a code symbol (function, class, variable, etc.)."""

    name: str
    kind: str  # 'function', 'class', 'variable', 'method', 'interface', etc.
    start_line: int
    end_line: int
    start_col: int
    end_col: int
    signature: Optional[str] = None
    docstring: Optional[str] = None
    parent: Optional[str] = None  # Parent class/module
    modifiers: List[str] = None  # public, private, static, async, etc.
    parameters: List[Dict[str, Any]] = None  # For functions/methods
    return_type: Optional[str] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self) -> None:
        """Initialize mutable defaults."""
        if self.modifiers is None:
            self.modifiers = []
        if self.parameters is None:
            self.parameters = []
        if self.metadata is None:
            self.metadata = {}

    @property
    def full_name(self) -> str:
        """Get fully qualified name."""
        if self.parent:
            return f"{self.parent}.{self.name}"
        return self.name

    @property
    def location(self) -> str:
        """Get location string."""
        return f"{self.start_line}:{self.start_col}-{self.end_line}:{self.end_col}"


@dataclass
class Import:
    """Represents an import statement."""

    module: str
    imported_names: List[str]
    alias: Optional[str] = None
    is_relative: bool = False
    line_number: int = 0


@dataclass
class ParseResult:
    """Result of parsing a file."""

    file_path: Path
    language: str
    symbols: List[Symbol]
    imports: List[Import]
    exports: List[str]  # Exported symbols
    raw_ast: Any  # Tree-sitter tree object
    content: str
    hash: str  # Content hash for change detection
    metadata: Dict[str, Any] = None

    def __post_init__(self) -> None:
        """Initialize mutable defaults."""
        if self.metadata is None:
            self.metadata = {}


class BaseParser(ABC):
    """
    Abstract base class for language parsers.

    All language-specific parsers should inherit from this class
    and implement the required methods.
    """

    @property
    @abstractmethod
    def language(self) -> str:
        """Return the language name this parser handles."""
        pass

    @property
    @abstractmethod
    def file_extensions(self) -> List[str]:
        """Return supported file extensions."""
        pass

    @abstractmethod
    def parse(self, content: str, file_path: Path) -> ParseResult:
        """
        Parse source code and extract structured information.

        Args:
            content: Source code content
            file_path: Path to the source file

        Returns:
            ParseResult containing symbols, imports, and AST
        """
        pass

    @abstractmethod
    def extract_symbols(self, tree: Any, content: str) -> List[Symbol]:
        """
        Extract symbols from AST.

        Args:
            tree: Parsed AST tree
            content: Original source code

        Returns:
            List of extracted symbols
        """
        pass

    @abstractmethod
    def extract_imports(self, tree: Any, content: str) -> List[Import]:
        """
        Extract import statements.

        Args:
            tree: Parsed AST tree
            content: Original source code

        Returns:
            List of imports
        """
        pass

    def can_parse(self, file_path: Path) -> bool:
        """
        Check if this parser can handle the given file.

        Args:
            file_path: Path to file

        Returns:
            True if parser supports this file
        """
        return file_path.suffix.lower() in self.file_extensions

    def get_node_text(self, node: Any, content: str) -> str:
        """
        Extract text content from AST node.

        Args:
            node: AST node
            content: Source content

        Returns:
            Text of the node
        """
        if hasattr(node, "text"):
            return node.text.decode("utf-8") if isinstance(node.text, bytes) else node.text
        return content[node.start_byte : node.end_byte]
