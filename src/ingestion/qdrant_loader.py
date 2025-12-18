"""
This module provides the QdrantLoader class, which orchestrates the loading,
chunking, and embedding of documents before storing them in QdrantDB.
It integrates with an embedding manager and a text chunker to process
various document types and prepare them for vector search.
"""

import argparse
import sys
import uuid
from pathlib import Path
from typing import List

from docx import Document
from dotenv import load_dotenv
from qdrant_client.http import models

from src.ingestion.embedding_manager import EmbeddingManager
from src.ingestion.text_chunker import TextChunker
from src.utils import logger
from src.utils.config_loader import get_config
from src.vector.qdrant_db_client import QdrantDBClient

# Load environment variables
load_dotenv()


class QdrantLoader:
    """Orchestrates document loading, chunking, and storage in QdrantDB"""

    def __init__(self, file_path: str, batch_size: int = 1):
        """
        Initialize document processor

        Args:
            file_path: Path to document file
            batch_size: Batch size for embedding generation (default: 1, safest)
                       Use 1 for low memory, 2-4 only if you have 8GB+ RAM
        """
        self.collection_name = get_config("vector.collection_name")
        self.embedding_model = get_config("vector.embedding_model_name")
        self.batch_size = batch_size

        # Initialize components
        self.chunker = TextChunker()
        self.embedding_manager = EmbeddingManager()

        # Initialize Qdrant
        self.client = QdrantDBClient()
        self._initialize_qdrant()

        # Convert file_path to Path object
        self.file_path = Path(file_path)

    def _initialize_qdrant(self):
        """Initialize Qdrant collection"""
        try:
            # Dimension for sentence-transformers/all-MiniLM-L6-v2 is 384
            # e5-base-v2 is 768.
            # We should probably get this dynamically or config, assuming 384 based on config default
            self.client.ensure_collection(self.collection_name, vector_size=384)
            logger.info("Qdrant collection '%s' ready", self.collection_name)

        except Exception as e:
            logger.error("Error initializing Qdrant: %s", e)
            raise

    def __read(self) -> str:
        """Load DOCX content"""
        try:
            doc = Document(self.file_path)

            # Extract all paragraphs
            content_parts = []

            for para in doc.paragraphs:
                if para.text.strip():
                    content_parts.append(para.text)

            # Extract tables
            for table in doc.tables:
                for row in table.rows:
                    row_data = []
                    for cell in row.cells:
                        if cell.text.strip():
                            row_data.append(cell.text.strip())
                    if row_data:
                        content_parts.append(" | ".join(row_data))

            content = "\n\n".join(content_parts)

            if not content.strip():
                raise ValueError("No text content found in DOCX file")

            return content

        except Exception as e:
            raise RuntimeError(f"Error loading DOCX file: {str(e)}") from e

    def process_document_file(self) -> dict:
        """
        Process a single document file

        Returns:
            Dictionary with processing statistics
        """
        logger.info("\n%s", "=" * 60)
        logger.info("Processing file: %s", self.file_path)
        logger.info("%s\n", "=" * 60)

        try:
            # 0. Delete existing chunks for this document (enables overwrite)
            existing_count = self.delete_document_chunks(self.file_path.name)
            if existing_count > 0:
                logger.info("Removed %d existing chunks for overwrite", existing_count)

            # 1. Load document
            content = self.__read()
            logger.info("Loaded %d characters", len(content))

            # 2. Chunk document
            chunks = self.chunker.chunk(content)
            logger.info("Created %d chunks", len(chunks))

            # Free document content from memory immediately
            del content

            # 3. Embed chunks (chunks are dicts with 'text' key)
            chunk_texts = [chunk["text"] for chunk in chunks]
            embeddings = self.embedding_manager.embed_texts(
                chunk_texts, batch_size=self.batch_size
            )

            # Free chunk texts after embedding
            del chunk_texts

            # 4. Add to Qdrant
            points = []

            for i, chunk in enumerate(chunks):
                doc_id_str = f"{self.file_path.stem}_{chunk['chunk_id']}"
                # Qdrant requires UUID or integer IDs
                point_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, doc_id_str))

                # Prepare metadata
                chunk_metadata = {
                    **chunk.get("metadata", {}),
                    "document_name": self.file_path.name,
                    "document_stem": self.file_path.stem,
                    "embedding_model": self.embedding_model,
                    "chunk_id": chunk["chunk_id"],
                    "content": chunk["text"],  # Store text in payload
                    "orig_id": doc_id_str,
                }

                points.append(
                    models.PointStruct(
                        id=point_id,
                        vector=(
                            embeddings[i].tolist()
                            if hasattr(embeddings[i], "tolist")
                            else embeddings[i]
                        ),
                        payload=chunk_metadata,
                    )
                )

            # Add to collection
            self.client.upsert(self.collection_name, points)

            logger.info("Added %d chunks to QdrantDB", len(points))

            return {
                "file": self.file_path.name,
                "status": "success",
                "chunks_created": len(chunks),
                "chunks_stored": len(points),
                "content_size": sum(len(chunk["text"]) for chunk in chunks),
            }

        except Exception as e:
            logger.error("Error processing file %s: %s", self.file_path, e)
            return {"file": self.file_path.name, "status": "error", "error": str(e)}

    def search(
        self, query: str, top_k: int = 5, include_metadata: bool = True
    ) -> List[dict]:
        """
        Search for relevant documents

        Args:
            query: Search query
            top_k: Number of results to return
            include_metadata: Whether to include metadata in results

        Returns:
            List of search results
        """
        try:
            # 1. Embed query
            query_embedding = self.embedding_manager.embed_single_text(query)

            # 2. Query Qdrant
            results = self.client.query_collection(
                self.collection_name, query_embedding, top_k
            )

            formatted_results = []
            for i, result in enumerate(results):
                formatted_results.append(
                    {
                        "rank": i + 1,
                        "content": result.content,
                        "relevance_score": result.relevance_score,
                        "metadata": result.metadata if include_metadata else None,
                    }
                )

            return formatted_results

        except Exception as e:
            logger.error("Error searching: %s", e)
            raise

    def get_collection_stats(self) -> dict:
        """Get statistics about the collection"""
        try:
            count = self.client.count(self.collection_name)
            return {
                "collection_name": self.collection_name,
                "total_documents": count,
                "embedding_model": self.embedding_model,
                "provider": "Qdrant Cloud",
            }
        except Exception as e:
            logger.error("Error getting collection stats: %s", e)
            raise

    def delete_document_chunks(self, document_name: str) -> int:
        """
        Delete all chunks belonging to a specific document.

        Args:
            document_name: Name of the document (e.g., "Schengen Visa FAQs.docx")

        Returns:
            Number of chunks deleted (approximate/0 if unsupported)
        """
        try:
            # Delete by filter
            self.client.delete_by_filter(
                self.collection_name, "document_name", document_name
            )
            logger.info("Deleted chunks for document: %s", document_name)
            return 0  # Qdrant delete by filter doesn't return count easily

        except Exception as e:
            logger.error("Error deleting document chunks: %s", e)
            raise

    def list_documents(self) -> List[dict]:
        """
        List all unique documents in the collection.

        Note: Metadata aggregation is expensive in Qdrant without extra setup.
        Returning empty list for now.
        """
        logger.warning("Listing documents not yet implemented for Qdrant")
        return []

    def get_document_chunk_count(self, document_name: str) -> int:
        """
        Get the number of chunks for a specific document.
        """
        # Could satisfy this with count(filter=...)
        try:
            return self.client.client.count(
                self.collection_name,
                models.Filter(
                    must=[
                        models.FieldCondition(
                            key="document_name",
                            match=models.MatchValue(value=document_name),
                        )
                    ]
                ),
            ).count
        except Exception:
            return 0


