"""Tree-sitter based multi-language parser implementation."""

import hashlib
from pathlib import Path
from typing import Any, Dict, List, Optional

from tree_sitter import Language, Parser, Tree, Node
from tree_sitter_languages import get_language, get_parser

from src.core.logger import get_logger
from src.parsers.base_parser import BaseParser, Import, ParseResult, Symbol

logger = get_logger()


class TreeSitterParser(BaseParser):
    """
    Universal parser using Tree-sitter for multi-language support.

    Supports 40+ programming languages through tree-sitter-languages.
    """

    # Mapping of language names to file extensions
    LANGUAGE_EXTENSIONS: Dict[str, List[str]] = {
        "python": [".py", ".pyw"],
        "javascript": [".js", ".jsx", ".mjs", ".cjs"],
        "typescript": [".ts", ".tsx"],
        "java": [".java"],
        "go": [".go"],
        "rust": [".rs"],
        "cpp": [".cpp", ".cc", ".cxx", ".hpp", ".h", ".hxx"],
        "c": [".c", ".h"],
        "csharp": [".cs"],
        "ruby": [".rb"],
        "php": [".php"],
        "swift": [".swift"],
        "kotlin": [".kt", ".kts"],
        "scala": [".scala", ".sc"],
        "dart": [".dart"],  # Dart & Flutter support
        "r": [".r", ".R"],
        "sql": [".sql"],
        "html": [".html", ".htm"],
        "css": [".css", ".scss", ".sass", ".less"],
        "json": [".json"],
        "yaml": [".yaml", ".yml"],
        "bash": [".sh", ".bash"],
        "lua": [".lua"],
        "perl": [".pl", ".pm"],
        "haskell": [".hs"],
        "elixir": [".ex", ".exs"],
        "erlang": [".erl"],
        "ocaml": [".ml", ".mli"],
    }

    def __init__(self, lang: str):
        """
        Initialize parser for specific language.

        Args:
            lang: Language name (e.g., 'python', 'javascript')
        """
        self._language_name = lang.lower()
        try:
            self._language: Language = get_language(self._language_name)
            self._parser: Parser = get_parser(self._language_name)
            logger.info(f"Initialized Tree-sitter parser for {self._language_name}")
        except Exception as e:
            logger.error(f"Failed to initialize parser for {self._language_name}: {e}")
            raise

    @property
    def language(self) -> str:
        """Return the language name."""
        return self._language_name

    @property
    def file_extensions(self) -> List[str]:
        """Return supported file extensions."""
        return self.LANGUAGE_EXTENSIONS.get(self._language_name, [])

    def parse(self, content: str, file_path: Path) -> ParseResult:
        """
        Parse source code using Tree-sitter.

        Args:
            content: Source code content
            file_path: Path to source file

        Returns:
            ParseResult with extracted information
        """
        logger.debug(f"Parsing {file_path} as {self._language_name}")

        # Parse with Tree-sitter
        tree = self._parser.parse(bytes(content, "utf-8"))

        # Extract symbols and imports
        symbols = self.extract_symbols(tree, content)
        imports = self.extract_imports(tree, content)
        exports = self.extract_exports(tree, content)

        # Calculate content hash
        content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()

        return ParseResult(
            file_path=file_path,
            language=self._language_name,
            symbols=symbols,
            imports=imports,
            exports=exports,
            raw_ast=tree,
            content=content,
            hash=content_hash,
            metadata={
                "lines": content.count("\n") + 1,
                "chars": len(content),
                "has_errors": tree.root_node.has_error,
            },
        )

    def extract_symbols(self, tree: Tree, content: str) -> List[Symbol]:
        """
        Extract symbols using language-specific queries.

        Args:
            tree: Parsed Tree-sitter tree
            content: Original source code

        Returns:
            List of extracted symbols
        """
        symbols: List[Symbol] = []

        # Language-specific extraction
        if self._language_name == "python":
            symbols.extend(self._extract_python_symbols(tree.root_node, content))
        elif self._language_name in ["javascript", "typescript"]:
            symbols.extend(self._extract_js_symbols(tree.root_node, content))
        elif self._language_name == "java":
            symbols.extend(self._extract_java_symbols(tree.root_node, content))
        elif self._language_name == "go":
            symbols.extend(self._extract_go_symbols(tree.root_node, content))
        elif self._language_name == "dart":
            symbols.extend(self._extract_dart_symbols(tree.root_node, content))
        # Add more languages as needed

        logger.debug(f"Extracted {len(symbols)} symbols")
        return symbols

    def extract_imports(self, tree: Tree, content: str) -> List[Import]:
        """
        Extract import statements.

        Args:
            tree: Parsed Tree-sitter tree
            content: Original source code

        Returns:
            List of imports
        """
        imports: List[Import] = []

        if self._language_name == "python":
            imports.extend(self._extract_python_imports(tree.root_node, content))
        elif self._language_name in ["javascript", "typescript"]:
            imports.extend(self._extract_js_imports(tree.root_node, content))
        # Add more languages as needed

        logger.debug(f"Extracted {len(imports)} imports")
        return imports

    def extract_exports(self, tree: Tree, content: str) -> List[str]:
        """
        Extract exported symbols.

        Args:
            tree: Parsed Tree-sitter tree
            content: Original source code

        Returns:
            List of exported symbol names
        """
        exports: List[str] = []

        if self._language_name in ["javascript", "typescript"]:
            exports.extend(self._extract_js_exports(tree.root_node, content))

        return exports

    # ========== Python-specific extraction ==========

    def _extract_python_symbols(self, root: Node, content: str) -> List[Symbol]:
        """Extract Python symbols (functions, classes, methods)."""
        symbols: List[Symbol] = []

        def visit_node(node: Node, parent: Optional[str] = None) -> None:
            if node.type == "function_definition":
                symbols.append(self._create_python_function_symbol(node, content, parent))
            elif node.type == "class_definition":
                class_symbol = self._create_python_class_symbol(node, content, parent)
                symbols.append(class_symbol)
                # Visit methods inside class
                for child in node.children:
                    visit_node(child, class_symbol.name)
            else:
                for child in node.children:
                    visit_node(child, parent)

        visit_node(root)
        return symbols

    def _create_python_function_symbol(
        self, node: Node, content: str, parent: Optional[str] = None
    ) -> Symbol:
        """Create symbol from Python function node."""
        name_node = node.child_by_field_name("name")
        name = self.get_node_text(name_node, content) if name_node else "unknown"

        params_node = node.child_by_field_name("parameters")
        parameters = []
        if params_node:
            for param in params_node.children:
                if param.type == "identifier":
                    parameters.append({"name": self.get_node_text(param, content)})

        # Extract docstring
        docstring = None
        body = node.child_by_field_name("body")
        if body and len(body.children) > 0:
            first_stmt = body.children[0]
            if first_stmt.type == "expression_statement":
                expr = first_stmt.children[0]
                if expr.type == "string":
                    docstring = self.get_node_text(expr, content).strip('"\'')

        return Symbol(
            name=name,
            kind="method" if parent else "function",
            start_line=node.start_point[0] + 1,
            end_line=node.end_point[0] + 1,
            start_col=node.start_point[1],
            end_col=node.end_point[1],
            signature=self.get_node_text(node, content).split(":")[0] + ":",
            docstring=docstring,
            parent=parent,
            parameters=parameters,
        )

    def _create_python_class_symbol(
        self, node: Node, content: str, parent: Optional[str] = None
    ) -> Symbol:
        """Create symbol from Python class node."""
        name_node = node.child_by_field_name("name")
        name = self.get_node_text(name_node, content) if name_node else "unknown"

        return Symbol(
            name=name,
            kind="class",
            start_line=node.start_point[0] + 1,
            end_line=node.end_point[0] + 1,
            start_col=node.start_point[1],
            end_col=node.end_point[1],
            parent=parent,
        )

    def _extract_python_imports(self, root: Node, content: str) -> List[Import]:
        """Extract Python imports."""
        imports: List[Import] = []

        def visit_node(node: Node) -> None:
            if node.type == "import_statement":
                for child in node.children:
                    if child.type == "dotted_name":
                        module = self.get_node_text(child, content)
                        imports.append(
                            Import(
                                module=module,
                                imported_names=[],
                                line_number=node.start_point[0] + 1,
                            )
                        )
            elif node.type == "import_from_statement":
                module_node = node.child_by_field_name("module_name")
                module = self.get_node_text(module_node, content) if module_node else ""

                imported_names = []
                for child in node.children:
                    if child.type == "dotted_name":
                        imported_names.append(self.get_node_text(child, content))

                imports.append(
                    Import(
                        module=module,
                        imported_names=imported_names,
                        line_number=node.start_point[0] + 1,
                    )
                )
            else:
                for child in node.children:
                    visit_node(child)

        visit_node(root)
        return imports

    # ========== JavaScript/TypeScript extraction ==========

    def _extract_js_symbols(self, root: Node, content: str) -> List[Symbol]:
        """Extract JavaScript/TypeScript symbols."""
        symbols: List[Symbol] = []

        def visit_node(node: Node, parent: Optional[str] = None) -> None:
            if node.type in ["function_declaration", "arrow_function", "function"]:
                symbols.append(self._create_js_function_symbol(node, content, parent))
            elif node.type in ["class_declaration", "class"]:
                class_symbol = self._create_js_class_symbol(node, content, parent)
                symbols.append(class_symbol)
                for child in node.children:
                    visit_node(child, class_symbol.name)
            else:
                for child in node.children:
                    visit_node(child, parent)

        visit_node(root)
        return symbols

    def _create_js_function_symbol(
        self, node: Node, content: str, parent: Optional[str] = None
    ) -> Symbol:
        """Create symbol from JS function node."""
        name_node = node.child_by_field_name("name")
        name = self.get_node_text(name_node, content) if name_node else "anonymous"

        return Symbol(
            name=name,
            kind="method" if parent else "function",
            start_line=node.start_point[0] + 1,
            end_line=node.end_point[0] + 1,
            start_col=node.start_point[1],
            end_col=node.end_point[1],
            parent=parent,
        )

    def _create_js_class_symbol(
        self, node: Node, content: str, parent: Optional[str] = None
    ) -> Symbol:
        """Create symbol from JS class node."""
        name_node = node.child_by_field_name("name")
        name = self.get_node_text(name_node, content) if name_node else "anonymous"

        return Symbol(
            name=name,
            kind="class",
            start_line=node.start_point[0] + 1,
            end_line=node.end_point[0] + 1,
            start_col=node.start_point[1],
            end_col=node.end_point[1],
            parent=parent,
        )

    def _extract_js_imports(self, root: Node, content: str) -> List[Import]:
        """Extract JavaScript/TypeScript imports."""
        imports: List[Import] = []

        def visit_node(node: Node) -> None:
            if node.type == "import_statement":
                source_node = node.child_by_field_name("source")
                if source_node:
                    module = self.get_node_text(source_node, content).strip('"\'')
                    imports.append(
                        Import(
                            module=module,
                            imported_names=[],
                            line_number=node.start_point[0] + 1,
                        )
                    )
            else:
                for child in node.children:
                    visit_node(child)

        visit_node(root)
        return imports

    def _extract_js_exports(self, root: Node, content: str) -> List[str]:
        """Extract JavaScript/TypeScript exports."""
        exports: List[str] = []

        def visit_node(node: Node) -> None:
            if node.type in ["export_statement", "export_declaration"]:
                for child in node.children:
                    if child.type == "identifier":
                        exports.append(self.get_node_text(child, content))
            else:
                for child in node.children:
                    visit_node(child)

        visit_node(root)
        return exports

    # ========== Java extraction (basic) ==========

    def _extract_java_symbols(self, root: Node, content: str) -> List[Symbol]:
        """Extract Java symbols (basic implementation)."""
        # TODO: Implement comprehensive Java symbol extraction
        return []

    # ========== Go extraction (basic) ==========

    def _extract_go_symbols(self, root: Node, content: str) -> List[Symbol]:
        """Extract Go symbols (basic implementation)."""
        # TODO: Implement comprehensive Go symbol extraction
        return []

    # ========== Dart extraction ==========

    def _extract_dart_symbols(self, root: Node, content: str) -> List[Symbol]:
        """Extract Dart symbols (classes, functions, methods)."""
        symbols: List[Symbol] = []

        def visit_node(node: Node, parent: Optional[str] = None) -> None:
            if node.type == "function_signature":
                # Dart function
                symbols.append(self._create_dart_function_symbol(node, content, parent))
            elif node.type == "class_definition":
                # Dart class
                class_symbol = self._create_dart_class_symbol(node, content, parent)
                symbols.append(class_symbol)
                # Visit methods inside class
                for child in node.children:
                    visit_node(child, class_symbol.name)
            elif node.type == "method_signature":
                # Dart method
                symbols.append(self._create_dart_function_symbol(node, content, parent))
            else:
                for child in node.children:
                    visit_node(child, parent)

        visit_node(root)
        return symbols

    def _create_dart_function_symbol(
        self, node: Node, content: str, parent: Optional[str] = None
    ) -> Symbol:
        """Create symbol from Dart function/method node."""
        name_node = node.child_by_field_name("name")
        name = self.get_node_text(name_node, content) if name_node else "unknown"

        return Symbol(
            name=name,
            kind="method" if parent else "function",
            start_line=node.start_point[0] + 1,
            end_line=node.end_point[0] + 1,
            start_col=node.start_point[1],
            end_col=node.end_point[1],
            parent=parent,
        )

    def _create_dart_class_symbol(
        self, node: Node, content: str, parent: Optional[str] = None
    ) -> Symbol:
        """Create symbol from Dart class node."""
        name_node = node.child_by_field_name("name")
        name = self.get_node_text(name_node, content) if name_node else "unknown"

        return Symbol(
            name=name,
            kind="class",
            start_line=node.start_point[0] + 1,
            end_line=node.end_point[0] + 1,
            start_col=node.start_point[1],
            end_col=node.end_point[1],
            parent=parent,
        )


