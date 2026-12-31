import asyncio
import sys
import os
from sqlalchemy.future import select

# Add backend to path to allow importing app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import AsyncSessionLocal
from app.models.db.enforcement_pathway import EnforcementPathway
from app.models.db.enforcement_step import EnforcementStep
from app.models.db.enforcement_authority import EnforcementAuthority

# Every statement below comes from a source listed in sources/manifest.json. Do not add a time limit,
# phone number or address that one of those sources does not give.
RULES = "Maharashtra Nursing Homes Registration (Amendment) Rules, 2021"
ACT_1949 = "Maharashtra Nursing Homes Registration Act, 1949"
ETHICS = "Indian Medical Council (Professional Conduct, Etiquette and Ethics) Regulations, 2002"
CPA = "Consumer Protection Act, 2019"

HOSPITAL = "Hospital or Nursing Home"
CELL = "Grievance Redressal Cell of the Local Supervising Authority"
DOCTOR = "Treating Doctor or Hospital"
MMC = "Maharashtra Medical Council"
SMC = "State Medical Council"
COMMISSION = "District Consumer Disputes Redressal Commission"

# name: (authority_type, jurisdiction_desc)
AUTHORITIES = {
    HOSPITAL: ("hospital", "Nursing homes and hospitals in Maharashtra under the Maharashtra Nursing Homes "
               "Registration Act, 1949. The Act does not apply to those run by the Government, a local "
               "authority or a body the State Government has approved for this (section 18)."),
    CELL: ("state_body", "Complaints of violations of the rights of patients of nursing homes registered "
           "under the Maharashtra Nursing Homes Registration Act, 1949 (rule 11-B)."),
    DOCTOR: ("hospital", "The regulations bind registered medical practitioners (doctors)."),
    MMC: ("state_body", "Complaints of professional misconduct by a registered medical practitioner."),
    SMC: ("state_body", "Complaints of professional misconduct by a registered medical practitioner."),
    COMMISSION: ("central_body", "Consumer complaints about services. A service given free of charge is "
                 "not covered (section 2(42))."),
}

NOT_GOVERNMENT = "These rules do not apply to government or local authority hospitals (section 18 of the 1949 Act)."

CELL_STEP = (
    "Complain to the grievance redressal cell set up by the local supervising authority: the Health "
    "Officer in a Municipal Corporation or Cantonment area, the District Civil Surgeon in a Municipal "
    "Council area, and the District Health Officer of the Zilla Parishad elsewhere (section 2(2) of the "
    "1949 Act). A hearing is to be given within 24 hours of receiving the complaint if the patient is "
    "under treatment, and within one month in other cases (rule 11-B(4)). The hospital must display the "
    "contact numbers of the authority and the cell (rule 11-B(5)). " + NOT_GOVERNMENT
)

CONSUMER_STEP = {
    "authority_name": COMMISSION,
    "action_description": (
        "File a consumer complaint about the deficiency in service with the District Consumer Disputes "
        "Redressal Commission (section 35). File within two years from the date the cause of action "
        "arose; a later complaint needs sufficient cause, with the Commission's reasons recorded "
        "(section 69). A consumer complaint does not cover services given free of charge (section 2(42))."
    ),
    "deadline_days": None,
    "template_id": "TEMPLATE_CONSUMER_DISTRICT_001",
    "legal_basis": {"law": CPA, "section": "Sections 35 and 69"},
}

