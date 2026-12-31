from datetime import datetime, timezone
from types import SimpleNamespace
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models.db import (
    ComplaintDraft, ComplaintTemplate, EnforcementAuthority, EnforcementPathway, EnforcementStep,
    UserEnforcementProgress,
)
from app.models.schemas.query import EnforcementStepSchema as QueryStep
from app.services.draft_service import DraftService
from app.services.enforcement_service import EnforcementService
from app.services.llm_service import llm_service
from app.services.prompt_service import PromptService
from app.services.template_service import TemplateService
from seeds.seed_enforcement import seed_db
from seeds.seed_prompts import SEED_PROMPT
from seeds.seed_templates import seed_templates

SEEDS = Path(__file__).resolve().parents[1] / "seeds"

RULES = "Maharashtra Nursing Homes Registration (Amendment) Rules, 2021"
ETHICS = "Indian Medical Council (Professional Conduct, Etiquette and Ethics) Regulations, 2002"
CPA = "Consumer Protection Act, 2019"

HOSPITAL = "Hospital or Nursing Home"
CELL = "Grievance Redressal Cell of the Local Supervising Authority"
COMMISSION = "District Consumer Disputes Redressal Commission"

# (authority, law, section, deadline_days), in step order
PATHWAYS = {
    ("discharge_denial", "MH"): [
        (HOSPITAL, RULES, "Rules 11-M and 11-Q(d)", None),
        (CELL, RULES, "Rule 11-B(4)", 1),
        (COMMISSION, CPA, "Sections 35 and 69", None),
    ],
    ("record_denial", "MH"): [
        (HOSPITAL, RULES, "Rule 11-Q(g)", None),
        (CELL, RULES, "Rule 11-B(4)", None),
        ("Maharashtra Medical Council", ETHICS, "Regulations 1.3.2, 7.2 and 8.2", None),
        (COMMISSION, CPA, "Sections 35 and 69", None),
    ],
    ("record_denial", None): [
        ("Treating Doctor or Hospital", ETHICS, "Regulation 1.3.2", 3),
        ("State Medical Council", ETHICS, "Regulation 8.2", None),
        (COMMISSION, CPA, "Sections 35 and 69", None),
    ],
}


async def seeded_steps(db) -> list[EnforcementStep]:
    result = await db.execute(
        select(EnforcementStep)
        .options(selectinload(EnforcementStep.authority), selectinload(EnforcementStep.pathway))
        .order_by(EnforcementStep.step_order)
        .execution_options(populate_existing=True)
    )
    return list(result.scalars().all())


def of_pathway(steps, grievance_type, state_code):
    return [s for s in steps
            if (s.pathway.grievance_type, s.pathway.state_code) == (grievance_type, state_code)]


async def test_each_step_cites_the_law_in_the_table(db):
    await seed_db()
    steps = await seeded_steps(db)
    for key, expected in PATHWAYS.items():
        assert [
            (s.authority.authority_name, s.legal_basis["law"], s.legal_basis["section"], s.deadline_days)
            for s in of_pathway(steps, *key)
        ] == expected, key
    assert len(steps) == sum(len(rows) for rows in PATHWAYS.values())


@pytest.mark.parametrize("name", ["seed_enforcement.py", "seed_templates.py"])
def test_wrong_laws_appear_in_neither_seed_file(name):
    source = (SEEDS / name).read_text(encoding="utf-8").lower()
    for wrong in ("section x", "1956", "clinical establishment"):
        assert wrong not in source


async def test_no_unverified_contact_details(db):
    await seed_db()
    for step in await seeded_steps(db):
        assert not any((step.authority.contact_info or {}).values()), step.authority.authority_name


async def test_commission_steps_say_free_services_are_not_covered(db):
    await seed_db()
    steps = [s for s in await seeded_steps(db) if s.authority.authority_name == COMMISSION]
    assert len(steps) == len(PATHWAYS)
    for step in steps:
        assert "does not cover services given free of charge (section 2(42))" in step.action_description