class ParserRegistry:
    """Registry for managing language parsers."""

    def __init__(self) -> None:
        """Initialize parser registry."""
        self._parsers: Dict[str, TreeSitterParser] = {}
        logger.info("Initialized parser registry")

    def get_parser(self, language: str) -> Optional[TreeSitterParser]:
        """
        Get or create parser for language.

        Args:
            language: Language name

        Returns:
            Parser instance or None if unsupported
        """
        lang = language.lower()

        if lang not in self._parsers:
            try:
                self._parsers[lang] = TreeSitterParser(lang)
            except Exception as e:
                logger.warning(f"Could not create parser for {lang}: {e}")
                return None

        return self._parsers.get(lang)

    def get_parser_for_file(self, file_path: Path) -> Optional[TreeSitterParser]:
        """
        Get appropriate parser for file based on extension.

        Args:
            file_path: Path to file

        Returns:
            Parser instance or None if no suitable parser
        """
        ext = file_path.suffix.lower()

        for lang, extensions in TreeSitterParser.LANGUAGE_EXTENSIONS.items():
            if ext in extensions:
                return self.get_parser(lang)

        logger.debug(f"No parser found for extension {ext}")
        return None

    def supported_languages(self) -> List[str]:
        """Get list of supported languages."""
        return list(TreeSitterParser.LANGUAGE_EXTENSIONS.keys())
