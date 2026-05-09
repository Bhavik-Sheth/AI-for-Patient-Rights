"""
Query router: classifies query type using Groq Llama 8B.
Output drives agent selection, graph retrieval activation, and metadata filter.
"""
import json
import logging
from dataclasses import dataclass, field
import groq
from app.config import settings

logger = logging.getLogger(__name__)

ROUTER_PROMPT = """Classify this Indian patient rights legal query. Respond ONLY as JSON.

{
  "query_type": "SIMPLE_LOOKUP|MULTI_HOP|MULTI_ENTITY|ENFORCEMENT_COMPLEX",
  "entities": ["list of legal entity names or law names explicitly mentioned"],
  "topic_tags": ["billing_transparency|medical_records|informed_consent|medical_negligence|insurance_denial|emergency_care|patient_privacy|discharge_rights|referral_rights"],
  "state_code": "2-letter code like MH or null if not mentioned",
  "requires_graph": true
}

Guidelines:
- SIMPLE_LOOKUP: single right, single law reference
- MULTI_HOP: requires chaining multiple laws or rights
- MULTI_ENTITY: involves multiple hospitals, authorities, or laws simultaneously
- ENFORCEMENT_COMPLEX: primarily about which enforcement authority to approach and how

Query: {query}
"""


@dataclass
class RouterOutput:
    query_type: str = "SIMPLE_LOOKUP"
    entities: list[str] = field(default_factory=list)
    topic_tags: list[str] = field(default_factory=list)
    state_code: str | None = None
    requires_graph: bool = False


class QueryRouter:
    def __init__(self):
        self._client = None

    @property
    def client(self):
        if self._client is None:
            self._client = groq.AsyncGroq(api_key=settings.GROQ_API_KEY or "dummy")
        return self._client

    async def classify(self, query: str, state_code: str | None = None) -> RouterOutput:
        """Classify a query into type and extract entities/tags."""
        prompt = ROUTER_PROMPT.format(query=query)
        try:
            response = await self.client.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                max_tokens=300,
                temperature=0.0,
            )
            data = json.loads(response.choices[0].message.content)
            return RouterOutput(
                query_type=data.get("query_type", "SIMPLE_LOOKUP"),
                entities=data.get("entities") or [],
                topic_tags=data.get("topic_tags") or [],
                state_code=data.get("state_code") or state_code,
                requires_graph=bool(data.get("requires_graph", False)),
            )
        except Exception as e:
            logger.warning(f"Query router failed ({e}), defaulting to SIMPLE_LOOKUP")
            return RouterOutput(state_code=state_code)


query_router = QueryRouter()
