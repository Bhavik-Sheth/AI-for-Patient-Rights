import asyncio
import json
import sys
import os
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import AsyncSessionLocal
from app.models.db.complaint_template import ComplaintTemplate

SEED_TEMPLATES = [
    {
        "template_id": "TEMPLATE_GRIEVANCE_HOSPITAL_001",
        "template_name": "Hospital Grievance Cell Complaint",
        "authority_name": "Hospital Internal Grievance Cell",
        "grievance_type": "record_denial",
        "state_code": None,
        "description": "Use this to formally request medical records or raise a grievance directly with the hospital administration.",
        "required_variables": [
            {"key": "patient_name", "label": "Your full name", "type": "text", "required": True},
            {"key": "patient_address", "label": "Your address", "type": "text", "required": True},
            {"key": "hospital_name", "label": "Hospital name", "type": "text", "required": True},
            {"key": "hospital_address", "label": "Hospital address", "type": "text", "required": False},
            {"key": "date_of_incident", "label": "Date of incident", "type": "date", "required": True},
            {"key": "complaint_description", "label": "Describe what happened", "type": "textarea", "required": True},
            {"key": "relief_sought", "label": "What outcome do you want?", "type": "textarea", "required": True}
        ],
        "template_body": """To,
The Grievance Officer
{{hospital_name}}
{% if hospital_address %}{{hospital_address}}{% endif %}

Subject: Formal Complaint Regarding Denial of Medical Records

Dear Sir/Madam,

I, {{patient_name}}, residing at {{patient_address}}, am writing to formally lodge a complaint regarding an incident that occurred on {{date_of_incident}} at your facility.

{{complaint_description}}

As per the Charter of Patient Rights issued by the Ministry of Health and Family Welfare (MoHFW) and the Clinical Establishments Act, patients have a right to access their medical records and discharge summaries. The denial of these documents constitutes a violation of these rights and a deficiency in service.

Therefore, I request the following relief:
{{relief_sought}}

I kindly request you to acknowledge receipt of this letter and take immediate action. I look forward to hearing from you within 7 days.

Sincerely,
{{patient_name}}
"""
    },
    {
        "template_id": "TEMPLATE_GRIEVANCE_SMC_001",
        "template_name": "State Medical Council Complaint",
        "authority_name": "State Medical Council",
        "grievance_type": "record_denial",
        "state_code": None,
        "description": "File a formal complaint against a registered medical practitioner with the State Medical Council for professional misconduct.",
        "required_variables": [
            {"key": "patient_name", "label": "Your full name", "type": "text", "required": True},
            {"key": "patient_address", "label": "Your address", "type": "text", "required": True},
            {"key": "doctor_name", "label": "Name of the Doctor", "type": "text", "required": True},
            {"key": "hospital_name", "label": "Hospital name", "type": "text", "required": True},
            {"key": "date_of_incident", "label": "Date of incident", "type": "date", "required": True},
            {"key": "complaint_description", "label": "Detailed description of misconduct", "type": "textarea", "required": True},
            {"key": "relief_sought", "label": "Requested disciplinary action", "type": "textarea", "required": True}
        ],
        "template_body": """To,
The Registrar,
State Medical Council

Subject: Complaint of Professional Misconduct against Dr. {{doctor_name}}

Dear Sir/Madam,

I, {{patient_name}}, residing at {{patient_address}}, wish to file a formal complaint of professional misconduct against Dr. {{doctor_name}}, practicing at {{hospital_name}}.

The details of the incident, which occurred on {{date_of_incident}}, are as follows:
{{complaint_description}}

This conduct violates the code of medical ethics laid down under the Indian Medical Council (Professional Conduct, Etiquette and Ethics) Regulations, 2002.

I kindly request the Council to investigate this matter and:
{{relief_sought}}

Please find attached copies of relevant documents and correspondence. I request you to acknowledge receipt and initiate proceedings at the earliest.

Yours faithfully,
{{patient_name}}
"""
    },
    {
        "template_id": "TEMPLATE_CONSUMER_DISTRICT_001",
        "template_name": "District Consumer Forum Complaint",
        "authority_name": "District Consumer Disputes Redressal Commission",
        "grievance_type": "negligence",
        "state_code": None,
        "description": "Draft a complaint to file before the District Consumer Forum for deficiency in medical services.",
        "required_variables": [
            {"key": "patient_name", "label": "Your full name", "type": "text", "required": True},
            {"key": "patient_address", "label": "Your address", "type": "text", "required": True},
            {"key": "opposite_party_name", "label": "Name of Hospital/Doctor", "type": "text", "required": True},
            {"key": "opposite_party_address", "label": "Address of Hospital/Doctor", "type": "text", "required": True},
            {"key": "date_of_incident", "label": "Date of incident", "type": "date", "required": True},
            {"key": "complaint_description", "label": "Detailed description of the deficiency in service", "type": "textarea", "required": True},
            {"key": "relief_sought", "label": "Compensation amount and relief sought", "type": "textarea", "required": True}
        ],
        "template_body": """BEFORE THE DISTRICT CONSUMER DISPUTES REDRESSAL COMMISSION

COMPLAINT UNDER SECTION 35 OF THE CONSUMER PROTECTION ACT, 2019

BETWEEN:
{{patient_name}}
Residing at: {{patient_address}}
... (Complainant)

AND

{{opposite_party_name}}
Address: {{opposite_party_address}}
... (Opposite Party)

MOST RESPECTFULLY SHOWETH:

1. That the Complainant availed the medical services of the Opposite Party on {{date_of_incident}} for consideration.
2. That during the course of the treatment, the Opposite Party was deficient in providing services. The facts are detailed below:
{{complaint_description}}

3. That due to the aforementioned deficiency in service and negligence on the part of the Opposite Party, the Complainant suffered significant mental agony, physical pain, and financial loss.

PRAYER:
In view of the facts stated above, it is most respectfully prayed that this Hon'ble Commission may be pleased to:
{{relief_sought}}

Place: 
Date: 

COMPLAINANT
{{patient_name}}
"""
    }
]

async def seed_templates():
    async with AsyncSessionLocal() as session:
        for t_data in SEED_TEMPLATES:
            query = select(ComplaintTemplate).filter(ComplaintTemplate.template_id == t_data["template_id"])
            result = await session.execute(query)
            existing = result.scalars().first()

            if existing:
                print(f"Template {t_data['template_id']} already exists. Updating...")
                existing.template_name = t_data["template_name"]
                existing.authority_name = t_data["authority_name"]
                existing.grievance_type = t_data["grievance_type"]
                existing.state_code = t_data["state_code"]
                existing.description = t_data["description"]
                existing.required_variables = t_data["required_variables"]
                existing.template_body = t_data["template_body"]
            else:
                print(f"Creating template {t_data['template_id']}...")
                template = ComplaintTemplate(**t_data)
                session.add(template)

        await session.commit()
        print("Template seeding complete.")

if __name__ == "__main__":
    asyncio.run(seed_templates())
