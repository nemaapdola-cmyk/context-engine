"""Qdrant vector store integration."""

from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)

from src.core.config import get_settings
from src.core.logger import get_logger

logger = get_logger()
settings = get_settings()


class VectorStore:
    """Qdrant vector database client for code embeddings."""

    def __init__(self, collection_name: str = "code_embeddings") -> None:
        """
        Initialize Qdrant client.

        Args:
            collection_name: Name of the collection
        """
        self.collection_name = collection_name

        logger.info(f"Connecting to Qdrant at {settings.qdrant_url}")

        try:
            self.client = QdrantClient(
                url=settings.qdrant_url,
                api_key=settings.qdrant_api_key,
                timeout=settings.qdrant_timeout,
                prefer_grpc=settings.qdrant_prefer_grpc,
            )

            logger.info("Connected to Qdrant successfully")
        except Exception as e:
            logger.error(f"Failed to connect to Qdrant: {e}")
            raise

    def create_collection(
        self,
        dimension: int = 768,
        distance: str = "Cosine",
        recreate: bool = False,
    ) -> None:
        """
        Create or recreate collection.

        Args:
            dimension: Embedding dimension
            distance: Distance metric (Cosine, Dot, Euclidean)
            recreate: Whether to delete existing collection
        """
        try:
            if recreate:
                logger.info(f"Deleting collection {self.collection_name}")
                self.client.delete_collection(self.collection_name)

            # Check if collection exists
            collections = self.client.get_collections().collections
            exists = any(c.name == self.collection_name for c in collections)

            if not exists:
                logger.info(f"Creating collection {self.collection_name}")

                distance_map = {
                    "Cosine": Distance.COSINE,
                    "Dot": Distance.DOT,
                    "Euclidean": Distance.EUCLID,
                }

                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=dimension,
                        distance=distance_map.get(distance, Distance.COSINE),
                    ),
                )

                logger.info("Collection created successfully")
            else:
                logger.info(f"Collection {self.collection_name} already exists")

        except Exception as e:
            logger.error(f"Error creating collection: {e}")
            raise

    def add_embeddings(
        self,
        embeddings: List[List[float]],
        metadatas: List[Dict[str, Any]],
        ids: Optional[List[str]] = None,
    ) -> List[str]:
        """
        Add embeddings to collection.

        Args:
            embeddings: List of embedding vectors
            metadatas: List of metadata dictionaries
            ids: Optional list of IDs (generated if not provided)

        Returns:
            List of point IDs
        """
        if not ids:
            ids = [str(uuid4()) for _ in embeddings]

        # Create points
        points = [
            PointStruct(
                id=point_id,
                vector=embedding,
                payload=metadata,
            )
            for point_id, embedding, metadata in zip(ids, embeddings, metadatas)
        ]

        try:
            # Upload in batches
            batch_size = settings.index_batch_size
            for i in range(0, len(points), batch_size):
                batch = points[i : i + batch_size]
                self.client.upsert(
                    collection_name=self.collection_name,
                    points=batch,
                )

            logger.info(f"Added {len(points)} embeddings to {self.collection_name}")
            return ids

        except Exception as e:
            logger.error(f"Error adding embeddings: {e}")
            raise

    def search(
        self,
        query_vector: List[float],
        limit: int = 10,
        score_threshold: Optional[float] = None,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search for similar vectors.

        Args:
            query_vector: Query embedding vector
            limit: Maximum number of results
            score_threshold: Minimum similarity score
            filters: Metadata filters

        Returns:
            List of search results with scores and metadata
        """
        try:
            # Build filter
            query_filter = None
            if filters:
                conditions = []
                for key, value in filters.items():
                    conditions.append(
                        FieldCondition(
                            key=key,
                            match=MatchValue(value=value),
                        )
                    )

                if conditions:
                    query_filter = Filter(must=conditions)

            # Search
            results = self.client.search(
                collection_name=self.collection_name,
                query_vector=query_vector,
                limit=limit,
                score_threshold=score_threshold,
                query_filter=query_filter,
            )

            # Format results
            formatted_results = []
            for result in results:
                formatted_results.append(
                    {
                        "id": result.id,
                        "score": result.score,
                        "metadata": result.payload,
                    }
                )

            logger.debug(f"Found {len(formatted_results)} results")
            return formatted_results

        except Exception as e:
            logger.error(f"Search error: {e}")
            raise

    def delete_by_filter(self, filters: Dict[str, Any]) -> None:
        """
        Delete points by metadata filter.

        Args:
            filters: Metadata filters
        """
        try:
            conditions = []
            for key, value in filters.items():
                conditions.append(
                    FieldCondition(
                        key=key,
                        match=MatchValue(value=value),
                    )
                )

            if conditions:
                self.client.delete(
                    collection_name=self.collection_name,
                    points_selector=Filter(must=conditions),
                )

            logger.info(f"Deleted points matching filters: {filters}")

        except Exception as e:
            logger.error(f"Delete error: {e}")
            raise

    def get_collection_info(self) -> Dict[str, Any]:
        """Get collection information."""
        try:
            info = self.client.get_collection(self.collection_name)
            return {
                "name": self.collection_name,
                "vectors_count": info.vectors_count,
                "points_count": info.points_count,
                "status": info.status,
            }
        except Exception as e:
            logger.error(f"Error getting collection info: {e}")
            return {}