async def test_grievance_cell_step_names_every_local_authority(db):
    await seed_db()
    steps = [s for s in await seeded_steps(db) if s.authority.authority_name == CELL]
    assert len(steps) == 2
    for step in steps:
        for officer in ("Health Officer", "Civil Surgeon", "District Health Officer"):
            assert officer in step.action_description


async def test_maharashtra_rule_steps_say_who_the_rules_leave_out(db):
    await seed_db()
    steps = [s for s in await seeded_steps(db) if s.authority.authority_name in (HOSPITAL, CELL)]
    assert len(steps) == 4
    for step in steps:
        assert (
            "These rules do not apply to government or local authority hospitals (section 18 of the 1949 Act)."
        ) in step.action_description


async def test_maharashtra_records_step_covers_a_discharged_patient(db):
    await seed_db()
    first = of_pathway(await seeded_steps(db), "record_denial", "MH")[0]
    assert (
        "After discharge, ask under Regulation 1.3.2, which binds doctors: records within 72 hours."
    ) in first.action_description


async def test_records_letter_cites_the_72_hour_regulation(db):
    await seed_templates()
    body = (await db.execute(
        select(ComplaintTemplate.template_body)
        .where(ComplaintTemplate.template_id == "TEMPLATE_GRIEVANCE_HOSPITAL_001")
    )).scalar_one()
    assert "Regulation 1.3.2" in body and "72 hours" in body
    assert "which binds doctors" in body
    assert "7 days" not in body and "Charter" not in body


async def test_consumer_complaint_asserts_nothing_the_patient_did_not_say(db):
    await seed_templates()
    body = (await db.execute(
        select(ComplaintTemplate.template_body)
        .where(ComplaintTemplate.template_id == "TEMPLATE_CONSUMER_DISTRICT_001")
    )).scalar_one()
    for asserted in ("for consideration", "mental agony", "physical pain", "negligence on the part"):
        assert asserted not in body
    assert "[state what was paid" in body and "[describe only the harm or loss" in body


async def test_smoothing_is_told_to_leave_the_blanks(monkeypatch):
    prompts = []

    async def complete(messages, system_prompt, **kwargs):
        prompts.append(system_prompt)
        return "letter"

    monkeypatch.setattr(llm_service, "complete", complete)
    await TemplateService.smooth("[fill in]")
    assert "Keep every part in [square brackets] exactly as written" in prompts[0]


def test_filing_instructions_name_no_unlisted_website():
    draft = ComplaintDraft(
        draft_id="d", case_id="c", template_id="t", status="draft", variables_used={}, missing_variables=[],
        created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
    )
    template = SimpleNamespace(template_name="n", authority_name="District Consumer Disputes Redressal Commission")
    instructions = DraftService._to_detail_schema(draft, template).filing_instructions
    assert "registered post" in instructions and "edaakhil" not in instructions


async def test_example_replies_give_no_time_limit(db):
    for prompt in (await PromptService.get_active_prompt(db), SEED_PROMPT):
        assert '"deadline_days": null' in prompt
        assert "only if the retrieved context states it" in prompt
        assert '"deadline_days": 7' not in prompt


def test_a_step_with_no_limit_has_no_dates_and_is_never_overdue():
    step = EnforcementStep(deadline_days=None)
    progress = UserEnforcementProgress(status="pending", step_activated_at=datetime(2000, 1, 1, tzinfo=timezone.utc))
    assert EnforcementService.compute_deadline_fields(step, progress) == {
        "deadline_date": None, "days_remaining": None, "is_overdue": False,
    }


def test_query_step_accepts_no_limit():
    assert QueryStep(step_order=1, action="a", authority="b", deadline_days=None).deadline_days is None


