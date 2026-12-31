from datetime import date

import pytest
from sqlalchemy import select

from app.models.db import Chunk, EnforcementAuthority, EnforcementPathway, EnforcementStep, IngestionLog
from app.models.db.chunk import citation_url


@pytest.mark.parametrize(
    "chunk_text,heading,quote",
    [
        ("[Rule 11] A patient may leave.", "Rule 11", "A patient may leave."),
        ("[sic] The hospital shall keep records.", None, "[sic] The hospital shall keep records."),
        ("[Rule 11] [sic] is in the source.", "Rule 11", "[sic] is in the source."),
        ("[Rule 12] belongs to another heading.", "Rule 11", "[Rule 12] belongs to another heading."),
    ],
    ids=["own prefix", "no heading", "bracket after the prefix", "another prefix"],
)
def test_quote_drops_only_its_own_heading_prefix(chunk_text, heading, quote):
    assert Chunk(chunk_text=chunk_text, heading=heading).quote == quote


@pytest.mark.parametrize(
    "source_url,page,link",
    [
        ("https://example.org/rules.pdf", 12, "https://example.org/rules.pdf#page=12"),
        ("https://example.org/Rules%202017.PDF", 3, "https://example.org/Rules%202017.PDF#page=3"),
        ("https://example.org/rules.pdf", None, "https://example.org/rules.pdf"),
        ("https://example.org/document?id=rules.pdf.html", 12, "https://example.org/document?id=rules.pdf.html"),
        ("https://example.org/faqs", 12, "https://example.org/faqs"),
        (None, 12, None),
    ],
    ids=["pdf", "capital extension", "pdf without a page", "pdf not at the end", "web page", "no link"],
)
def test_only_a_pdf_link_gains_the_page(source_url, page, link):
    assert citation_url(source_url, page) == link


async def test_source_details_are_stored(db):
    log = IngestionLog(
        title="Made-up Rules", publisher="Made-up Department",
        source_url="https://example.org/rules.pdf", retrieved_on=date(2026, 12, 31),
    )
    db.add(log)
    await db.flush()
    db.add(Chunk(
        source_doc_id=log.job_id, chunk_level=3, chunk_text="[Rule 1] Made up.", heading="Rule 1", page=12,
        applies_to=["private", "charitable"], embedding=[1.0] * 768, embedding_model="embeddinggemma-2",
    ))
    pathway = EnforcementPathway(pathway_name="Made up", grievance_type="billing")
    authority = EnforcementAuthority(authority_name="Made-up Office", authority_type="state_body")
    db.add_all([pathway, authority])
    await db.flush()
    db.add(EnforcementStep(
        pathway_id=pathway.pathway_id, authority_id=authority.authority_id, step_order=1,
        action_description="Write to the office",  # no legal limit, so no deadline
    ))
    await db.commit()
    db.expire_all()

    chunk = (await db.execute(select(Chunk))).scalar_one()
    assert (chunk.heading, chunk.page, chunk.applies_to) == ("Rule 1", 12, ["private", "charitable"])
    log = (await db.execute(select(IngestionLog))).scalar_one()
    assert (log.title, log.publisher, log.source_url, log.retrieved_on) == (
        "Made-up Rules", "Made-up Department", "https://example.org/rules.pdf", date(2026, 12, 31),
    )
    assert (await db.execute(select(EnforcementStep.deadline_days))).scalar_one() is None
