import asyncio
import json
import uuid
import sys
import os
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

# Add backend to path to allow importing app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import AsyncSessionLocal
from app.models.db.enforcement_pathway import EnforcementPathway
from app.models.db.enforcement_step import EnforcementStep
from app.models.db.enforcement_authority import EnforcementAuthority

SEED_DATA = {
  "pathways": [
    {
      "pathway_name": "Medical Records Denial — National",
      "grievance_type": "record_denial",
      "state_code": None,
      "applicable_laws": ["Clinical Establishments Act 2010", "MoHFW Charter of Patient Rights"],
      "steps": [
        {
          "step_order": 1,
          "action_description": "Submit written complaint to hospital grievance cell",
          "authority_name": "Hospital Internal Grievance Cell",
          "authority_type": "hospital",
          "deadline_days": 7,
          "template_id": "TEMPLATE_GRIEVANCE_HOSPITAL_001",
          "legal_basis": {"law": "Clinical Establishments Act 2010", "section": "Section 12"},
          "contact_info": {"address": "Hospital administration desk", "phone": None, "portal_url": None},
          "jurisdiction_desc": "Internal complaint mechanism mandated for all registered hospitals"
        },
        {
          "step_order": 2,
          "action_description": "File complaint with State Medical Council if hospital does not respond",
          "authority_name": "State Medical Council",
          "authority_type": "state_body",
          "deadline_days": 30,
          "template_id": "TEMPLATE_GRIEVANCE_SMC_001",
          "legal_basis": {"law": "Indian Medical Council Act 1956", "section": "Section 20A"},
          "contact_info": {"address": "State Medical Council office", "phone": None, "portal_url": None},
          "jurisdiction_desc": "Regulates medical practitioners at the state level"
        },
        {
          "step_order": 3,
          "action_description": "File consumer complaint at District Consumer Forum",
          "authority_name": "District Consumer Disputes Redressal Commission",
          "authority_type": "central_body",
          "deadline_days": 90,
          "template_id": "TEMPLATE_CONSUMER_DISTRICT_001",
          "legal_basis": {"law": "Consumer Protection Act 2019", "section": "Section 35"},
          "contact_info": {"address": "District Consumer Forum", "phone": None, "portal_url": "https://edaakhil.nic.in"},
          "jurisdiction_desc": "Hears complaints related to deficiency in services"
        }
      ]
    },
    {
      "pathway_name": "Medical Records Denial — Maharashtra",
      "grievance_type": "record_denial",
      "state_code": "MH",
      "applicable_laws": ["Maharashtra Clinical Establishments Act", "MoHFW Charter of Patient Rights"],
      "steps": [
        {
          "step_order": 1,
          "action_description": "Submit written complaint to hospital grievance cell",
          "authority_name": "Hospital Internal Grievance Cell (MH)",
          "authority_type": "hospital",
          "deadline_days": 7,
          "template_id": "TEMPLATE_GRIEVANCE_HOSPITAL_001",
          "legal_basis": {"law": "Clinical Establishments Act", "section": "Section 12"},
          "contact_info": {"address": "Hospital administration desk", "phone": None, "portal_url": None},
          "jurisdiction_desc": "Internal complaint mechanism"
        },
        {
          "step_order": 2,
          "action_description": "File complaint with Maharashtra Medical Council",
          "authority_name": "Maharashtra Medical Council",
          "authority_type": "state_body",
          "deadline_days": 30,
          "template_id": "TEMPLATE_GRIEVANCE_SMC_001",
          "legal_basis": {"law": "Maharashtra Medical Council Act", "section": "Section X"},
          "contact_info": {"address": "MMC Office, Mumbai", "phone": None, "portal_url": "https://maharashtramedicalcouncil.in"},
          "jurisdiction_desc": "Regulates medical practitioners in Maharashtra"
        }
      ]
    }
  ]
}

async def seed_db():
    async with AsyncSessionLocal() as session:
        for pathway_data in SEED_DATA["pathways"]:
            # Check if pathway exists
            query = select(EnforcementPathway).filter(
                EnforcementPathway.pathway_name == pathway_data["pathway_name"],
                EnforcementPathway.state_code == pathway_data["state_code"]
            )
            result = await session.execute(query)
            existing_pathway = result.scalars().first()

            if existing_pathway:
                print(f"Pathway '{pathway_data['pathway_name']}' already exists. Skipping.")
                continue

            print(f"Creating pathway: {pathway_data['pathway_name']}")
            
            pathway = EnforcementPathway(
                pathway_name=pathway_data["pathway_name"],
                grievance_type=pathway_data["grievance_type"],
                state_code=pathway_data["state_code"],
                applicable_laws=pathway_data["applicable_laws"]
            )
            session.add(pathway)
            await session.flush() # To get pathway_id if needed, though we use python uuid

            for step_data in pathway_data["steps"]:
                # Check or create authority
                auth_query = select(EnforcementAuthority).filter(EnforcementAuthority.authority_name == step_data["authority_name"])
                auth_result = await session.execute(auth_query)
                authority = auth_result.scalars().first()

                if not authority:
                    authority = EnforcementAuthority(
                        authority_name=step_data["authority_name"],
                        authority_type=step_data["authority_type"],
                        contact_info=step_data["contact_info"],
                        jurisdiction_desc=step_data.get("jurisdiction_desc")
                    )
                    session.add(authority)
                    await session.flush()

                # Create step
                step = EnforcementStep(
                    pathway_id=pathway.pathway_id,
                    authority_id=authority.authority_id,
                    step_order=step_data["step_order"],
                    action_description=step_data["action_description"],
                    deadline_days=step_data["deadline_days"],
                    template_id=step_data.get("template_id"),
                    legal_basis=step_data.get("legal_basis")
                )
                session.add(step)

        await session.commit()
        print("Seed complete.")

if __name__ == "__main__":
    asyncio.run(seed_db())
