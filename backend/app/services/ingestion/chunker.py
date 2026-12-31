"""
Hierarchical chunker: L1 (document summary), L2 (section summary), L3 (leaf chunks).
L1 and L2 are LLM-generated. L3 uses sentence-aware sliding window.
"""
import logging
from dataclasses import dataclass, field
from typing import Optional
import re

logger = logging.getLogger(__name__)

@dataclass
class Chunk:
    """A single chunk at any level."""
    text: str
    level: int  # 1, 2, or 3
    heading: Optional[str] = None
    # Populated after LLM summarisation
    summary: Optional[str] = None


@dataclass
class HierarchicalChunks:
    """Output of HierarchicalChunker for one document."""
    l1_summary: str                        # document-level summary text
    l2_chunks: list[dict] = field(default_factory=list)  # {heading, summary}
    l3_chunks: list[dict] = field(default_factory=list)  # {heading, text, l2_index}


class HierarchicalChunker:
    """
    L1 — Document summary (1 per document, LLM-generated)
    L2 — Section summaries (1 per section, LLM-generated)
    L3 — Leaf chunks (sentence-aware sliding window, 512 tok / 64 overlap)
    """

    WINDOW_WORDS = 400   # ~512 tokens
    OVERLAP_WORDS = 50   # ~64 tokens

    def chunk_document(self, sections: list[dict], l1_summary: str, l2_summaries: list[str]) -> HierarchicalChunks:
        """
        Args:
            sections:    list of {heading, text} dicts from DocumentParser
            l1_summary:  LLM-generated document summary string
            l2_summaries: parallel list of LLM-generated section summaries
        Returns:
            HierarchicalChunks with all levels populated
        """
        l2_chunks = []
        for i, (section, summary) in enumerate(zip(sections, l2_summaries)):
            l2_chunks.append({
                "heading": section.get("heading"),
                "summary": summary,
                "section_index": i,
            })

        l3_chunks = []
        for i, section in enumerate(sections):
            heading = section.get("heading") or ""
            text = section.get("text", "")
            windows = self._sliding_window(text)
            for window_text in windows:
                # Prefix with section heading for legal disambiguation
                prefixed = f"[{heading}] {window_text}".strip() if heading else window_text
                l3_chunks.append({
                    "heading": heading,
                    "text": prefixed,
                    "l2_index": i,
                })

        return HierarchicalChunks(
            l1_summary=l1_summary,
            l2_chunks=l2_chunks,
            l3_chunks=l3_chunks,
        )

    def _sliding_window(self, text: str) -> list[str]:
        """Split text into overlapping word windows."""
        # Sentence-aware split
        sentences = re.split(r'(?<=[.!?])\s+', text.strip())
        words_per_sentence: list[list[str]] = [s.split() for s in sentences if s.strip()]

        # Flatten to words, keeping sentence boundaries
        all_words = []
        sentence_starts = []
        for sent_words in words_per_sentence:
            sentence_starts.append(len(all_words))
            all_words.extend(sent_words)

        if not all_words:
            return []

        windows = []
        start = 0
        while start < len(all_words):
            end = min(start + self.WINDOW_WORDS, len(all_words))
            if end == len(all_words):
                # The rest fits. Aligning it would creep forward a word at a time
                windows.append(" ".join(all_words[start:]))
                break
            # Align end to sentence boundary (don't split mid-sentence)
            aligned_end = end
            for s_start in reversed(sentence_starts):
                if s_start <= end and s_start > start:
                    aligned_end = s_start
                    break

            window_words = all_words[start:aligned_end if aligned_end > start else end]
            windows.append(" ".join(window_words))

            start = max(aligned_end - self.OVERLAP_WORDS, start + 1)

        return [w for w in windows if w.strip()]
