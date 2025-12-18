"""ChromaDB client for vector database operations."""

from typing import List

import chromadb
from chromadb.api import Collection

from ..utils.config_loader import get_config
from ..models import RetrievalResult


class ChromaDBClient:
    """ChromaDBClient is a client for the ChromaDB vector database."""

    def __init__(self):
        self.__db_path = get_config("vector.chroma_db_path")
        self.__client = chromadb.PersistentClient(path=self.__db_path)

    def get_collection(self, name: str) -> Collection:
        """
        Get a collection from the database.

        Note: No embedding function is specified because the collection
        uses manual embeddings (provided during document ingestion).
        """
        return self.__client.get_collection(name=name)

    def query_collection(
        self,
        collection_name: str,
        query_embedding,  # Accept pre-computed embedding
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
        collection = self.get_collection(collection_name)

        # Convert numpy array to list if needed
        if hasattr(query_embedding, "tolist"):
            query_embedding = query_embedding.tolist()

        results = collection.query(
            query_embeddings=[
                query_embedding
            ],  # Use query_embeddings instead of query_texts
            n_results=top_k,
            include=["documents", "metadatas", "distances"],
        )

        formatted_results = []
        for doc, metadata, distance in zip(
            results["documents"][0], results["metadatas"][0], results["distances"][0]
        ):
            formatted_results.append(
                RetrievalResult(
                    content=doc, metadata=metadata, relevance_score=1 - distance
                )
            )

        return formatted_results


if __name__ == "__main__":
    db = ChromaDBClient()
    collection_results = db.query_collection(
        collection_name="test_collection", user_query="test query", top_k=10
    )
    print("Relevant documents:")
    for i, result in enumerate(collection_results, 1):
        print(f"\n{i}. Relevance Score: {result.relevance_score:.4f}")
        print(f"Content: {result.content}")
        print(f"Context: {result.metadata}")
