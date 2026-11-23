import os
import sys
import selectors
import asyncio
import uvicorn
from app.config import get_settings

settings = get_settings()

host = os.environ.get("HOST", settings.HOST)
port = int(os.environ.get("PORT", str(settings.PORT)))


async def main():
    config = uvicorn.Config(
        "main:app",
        host=host,
        port=port,
        loop="none",
        log_level="info",
        access_log=False,
    )
    server = uvicorn.Server(config)
    await server.serve()


if __name__ == "__main__":
    print(f"Starting AgentOps Cloud server on {host}:{port} ({settings.ENVIRONMENT})")
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        loop = asyncio.SelectorEventLoop(selectors.SelectSelector())
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(main())
        finally:
            loop.close()
    else:
        asyncio.run(main())
