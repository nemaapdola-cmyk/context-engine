"""Code embedder for generating vector representations."""

from pathlib import Path
from typing import List, Optional, Tuple

import torch
from transformers import AutoModel, AutoTokenizer

from src.core.config import get_settings
from src.core.logger import get_logger
from src.parsers.base_parser import Symbol

logger = get_logger()
settings = get_settings()


class CodeEmbedder:
    """Generate embeddings for code using transformer models."""

    def __init__(
        self,
        model_name: Optional[str] = None,
        device: Optional[str] = None,
    ) -> None:
        """
        Initialize code embedder.

        Args:
            model_name: Model name (default from settings)
            device: Device to use ('cpu' or 'cuda')
        """
        self.model_name = model_name or settings.embedding_model
        self.device = device or settings.embedding_device

        logger.info(f"Loading embedding model: {self.model_name}")

        try:
            self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            self.model = AutoModel.from_pretrained(self.model_name)
            self.model.to(self.device)
            self.model.eval()

            logger.info(f"Model loaded on {self.device}")
        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")
            raise

    def embed_code(self, code: str) -> List[float]:
        """
        Generate embedding for code snippet.

        Args:
            code: Source code string

        Returns:
            Embedding vector
        """
        with torch.no_grad():
            # Tokenize
            inputs = self.tokenizer(
                code,
                padding=True,
                truncation=True,
                max_length=512,
                return_tensors="pt",
            )
            inputs = {k: v.to(self.device) for k, v in inputs.items()}

            # Generate embeddings
            outputs = self.model(**inputs)

            # Use [CLS] token embedding or mean pooling
            embedding = outputs.last_hidden_state[:, 0, :].squeeze()

            return embedding.cpu().numpy().tolist()

    def embed_batch(self, code_snippets: List[str]) -> List[List[float]]:
        """
        Generate embeddings for batch of code snippets.

        Args:
            code_snippets: List of code strings

        Returns:
            List of embedding vectors
        """
        embeddings = []

        # Process in batches
        batch_size = settings.embedding_batch_size
        for i in range(0, len(code_snippets), batch_size):
            batch = code_snippets[i : i + batch_size]

            with torch.no_grad():
                inputs = self.tokenizer(
                    batch,
                    padding=True,
                    truncation=True,
                    max_length=512,
                    return_tensors="pt",
                )
                inputs = {k: v.to(self.device) for k, v in inputs.items()}

                outputs = self.model(**inputs)
                batch_embeddings = outputs.last_hidden_state[:, 0, :].cpu().numpy()

                embeddings.extend(batch_embeddings.tolist())

        logger.debug(f"Generated {len(embeddings)} embeddings")
        return embeddings

    def embed_symbol(self, symbol: Symbol, context: str) -> List[float]:
        """
        Generate embedding for a code symbol with context.

        Args:
            symbol: Symbol to embed
            context: Full file content for context

        Returns:
            Embedding vector
        """
        # Extract symbol code with some context
        lines = context.split("\n")
        symbol_code = "\n".join(lines[symbol.start_line - 1 : symbol.end_line])

        # Add docstring if available
        code_to_embed = symbol_code
        if symbol.docstring:
            code_to_embed = f'"""{symbol.docstring}"""\n{symbol_code}'

        return self.embed_code(code_to_embed)

    def embed_file(self, content: str, chunk_size: int = 2000) -> List[Tuple[str, List[float]]]:
        """
        Embed entire file by chunking.

        Args:
            content: File content
            chunk_size: Maximum character size per chunk

        Returns:
            List of (chunk_text, embedding) tuples
        """
        chunks = self._chunk_code(content, chunk_size)
        embeddings = self.embed_batch(chunks)

        return list(zip(chunks, embeddings))

    def _chunk_code(self, content: str, max_size: int) -> List[str]:
        """
        Intelligently chunk code while preserving structure.

        Args:
            content: Code content
            max_size: Maximum chunk size in characters

        Returns:
            List of code chunks
        """
        # Simple line-based chunking with overlap
        lines = content.split("\n")
        chunks = []
        current_chunk = []
        current_size = 0

        overlap_lines = settings.chunk_overlap // 50  # Rough estimate

        for line in lines:
            line_size = len(line) + 1  # +1 for newline

            if current_size + line_size > max_size and current_chunk:
                # Save current chunk
                chunks.append("\n".join(current_chunk))

                # Start new chunk with overlap
                current_chunk = current_chunk[-overlap_lines:] if overlap_lines > 0 else []
                current_size = sum(len(l) + 1 for l in current_chunk)

            current_chunk.append(line)
            current_size += line_size

        # Add final chunk
        if current_chunk:
            chunks.append("\n".join(current_chunk))

        logger.debug(f"Chunked code into {len(chunks)} chunks")
        return chunks
