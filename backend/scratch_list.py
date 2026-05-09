import asyncio
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.future import select
from sqlalchemy import desc, func
from sqlalchemy.orm import sessionmaker
from app.models.db.case import Case

DATABASE_URL = "postgresql+asyncpg://nyaya:1234@localhost:5432/nyayaswasth"

engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

async def main():
    async with AsyncSessionLocal() as session:
        user_id = 'user_3DTXPI3HUXbe7PQDcFqoVwl8e63'
        
        query = select(Case).filter(Case.user_id == user_id)
        
        total_query = select(func.count()).select_from(query.subquery())
        total = await session.scalar(total_query)
        
        query = query.order_by(desc(Case.last_activity)).limit(10).offset(0)
        result = await session.execute(query)
        cases = result.scalars().all()
        
        print(f"Total: {total}, Cases count: {len(cases)}")
        for c in cases:
            print(f"- {c.case_id} ({c.name})")

if __name__ == "__main__":
    asyncio.run(main())
