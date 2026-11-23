import asyncio
import sys
from sqlalchemy import text

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from app.database import AsyncSessionLocal


async def update_models():
    async with AsyncSessionLocal() as s:
        await s.execute(text("UPDATE agents SET model_name = 'gemini-3.8-flash'"))
        await s.commit()
        print("Successfully updated all agents to gemini-3.8-flash")


if __name__ == "__main__":
    asyncio.run(update_models())
