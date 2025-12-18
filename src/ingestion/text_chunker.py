"""Lightweight text chunker that returns simple dictionaries instead of dataclass objects."""

from typing import List, Dict, Any
from src.utils.config_loader import get_config
from src.utils.log_helper import logger


class TextChunker:
    """Chunks text into manageable pieces for embedding."""

    def __init__(self, preserve_paragraphs: bool = True):
        self.chunk_size = get_config("vector.chunk_size") or 800
        self.chunk_overlap = get_config("vector.chunk_overlap") or 50
        self.preserve_paragraphs = preserve_paragraphs

        logger.info(
            "TextChunker: chunk_size=%s, chunk_overlap=%s",
            self.chunk_size,
            self.chunk_overlap,
        )

    def chunk(self, text: str, metadata: dict = None) -> List[Dict[str, Any]]:
        """
        Chunk text into overlapping chunks.

        Returns list of dicts with keys: text, chunk_id, start_char, end_char, metadata
        """
        if metadata is None:
            metadata = {}

        logger.info("Starting chunking: %d chars", len(text))

        chunks = []
        chunk_id = 0

        if self.preserve_paragraphs:
            # Split by paragraph first
            paragraphs = text.split("\n\n")

            for para in paragraphs:
                para = para.strip()
                if not para:
                    continue

                if len(para) > self.chunk_size:
                    # Split long paragraph
                    para_chunks = self._chunk_text(para, chunk_id)
                    for pc in para_chunks:
                        pc["metadata"] = {**metadata, **pc.get("metadata", {})}
                        chunks.append(pc)
                        chunk_id += 1
                else:
                    chunks.append(
                        {
                            "text": para,
                            "chunk_id": chunk_id,
                            "start_char": 0,
                            "end_char": len(para),
                            "metadata": {**metadata, "chunk_type": "paragraph"},
                        }
                    )
                    chunk_id += 1
        else:
            chunks = self._chunk_text(text, 0)
            for i, c in enumerate(chunks):
                c["chunk_id"] = i
                c["metadata"] = {**metadata, **c.get("metadata", {})}

        logger.info("Chunking complete: %d chunks created", len(chunks))
        return chunks

    def _chunk_text(self, text: str, start_id: int = 0) -> List[Dict[str, Any]]:
        """Simple text chunking without Chunk objects."""
        chunks = []
        start_pos = 0
        text_len = len(text)
        chunk_id = start_id

        while start_pos < text_len:
            end_pos = min(start_pos + self.chunk_size, text_len)

            # Try to break at word boundary
            if end_pos < text_len:
                space_pos = text.rfind(" ", start_pos, end_pos)
                if space_pos > start_pos:
                    end_pos = space_pos

            chunk_text = text[start_pos:end_pos].strip()

            if chunk_text:
                chunks.append(
                    {
                        "text": chunk_text,
                        "chunk_id": chunk_id,
                        "start_char": start_pos,
                        "end_char": end_pos,
                        "metadata": {"chunk_type": "fixed_size"},
                    }
                )
                chunk_id += 1

            # Move forward
            start_pos = end_pos - self.chunk_overlap
            if start_pos < 0:
                start_pos = 0

            # Safety: avoid infinite loop
            if end_pos >= text_len:
                break

        return chunks

    def get_stats(self, chunks: List[Dict[str, Any]]) -> dict:
        """Get statistics about chunks."""
        if not chunks:
            return {"total_chunks": 0}

        sizes = [len(c["text"]) for c in chunks]
        return {
            "total_chunks": len(chunks),
            "total_characters": sum(sizes),
            "avg_chunk_size": sum(sizes) / len(sizes),
            "min_chunk_size": min(sizes),
            "max_chunk_size": max(sizes),
        }
