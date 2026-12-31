"""
Query router: classifies query type.
Output drives agent selection, graph retrieval activation, and metadata filter.
"""
import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from app.services.llm_service import llm_service

logger = logging.getLogger(__name__)

ROUTER_PROMPT = """Classify this Indian patient rights legal query. Respond ONLY as JSON.

{{
  "query_type": "SIMPLE_LOOKUP|MULTI_HOP|MULTI_ENTITY|ENFORCEMENT_COMPLEX",
  "entities": ["list of legal entity names or law names explicitly mentioned"],
  "topic_tags": ["billing_transparency|medical_records|informed_consent|medical_negligence|insurance_denial|emergency_care|patient_privacy|discharge_rights|referral_rights|insurance_claim|financial_help"],
  "state_code": "2-letter code like MH or null if not mentioned",
  "requires_graph": true
}}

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
    async def classify(
        self, query: str, state_code: str | None = None, names: Sequence[str] = ()
    ) -> RouterOutput:
        """Classify a query into type and extract entities/tags."""
        prompt = ROUTER_PROMPT.format(query=query)
        try:
            data = json.loads(await llm_service.complete(
                [{"role": "user", "content": prompt}], json_mode=True, names=names
            ))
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
