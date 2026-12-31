"""
Hierarchical chunker: L1 (document summary), L2 (section summary), L3 (leaf chunks).
L1 and L2 are LLM-generated. L3 uses sentence-aware sliding window.
"""
import logging
from dataclasses import dataclass, field
from typing import Optional
import re

logger = logging.getLogger(__name__)

# A full stop after one of these, or after an initial ("A. S. Gadkari"), ends no sentence
_ABBREVIATION = re.compile(r"(?<![A-Za-z0-9])(?:Dr|Mr|Mrs|Ms|Smt|No|Rs|Ltd|viz|vs|[A-Z])\.$")


def ends_sentence(word: str) -> bool:
    return word.endswith((".", "!", "?")) and not _ABBREVIATION.search(word)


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
        words = text.split()
        if not words:
            return []
        sentence_starts = [i + 1 for i, word in enumerate(words) if ends_sentence(word)]

        windows = []
        start = 0
        while len(words) - start > self.WINDOW_WORDS:
            # End at a sentence, unless that leaves less than half a window: the next one would crawl
            midpoint = start + self.WINDOW_WORDS // 2
            limit = start + self.WINDOW_WORDS
            end = max((i for i in sentence_starts if midpoint < i <= limit), default=limit)
            windows.append(" ".join(words[start:end]))
            start = end - self.OVERLAP_WORDS
        # The rest fits
        windows.append(" ".join(words[start:]))
        return windows
