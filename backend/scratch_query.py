import asyncio
import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import sessionmaker
from app.models.db.case import Case

DATABASE_URL = "postgresql+asyncpg://nyaya:1234@localhost:5432/nyayaswasth"

engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

async def main():
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Case))
        cases = result.scalars().all()
        for case in cases:
            print(f"Case ID: {case.case_id}, User ID: '{case.user_id}', Name: {case.name}, Status: {case.status}")

if __name__ == "__main__":
    asyncio.run(main())
