"""AgentOps Cloud — FastAPI application."""
import sys
import asyncio
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import time
import logging
import uuid

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.api import auth, organizations, agents, executions, workflows, knowledge, monitoring

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("agentops")

settings = get_settings()


# ── Lifespan event handler ──

@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.database import engine, Base
    from app.models import (  # noqa: ensure all models are imported
        User, Organization, Membership, Agent, AgentVersion,
        Execution, ExecutionStep, Ticket, Workflow, WorkflowRun,
        KnowledgeDocument, KnowledgeChunk, AuditLog, UsageRecord,
    )
    async with engine.begin() as conn:
        await conn.execute(
            __import__('sqlalchemy').text("CREATE EXTENSION IF NOT EXISTS vector")
        )
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables initialized")
    yield


# ── Create FastAPI app ──

enable_docs = settings.ENABLE_DOCS and (settings.DEBUG or settings.ENVIRONMENT != "production")

app = FastAPI(
    title="AgentOps Cloud",
    description="Enterprise AI Agent Deployment Platform",
    version="1.0.0",
    docs_url="/docs" if enable_docs else None,
    redoc_url="/redoc" if enable_docs else None,
    openapi_url="/openapi.json" if enable_docs else None,
    lifespan=lifespan,
)

# ── CORS ──

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "Origin", "X-Requested-With"],
    expose_headers=["X-Request-ID", "X-Response-Time"],
    max_age=600,
)


# ── Global Request Size & Security Middleware ──

@app.middleware("http")
async def limit_request_size(request: Request, call_next):
    """Enforce request body size limits to prevent memory exhaustion."""
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > settings.MAX_REQUEST_BODY_BYTES:
                limit_mb = settings.MAX_REQUEST_BODY_BYTES // (1024 * 1024)
                return JSONResponse(
                    status_code=413,
                    content={"detail": f"Request entity too large. Maximum allowed body size is {limit_mb}MB."},
                )
        except ValueError:
            pass
    return await call_next(request)


# ── Request ID middleware ──

@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request_id = str(uuid.uuid4())[:8]
    start = time.perf_counter()

    response = await call_next(request)

    elapsed = round((time.perf_counter() - start) * 1000, 1)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Response-Time"] = f"{elapsed}ms"

    logger.info(
        "%s %s %s %sms",
        request.method, request.url.path, response.status_code, elapsed,
    )
    return response


# ── Health, Readiness, and root endpoints ──

@app.get("/")
async def root():
    return {
        "project": "AgentOps Cloud",
        "status": "running",
        "message": "Enterprise AI Platform is active",
        "version": "1.0.0",
        "environment": settings.ENVIRONMENT,
    }


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "agentops-backend"}


@app.get("/ready")
async def readiness():
    """Readiness probe to verify database connectivity."""
    from app.database import engine
    try:
        async with engine.connect() as conn:
            await conn.execute(__import__('sqlalchemy').text("SELECT 1"))
        return {"status": "ready", "database": "connected"}
    except Exception as exc:
        logger.error("Readiness check failed: %s", exc)
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "database": "disconnected", "error": "Database unavailable"},
        )


# ── Register routers ──

app.include_router(auth.router)
app.include_router(organizations.router)
app.include_router(agents.router)
app.include_router(executions.router)
app.include_router(workflows.router)
app.include_router(knowledge.router)
app.include_router(monitoring.router)


# ── Global exception handler ──

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )



