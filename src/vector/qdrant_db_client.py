"""Qdrant client for vector database operations."""

import os
from typing import List

from qdrant_client import QdrantClient
from qdrant_client.http import models

from src.models import RetrievalResult
from src.utils.config_loader import get_config


class QdrantDBClient:
    """QdrantDBClient is a client for the Qdrant vector database."""

    def __init__(self):
        self.url = get_config("vector.qdrant_url")
        self.port = get_config("vector.qdrant_port")
        self.api_key = os.getenv("QDRANT_API_KEY")

        self.client = QdrantClient(
            url=self.url,
            port=self.port,
            api_key=self.api_key,
        )

    def query_collection(
        self,
        collection_name: str,
        query_embedding,
        top_k: int = 30,
    ) -> List[RetrievalResult]:
        """
        Query a collection using a pre-computed embedding.

        Args:
            collection_name: Name of the collection
            query_embedding: Pre-computed query embedding (numpy array or list)
            top_k: Number of results to return

        Returns:
            List of retrieval results
        """
        # Convert numpy array to list if needed
        if hasattr(query_embedding, "tolist"):
            query_embedding = query_embedding.tolist()

        search_results = self.client.query_points(
            collection_name=collection_name,
            query=query_embedding,
            limit=top_k,
            with_payload=True,
        ).points

        formatted_results = []
        for point in search_results:
            payload = point.payload or {}

            # Extract content (support both 'page_content' and 'content' keys)
            content = payload.get("page_content") or payload.get("content") or ""

            # Metadata is the rest of the payload
            metadata = payload.copy()
            if "page_content" in metadata:
                del metadata["page_content"]
            if "content" in metadata:
                del metadata["content"]

            formatted_results.append(
                RetrievalResult(
                    content=content,
                    metadata=metadata,
                    relevance_score=point.score,
                )
            )

        return formatted_results

    def upsert(self, collection_name: str, points: List[models.PointStruct]):
        """Upsert points into the collection."""
        self.client.upsert(collection_name=collection_name, points=points)

    def delete(self, collection_name: str, point_ids: List[str]):
        """Delete points from the collection."""
        self.client.delete(
            collection_name=collection_name,
            points_selector=models.PointIdsList(points=point_ids),
        )

    def delete_by_filter(self, collection_name: str, key: str, value: str):
        """Delete points matching a metadata filter."""
        self.client.delete(
            collection_name=collection_name,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key=key,
                            match=models.MatchValue(value=value),
                        )
                    ]
                )
            ),
        )

    def count(self, collection_name: str) -> int:
        """Count points in the collection."""
        return self.client.count(collection_name=collection_name).count

    def ensure_collection(self, collection_name: str, vector_size: int = 384):
        """Ensure collection exists, create if not."""
        try:
            self.client.get_collection(collection_name)
        except Exception:
            self.client.create_collection(
                collection_name=collection_name,
                vectors_config=models.VectorParams(
                    size=vector_size, distance=models.Distance.COSINE
                ),
            )

        # Ensure index on document_name for filtering/deletion
        self.client.create_payload_index(
            collection_name=collection_name,
            field_name="document_name",
            field_schema=models.PayloadSchemaType.KEYWORD,
        )


if __name__ == "__main__":
    # Test connection
    from dotenv import load_dotenv

    load_dotenv()

    print("Testing Qdrant connection...")
    try:
        db = QdrantDBClient()
        collections = db.client.get_collections()
        print(f"Connected successfully. Collections: {collections}")
    except Exception as e:
        print(f"Connection failed: {e}")
