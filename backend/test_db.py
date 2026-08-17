import asyncio
from sqlalchemy.ext.asyncio import create_async_engine

DATABASE_URL = "postgresql+asyncpg://postgres:Ayushi@localhost:5432/ai_engineering_manager"

async def main():
    engine = create_async_engine(DATABASE_URL)
    async with engine.connect():
        print("[SUCCESS] Connected successfully using SQLAlchemy!")
    await engine.dispose()

asyncio.run(main())