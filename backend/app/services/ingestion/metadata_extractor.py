"""
Metadata extractor: uses Groq Llama 8B to extract structured metadata from L3 chunks.
L1/L2 summaries inherit metadata as the union of their children's metadata.
"""
import json
import logging
from typing import Optional
import groq
from app.config import settings

logger = logging.getLogger(__name__)

METADATA_PROMPT = """Extract structured metadata from this Indian legal text chunk.
Respond ONLY as valid JSON. No preamble or explanation.

Schema:
{
  "source_law": "exact act/regulation name or null",
  "section_ref": "section number/clause or null",
  "state_code": "2-letter state code like MH/KA, 'ALL' for central laws, or null if unclear",
  "topic_tags": ["array from: informed_consent, medical_records, billing_transparency, medical_negligence, insurance_denial, emergency_care, patient_privacy, discharge_rights, referral_rights"],
  "authority": "enforcement body name or null",
  "enforcement_level": "central or state or district or hospital_level or null",
  "document_type": "statute or case_law or regulation or charter or standard",
  "effective_date": "YYYY-MM-DD or null"
}

Text:
{chunk_text}
"""

L1_SUMMARY_PROMPT = """Summarize this legal document in 200 words, preserving all law names, section numbers, rights, and authorities mentioned.

Document text (may be truncated):
{text}
"""

L2_SUMMARY_PROMPT = """Summarize this section of a legal document in 150 words, preserving all specific legal references, section numbers, rights granted, and enforcement mechanisms.

Section heading: {heading}
Section text:
{text}
"""


class MetadataExtractor:
    def __init__(self):
        self._client = None

    @property
    def client(self):
        if self._client is None:
            self._client = groq.AsyncGroq(api_key=settings.GROQ_API_KEY or "dummy")
        return self._client

    async def generate_l1_summary(self, full_text: str) -> str:
        """Generate a document-level (L1) summary using Llama 8B."""
        truncated = full_text[:12000]  # ~8k tokens
        prompt = L1_SUMMARY_PROMPT.format(text=truncated)
        try:
            response = await self.client.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=300,
                temperature=0.1,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"L1 summary generation failed: {e}")
            return full_text[:500]

    async def generate_l2_summary(self, heading: Optional[str], text: str) -> str:
        """Generate a section-level (L2) summary using Llama 8B."""
        prompt = L2_SUMMARY_PROMPT.format(heading=heading or "Section", text=text[:6000])
        try:
            response = await self.client.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=200,
                temperature=0.1,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"L2 summary generation failed: {e}")
            return text[:300]

    async def extract_metadata(self, chunk_text: str) -> dict:
        """Extract structured metadata from an L3 chunk using Llama 8B."""
        prompt = METADATA_PROMPT.format(chunk_text=chunk_text[:3000])
        try:
            response = await self.client.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                max_tokens=300,
                temperature=0.0,
            )
            raw = response.choices[0].message.content
            return json.loads(raw)
        except Exception as e:
            logger.warning(f"Metadata extraction failed (using defaults): {e}")
            return {
                "source_law": None,
                "section_ref": None,
                "state_code": None,
                "topic_tags": [],
                "authority": None,
                "enforcement_level": None,
                "document_type": "statute",
                "effective_date": None,
            }

    def merge_metadata(self, child_metadatas: list[dict]) -> dict:
        """Merge metadata from children into a parent L1/L2 node."""
        merged_tags = set()
        source_laws = set()
        for m in child_metadatas:
            merged_tags.update(m.get("topic_tags") or [])
            if m.get("source_law"):
                source_laws.add(m["source_law"])

        first = child_metadatas[0] if child_metadatas else {}
        return {
            "source_law": ", ".join(source_laws) if source_laws else None,
            "section_ref": None,
            "state_code": first.get("state_code"),
            "topic_tags": list(merged_tags),
            "authority": first.get("authority"),
            "enforcement_level": first.get("enforcement_level"),
            "document_type": first.get("document_type", "statute"),
            "effective_date": first.get("effective_date"),
        }


metadata_extractor = MetadataExtractor()
