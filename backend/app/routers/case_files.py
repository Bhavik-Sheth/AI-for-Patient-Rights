"""Case files: a signed-in user's saved cases, each one exactly as the app sent it (CA-1, CA-4)."""
import math
import re

from fastapi import APIRouter, Depends, HTTPException, Path, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.access import case_owner
from app.agent.contract import CaseFile
from app.database import get_db
from app.dependencies import UserAuth, require_auth
from app.models.db.case import Case

router = APIRouter(tags=["case_files"])

UUID = r"^[0-9a-fA-F]{8}-([0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}$"
NOT_FOUND = HTTPException(status_code=404, detail="Case not found")
# What a text column cannot hold: NUL, and half of a surrogate pair
_UNSTORABLE = re.compile("[\x00\ud800-\udfff]")


class SaveCaseFile(BaseModel):
    base_version: int = Field(ge=0, lt=2**31 - 1)  # 0 creates
    case: CaseFile


async def writer(case_id: str, user: UserAuth = Depends(require_auth), db: AsyncSession = Depends(get_db)) -> str:
    """The caller's ID, for a case that is theirs or does not exist yet.

    A dependency, so another user's case gives 404 even when the body is bad.
    """
    row = (await db.execute(select(Case.user_id).where(Case.case_id == case_id))).first()
    if row and row.user_id != user.user_id:
        raise NOT_FOUND
    return user.user_id


@router.get("")
async def list_case_files(user: UserAuth = Depends(require_auth), db: AsyncSession = Depends(get_db)):
    rows = await db.execute(
        select(
            Case.case_id,
            func.coalesce(Case.case_file["title"].astext, "").label("title"),
            Case.file_version.label("version"),
            Case.last_activity.label("updated_at"),
        )
        .where(Case.user_id == user.user_id, Case.case_file.is_not(None))
        .order_by(Case.last_activity.desc())
    )
    return {"case_files": [dict(row) for row in rows.mappings()]}


@router.get("/{case_id}")
async def get_case_file(case: Case = Depends(case_owner)):
    if case.case_file is None:  # made by the older case routes, and never saved as a file
        raise NOT_FOUND
    return {"version": case.file_version, "case": case.case_file}


@router.put("/{case_id}")
async def save_case_file(
    body: SaveCaseFile,
    request: Request,
    case_id: str = Path(pattern=UUID),
    user_id: str = Depends(writer),
    db: AsyncSession = Depends(get_db),
):
    if body.case.case_id != case_id:
        raise _invalid("case_id", "case_id differs from the one in the path")
    # Stored as sent, not as the model read it: that would drop fields it does not know
    sent = (await request.json())["case"]
    if not _storable(sent):
        raise _invalid(None, "Holds a character or number that cannot be stored")

    facts, version = body.case.facts, body.base_version + 1
    columns = dict(
        case_file=sent,
        file_version=version,
        # For the older case routes
        name=body.case.title or "New Case",
        state_code=facts.state_code,
        hospital_type=facts.hospital_type,
        grievance_type=facts.situation,
    )
    mine = (Case.case_id == case_id, Case.user_id == user_id)

    saved = None
    if body.base_version == 0:
        saved = await db.scalar(
            insert(Case)
            .values(case_id=case_id, user_id=user_id, **columns)
            .on_conflict_do_nothing(index_elements=[Case.case_id])
            .returning(Case.case_id)
        )
    if saved is None:
        # This also takes the first file of a case the older routes made, which is at version 0.
        # The version is checked and raised in one statement, so two saves cannot both win.
        saved = await db.scalar(
            update(Case)
            .where(*mine, Case.file_version == body.base_version)
            .values(**columns)
            .returning(Case.case_id)
        )
    if saved is None:
        current = await db.scalar(select(Case.file_version).where(*mine))
        if current is None:
            raise NOT_FOUND
        raise HTTPException(status_code=409, detail={"code": "version_conflict", "version": current})
    await db.commit()
    return {"version": version}


def _invalid(field: str | None, message: str) -> RequestValidationError:
    loc = ("body", "case", field) if field else ("body", "case")
    return RequestValidationError([{"type": "value_error", "loc": loc, "msg": message}])


def _storable(value) -> bool:
    """False for what the database cannot hold: its error would quote the case in the server's log."""
    if isinstance(value, dict):
        return all(_storable(item) for pair in value.items() for item in pair)
    if isinstance(value, list):
        return all(map(_storable, value))
    if isinstance(value, float):
        return math.isfinite(value)
    return not (isinstance(value, str) and _UNSTORABLE.search(value))