def main():
    """
    Main function to handle command-line arguments for loading, searching,
    and managing documents in QdrantDB.
    """
    parser = argparse.ArgumentParser(description="Load documents into QdrantDB")

    parser.add_argument("--file", type=str, help="Path to single docx file")

    parser.add_argument(
        "--search", type=str, help="Search query after loading (optional)"
    )

    parser.add_argument(
        "--search-top-k",
        type=int,
        default=5,
        help="Number of results for search (default: 5)",
    )

    parser.add_argument(
        "--stats", action="store_true", help="Show collection statistics"
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=1,
        help="Batch size for embedding (default: 1 = safest). Use 2-4 only with 8GB+ RAM.",
    )

    parser.add_argument(
        "--list-docs", action="store_true", help="List all documents in the collection"
    )

    parser.add_argument(
        "--delete-doc", type=str, help="Delete all chunks for a specific document"
    )

    args = parser.parse_args()

    # Validate arguments
    if (
        not args.file
        and not args.search
        and not args.stats
        and not args.list_docs
        and not args.delete_doc
    ):
        parser.print_help()
        sys.exit(1)

    try:
        # Initialize processor (use dummy path for non-file operations)
        file_path = args.file if args.file else "dummy.docx"
        processor = QdrantLoader(file_path=file_path, batch_size=args.batch_size)

        # List documents
        if args.list_docs:
            docs = processor.list_documents()
            print("\n📚 Documents in collection:")
            if docs:
                for doc in docs:
                    print(
                        "   • %s (%d chunks)", doc["document_name"], doc["chunk_count"]
                    )
            else:
                print("   No documents found")

        # Delete document
        if args.delete_doc:
            deleted = processor.delete_document_chunks(args.delete_doc)
            logger.info("\n🗑️  Deleted %d chunks for: %s", deleted, args.delete_doc)

        # Process files
        if args.file:
            logger.info("Loading single file: %s", args.file)
            result = processor.process_document_file()
            logger.info("\n✅ File processed: %s", result)

        # Show statistics
        if args.stats:
            stats = processor.get_collection_stats()
            logger.info("\n📊 Collection Statistics:")
            stats_output = (
                f"   Collection: {stats['collection_name']}\n"
                f"   Total documents: {stats['total_documents']}\n"
                f"   Embedding model: {stats['embedding_model']}\n"
                f"   Provider: {stats['provider']}"
            )
            logger.info(stats_output)

        # Perform search
        if args.search:
            logger.info("Searching for: %s", args.search)
            results = processor.search(args.search, top_k=args.search_top_k)

            logger.info("\n🔍 Search Results for: '%s'", args.search)
            for result in results:
                logger.info(
                    "\n   Rank %d (Score: %.4f)",
                    result["rank"],
                    result["relevance_score"],
                )
                logger.info("   Content: %s...", result["content"][:200])
                if result["metadata"]:
                    logger.info(
                        "   Source: %s",
                        result["metadata"].get("document_name", "Unknown"),
                    )

    except Exception as e:
        logger.error("Error: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()

"""
### Load Single DOCX File
```bash
python qdrant_loader.py --file Schengen-Visa-FAQs.docx
```

### Load Directory
```bash
python qdrant_loader.py --file documents/MyDoc.docx --batch-size 4
```

### Search Documents
```bash
python qdrant_loader.py \
  --search "What documents do I need for Schengen visa?" \
  --search-top-k 5
```

### Show Statistics
```bash
python qdrant_loader.py --stats
```
"""