# Steps are in order: the first is step_order 1. deadline_days is None where the law sets no limit.
PATHWAYS = [
    {
        "pathway_name": "Discharge Held for Unpaid Bills — Maharashtra",
        "grievance_type": "discharge_denial",
        "state_code": "MH",
        "applicable_laws": [RULES, ACT_1949, CPA],
        "steps": [
            {
                "authority_name": HOSPITAL,
                "action_description": (
                    "Ask for discharge, telling the hospital that no patient shall be detained by hospitals "
                    "for non-payment of bills (rule 11-M). Write your complaint in the complaint register "
                    "kept at the reception counter (rule 11-Q(d)). You are still responsible for settling "
                    "the bill (rule 11-Q(j)). " + NOT_GOVERNMENT
                ),
                "deadline_days": None,
                "template_id": None,
                "legal_basis": {"law": RULES, "section": "Rules 11-M and 11-Q(d)"},
            },
            {
                "authority_name": CELL,
                "action_description": CELL_STEP,
                "deadline_days": 1,
                "template_id": None,
                "legal_basis": {"law": RULES, "section": "Rule 11-B(4)"},
            },
            CONSUMER_STEP,
        ],
    },
    {
        "pathway_name": "Medical Records Denial — Maharashtra",
        "grievance_type": "record_denial",
        "state_code": "MH",
        "applicable_laws": [RULES, ACT_1949, ETHICS, CPA],
        "steps": [
            {
                "authority_name": HOSPITAL,
                "action_description": (
                    "Ask the hospital in writing for the clinical records. The patient, or a person the "
                    "patient authorises, has a right of access to them at all times during admission, and "
                    "photocopies of indoor papers are to be made available on demand (rule 11-Q(g)). "
                    + NOT_GOVERNMENT + " After discharge, ask under Regulation 1.3.2, which binds doctors: "
                    "records within 72 hours."
                ),
                "deadline_days": None,
                "template_id": "TEMPLATE_GRIEVANCE_HOSPITAL_001",
                "legal_basis": {"law": RULES, "section": "Rule 11-Q(g)"},
            },
            {
                "authority_name": CELL,
                "action_description": CELL_STEP,
                "deadline_days": None,
                "template_id": None,
                "legal_basis": {"law": RULES, "section": "Rule 11-B(4)"},
            },
            {
                "authority_name": MMC,
                "action_description": (
                    "Complain to the Maharashtra Medical Council about the doctor concerned (Regulation 8.2). "
                    "Records asked for are to be issued within 72 hours (Regulation 1.3.2). Regulation 7.2 "
                    "treats as misconduct a doctor not keeping indoor patients' records for three years and "
                    "refusing to provide them within 72 hours of a request."
                ),
                "deadline_days": None,
                "template_id": "TEMPLATE_GRIEVANCE_SMC_001",
                "legal_basis": {"law": ETHICS, "section": "Regulations 1.3.2, 7.2 and 8.2"},
            },
            CONSUMER_STEP,
        ],
    },
    {
        "pathway_name": "Medical Records Denial — National",
        "grievance_type": "record_denial",
        "state_code": None,
        "applicable_laws": [ETHICS, CPA],
        "steps": [
            {
                "authority_name": DOCTOR,
                "action_description": (
                    "Give the treating doctor or the hospital a written request for the medical records and "
                    "keep proof of the date. Under Regulation 1.3.2, which binds doctors, the request is to "
                    "be acknowledged and the documents issued within 72 hours."
                ),
                "deadline_days": 3,
                "template_id": "TEMPLATE_GRIEVANCE_HOSPITAL_001",
                "legal_basis": {"law": ETHICS, "section": "Regulation 1.3.2"},
            },
            {
                "authority_name": SMC,
                "action_description": (
                    "Complain to the State Medical Council about the doctor concerned: any complaint of "
                    "professional misconduct can be brought before the appropriate Medical Council "
                    "(Regulation 8.2)."
                ),
                "deadline_days": None,
                "template_id": "TEMPLATE_GRIEVANCE_SMC_001",
                "legal_basis": {"law": ETHICS, "section": "Regulation 8.2"},
            },
            CONSUMER_STEP,
        ],
    },
]


async def seed_db():
    """Create the pathways, or correct existing ones in place so that users' progress rows stay linked."""
    async with AsyncSessionLocal() as session:
        authorities = {}
        for name, (authority_type, jurisdiction_desc) in AUTHORITIES.items():
            result = await session.execute(
                select(EnforcementAuthority).filter(EnforcementAuthority.authority_name == name)
            )
            authority = result.scalars().first()
            if not authority:
                authority = EnforcementAuthority(authority_name=name)
                session.add(authority)
            authority.authority_type = authority_type
            authority.jurisdiction_desc = jurisdiction_desc
            authority.contact_info = None  # no listed source gives a verified phone number or address
            authorities[name] = authority
        await session.flush()

        for data in PATHWAYS:
            result = await session.execute(
                select(EnforcementPathway).filter(
                    EnforcementPathway.pathway_name == data["pathway_name"],
                    EnforcementPathway.state_code == data["state_code"],
                )
            )
            pathway = result.scalars().first()
            if not pathway:
                pathway = EnforcementPathway(pathway_name=data["pathway_name"], state_code=data["state_code"])
                session.add(pathway)
            pathway.grievance_type = data["grievance_type"]
            pathway.applicable_laws = data["applicable_laws"]
            await session.flush()

            result = await session.execute(
                select(EnforcementStep).filter(EnforcementStep.pathway_id == pathway.pathway_id)
            )
            existing = {step.step_order: step for step in result.scalars().all()}
            for order, step_data in enumerate(data["steps"], start=1):
                step = existing.get(order)
                if not step:
                    step = EnforcementStep(pathway_id=pathway.pathway_id, step_order=order)
                    session.add(step)
                step.authority_id = authorities[step_data["authority_name"]].authority_id
                for field in ("action_description", "deadline_days", "template_id", "legal_basis"):
                    setattr(step, field, step_data[field])

        await session.commit()
        print("Seed complete.")

if __name__ == "__main__":
    asyncio.run(seed_db())
