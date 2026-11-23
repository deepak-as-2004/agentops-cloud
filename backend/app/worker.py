"""Background worker for processing async jobs via Redis."""
import asyncio
import json
import logging
import signal
import sys
import os

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.config import get_settings
from app.database import AsyncSessionLocal

logger = logging.getLogger("agentops.worker")
settings = get_settings()

# Graceful shutdown
_shutdown = asyncio.Event()


def handle_signal(*_):
    logger.info("Shutdown signal received")
    _shutdown.set()


async def process_job(job_data: dict):
    """Process a single background job."""
    job_type = job_data.get("type")
    logger.info("Processing job: %s", job_type)

    async with AsyncSessionLocal() as db:
        try:
            if job_type == "execute_agent":
                from app.engine.executor import execute_agent
                from app.models import Agent
                from sqlalchemy import select

                agent_id = job_data["agent_id"]
                org_id = job_data["org_id"]
                message = job_data["message"]
                user_id = job_data.get("user_id")

                result = await db.execute(
                    select(Agent).where(Agent.id == agent_id, Agent.org_id == org_id)
                )
                agent = result.scalar_one_or_none()
                if agent:
                    await execute_agent(agent, message, db, org_id, user_id)
                    await db.commit()
                    logger.info("Job completed: execute_agent for %s", agent_id)
                else:
                    logger.error("Agent not found: %s", agent_id)

            elif job_type == "index_document":
                logger.info("Document indexing job: %s", job_data.get("document_id"))
                # Placeholder for embedding generation
                pass

            else:
                logger.warning("Unknown job type: %s", job_type)

        except Exception:
            logger.exception("Job failed: %s", job_type)
            await db.rollback()


async def worker_loop():
    """Main worker loop — polls Redis for jobs."""
    import redis.asyncio as aioredis

    redis = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    logger.info("Worker started, listening on queue: agentops:jobs")

    try:
        while not _shutdown.is_set():
            try:
                # Block for up to 5 seconds waiting for a job
                result = await redis.blpop("agentops:jobs", timeout=5)
                if result:
                    _, raw = result
                    job_data = json.loads(raw)
                    await process_job(job_data)
            except asyncio.CancelledError:
                break
            except Exception:
                logger.exception("Worker error")
                await asyncio.sleep(2)
    finally:
        await redis.close()
        logger.info("Worker stopped")


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    asyncio.run(worker_loop())


if __name__ == "__main__":
    main()
