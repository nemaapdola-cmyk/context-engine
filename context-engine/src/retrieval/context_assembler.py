"""Context assembler for building optimal context from search results."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.core.config import get_settings
from src.core.logger import get_logger

logger = get_logger()
settings = get_settings()


@dataclass
class CodeContext:
    """Represents a code context snippet."""

    file_path: Path
    code: str
    language: str
    symbol_name: Optional[str] = None
    symbol_kind: Optional[str] = None
    score: float = 0.0
    start_line: int = 0
    end_line: int = 0
    metadata: Dict[str, Any] = None

    def __post_init__(self) -> None:
        if self.metadata is None:
            self.metadata = {}


@dataclass
class AssembledContext:
    """Complete assembled context for AI agent."""

    query: str
    contexts: List[CodeContext]
    total_tokens: int
    total_files: int
    languages_used: List[str]
    metadata: Dict[str, Any] = None

    def __post_init__(self) -> None:
        if self.metadata is None:
            self.metadata = {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary format."""
        return {
            "query": self.query,
            "contexts": [
                {
                    "file_path": str(ctx.file_path),
                    "code": ctx.code,
                    "language": ctx.language,
                    "symbol_name": ctx.symbol_name,
                    "symbol_kind": ctx.symbol_kind,
                    "score": ctx.score,
                    "start_line": ctx.start_line,
                    "end_line": ctx.end_line,
                    "metadata": ctx.metadata,
                }
                for ctx in self.contexts
            ],
            "total_tokens": self.total_tokens,
            "total_files": self.total_files,
            "languages_used": self.languages_used,
            "metadata": self.metadata,
        }


class ContextAssembler:
    """Assemble optimal context from search results."""

    def __init__(self, max_tokens: Optional[int] = None) -> None:
        """
        Initialize context assembler.

        Args:
            max_tokens: Maximum context tokens (default from settings)
        """
        self.max_tokens = max_tokens or settings.retrieval_max_context_tokens
        logger.info(f"Initialized context assembler with max {self.max_tokens} tokens")

    def assemble(
        self,
        query: str,
        search_results: List[Dict[str, Any]],
        include_dependencies: bool = True,
    ) -> AssembledContext:
        """
        Assemble context from search results.

        Args:
            query: Original user query
            search_results: Search results from vector/graph stores
            include_dependencies: Whether to include related dependencies

        Returns:
            Assembled context ready for AI agent
        """
        logger.debug(f"Assembling context from {len(search_results)} results")

        contexts: List[CodeContext] = []
        current_tokens = 0
        files_included: set = set()

        # Sort by relevance score
        sorted_results = sorted(search_results, key=lambda x: x.get("score", 0), reverse=True)

        for result in sorted_results:
            metadata = result.get("metadata", {})

            # Extract code context
            code_context = CodeContext(
                file_path=Path(metadata.get("file_path", "")),
                code=metadata.get("code", ""),
                language=metadata.get("language", ""),
                symbol_name=metadata.get("symbol_name"),
                symbol_kind=metadata.get("symbol_kind"),
                score=result.get("score", 0.0),
                start_line=metadata.get("start_line", 0),
                end_line=metadata.get("end_line", 0),
                metadata=metadata,
            )

            # Estimate tokens (rough: 1 token ≈ 4 chars)
            code_tokens = len(code_context.code) // 4

            # Check if we can add more context
            if current_tokens + code_tokens > self.max_tokens:
                # Try to include at least summary
                if len(contexts) == 0:
                    # Include truncated version
                    code_context.code = self._truncate_code(code_context.code, self.max_tokens)
                    contexts.append(code_context)
                break

            contexts.append(code_context)
            current_tokens += code_tokens
            files_included.add(str(code_context.file_path))

        # Get unique languages
        languages = list(set(ctx.language for ctx in contexts if ctx.language))

        assembled = AssembledContext(
            query=query,
            contexts=contexts,
            total_tokens=current_tokens,
            total_files=len(files_included),
            languages_used=languages,
            metadata={
                "included_symbols": [ctx.symbol_name for ctx in contexts if ctx.symbol_name],
                "average_score": sum(ctx.score for ctx in contexts) / len(contexts)
                if contexts
                else 0,
            },
        )

        logger.info(
            f"Assembled context: {len(contexts)} snippets, "
            f"{current_tokens} tokens, {len(files_included)} files"
        )

        return assembled

    def _truncate_code(self, code: str, max_tokens: int) -> str:
        """
        Intelligently truncate code to fit token limit.

        Args:
            code: Code to truncate
            max_tokens: Maximum tokens

        Returns:
            Truncated code
        """
        max_chars = max_tokens * 4  # Rough estimate
        if len(code) <= max_chars:
            return code

        # Try to truncate at line boundary
        lines = code.split("\n")
        truncated_lines = []
        current_length = 0

        for line in lines:
            if current_length + len(line) > max_chars:
                break
            truncated_lines.append(line)
            current_length += len(line) + 1

        truncated = "\n".join(truncated_lines)
        if truncated:
            truncated += "\n\n# ... (truncated)"

        return truncated

    def format_for_prompt(self, context: AssembledContext) -> str:
        """
        Format context for LLM prompt.

        Args:
            context: Assembled context

        Returns:
            Formatted string for LLM
        """
        prompt = f"# Query: {context.query}\n\n"
        prompt += f"# Relevant Code Context ({context.total_files} files, {context.total_tokens} tokens)\n\n"

        for i, ctx in enumerate(context.contexts, 1):
            prompt += f"## Context {i}: {ctx.file_path.name}\n"
            if ctx.symbol_name:
                prompt += f"**Symbol**: `{ctx.symbol_kind}` {ctx.symbol_name}\n"
            prompt += f"**Language**: {ctx.language}\n"
            prompt += f"**Lines**: {ctx.start_line}-{ctx.end_line}\n"
            prompt += f"**Relevance**: {ctx.score:.3f}\n\n"
            prompt += f"```{ctx.language}\n{ctx.code}\n```\n\n"

        return prompt
