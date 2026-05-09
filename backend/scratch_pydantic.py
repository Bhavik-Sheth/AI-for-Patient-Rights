import asyncio
from datetime import datetime
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import sessionmaker
from app.models.db.case import Case
from app.models.schemas.case import CaseSummaryResponse, CaseListResponse

DATABASE_URL = "postgresql+asyncpg://nyaya:1234@localhost:5432/nyayaswasth"

engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

async def main():
    async with AsyncSessionLocal() as session:
        user_id = 'user_3DTXPI3HUXbe7PQDcFqoVwl8e63'
        result = await session.execute(select(Case).filter(Case.user_id == user_id).limit(1))
        case = result.scalars().first()
        
        if case:
            try:
                # Test Pydantic validation
                resp = CaseSummaryResponse.model_validate(case)
                print("Validated CaseSummaryResponse successfully!")
            except Exception as e:
                print("Error validating CaseSummaryResponse:", repr(e))
                
            try:
                # Test FastAPI's generic instantiation behavior
                cases_list = [case]
                # In FastAPI, it usually does response_model.model_validate(obj) 
                resp = CaseListResponse(cases=cases_list, total=1)
                print("Validated CaseListResponse successfully!")
            except Exception as e:
                print("Error validating CaseListResponse:", repr(e))

if __name__ == "__main__":
    asyncio.run(main())