@pytest.mark.parametrize(
    "grievance_type,state_code,limits,total",
    [
        ("discharge_denial", "MH", [None, 1, None], 1),
        ("record_denial", "MH", [None, None, None, None], None),
        ("record_denial", "KA", [3, None, None], 3),
    ],
    ids=["discharge", "no step has a limit", "national fallback"],
)
async def test_pathway_is_served_with_unlimited_steps(
    client, auth, case_of_a, grievance_type, state_code, limits, total
):
    await seed_db()
    r = await client.post(
        "/api/v1/enforce",
        json={"grievance_type": grievance_type, "state_code": state_code, "case_id": case_of_a},
        headers=auth("user-a"),
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert [s["deadline_days"] for s in body["steps"]] == limits
    assert body["estimated_resolution_days"] == total
    for step in body["steps"]:
        if step["deadline_days"] is None:
            assert (step["deadline_date"], step["days_remaining"], step["is_overdue"]) == (None, None, False)

    # finishing a step activates the next one, with a date only if that one has a limit
    r = await client.patch(
        f"/api/v1/cases/{case_of_a}/enforcement/steps/{body['steps'][0]['step_id']}",
        json={"status": "done"}, headers=auth("user-a"),
    )
    assert r.status_code == 200, r.text
    assert (r.json()["next_step_activated"]["deadline_date"] is None) == (limits[1] is None)


async def test_seeding_over_the_old_data_corrects_it_in_place(db, case_of_a):
    pathway = EnforcementPathway(
        pathway_name="Medical Records Denial — Maharashtra", grievance_type="record_denial", state_code="MH",
        applicable_laws=["Maharashtra Clinical Establishments Act"],
    )
    cell = EnforcementAuthority(authority_name="Hospital Internal Grievance Cell (MH)", authority_type="hospital")
    council = EnforcementAuthority(
        authority_name="Maharashtra Medical Council", authority_type="state_body",
        contact_info={"address": "MMC Office, Mumbai", "phone": None, "portal_url": "https://example.org"},
    )
    db.add_all([pathway, cell, council])
    await db.flush()
    old = [
        EnforcementStep(
            pathway_id=pathway.pathway_id, authority_id=authority.authority_id, step_order=order,
            action_description="Old action", deadline_days=days,
            legal_basis={"law": "Maharashtra Medical Council Act", "section": "Section X"},
        )
        for order, authority, days in [(1, cell, 7), (2, council, 30)]
    ]
    db.add_all(old)
    await db.flush()
    db.add_all([
        UserEnforcementProgress(case_id=case_of_a, step_id=old[0].step_id, status="done", notes="Sent by hand"),
        UserEnforcementProgress(case_id=case_of_a, step_id=old[1].step_id, status="pending"),
    ])
    await db.commit()
    pathway_id, old_ids = pathway.pathway_id, [s.step_id for s in old]

    async def progress_rows():
        result = await db.execute(select(
            UserEnforcementProgress.progress_id, UserEnforcementProgress.step_id,
            UserEnforcementProgress.status, UserEnforcementProgress.notes,
        ).order_by(UserEnforcementProgress.progress_id))
        return result.all()

    before = await progress_rows()

    await seed_db()
    await seed_db()

    steps = of_pathway(await seeded_steps(db), "record_denial", "MH")
    assert [s.step_order for s in steps] == [1, 2, 3, 4]
    assert [s.step_id for s in steps[:2]] == old_ids
    assert {s.pathway_id for s in steps} == {pathway_id}
    assert [s.deadline_days for s in steps] == [None] * 4
    assert [s.authority.authority_name for s in steps[:2]] == [HOSPITAL, CELL]
    assert steps[1].legal_basis == {"law": RULES, "section": "Rule 11-B(4)"}
    assert "Clinical Establishments" not in str(steps[0].pathway.applicable_laws)
    assert steps[2].authority.contact_info is None
    assert await progress_rows() == before
    pathways = (await db.execute(select(EnforcementPathway))).scalars().all()
    assert len(pathways) == len(PATHWAYS)
