"""Milestone 2 — Automated Tests for Production Configuration & Security Hardening."""
import sys
import os
import asyncio
import pytest
import httpx
from pydantic import ValidationError

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.config import Settings
from main import app


def test_production_settings_rejects_default_secret():
    """Verify that in production mode, default or weak secret keys are rejected."""
    with pytest.raises(ValidationError) as exc_info:
        Settings(
            ENVIRONMENT="production",
            SECRET_KEY="dev-secret-key-change-in-production",
            DEBUG=False,
            CORS_ORIGINS=["https://app.agentops.dev"],
        )
    assert "SECRET_KEY must be a cryptographically secure random string" in str(exc_info.value)


def test_production_settings_rejects_short_secret():
    """Verify that secrets shorter than 32 characters are rejected in production."""
    with pytest.raises(ValidationError) as exc_info:
        Settings(
            ENVIRONMENT="production",
            SECRET_KEY="too-short-secret-key-12345",
            DEBUG=False,
            CORS_ORIGINS=["https://app.agentops.dev"],
        )
    assert "at least 32 characters" in str(exc_info.value)


def test_production_settings_rejects_wildcard_cors():
    """Verify that wildcard CORS is rejected in production."""
    with pytest.raises(ValidationError) as exc_info:
        Settings(
            ENVIRONMENT="production",
            SECRET_KEY="a" * 48,
            DEBUG=False,
            CORS_ORIGINS=["*"],
        )
    assert "Wildcard '*' is strictly forbidden" in str(exc_info.value)


def test_production_settings_rejects_debug_mode():
    """Verify that DEBUG=True is strictly rejected in production."""
    with pytest.raises(ValidationError) as exc_info:
        Settings(
            ENVIRONMENT="production",
            SECRET_KEY="a" * 48,
            DEBUG=True,
            CORS_ORIGINS=["https://app.agentops.dev"],
        )
    assert "DEBUG mode must be disabled in production" in str(exc_info.value)


def test_database_url_normalization():
    """Verify that cloud provider postgres:// and postgresql:// are mapped to postgresql+psycopg://."""
    s1 = Settings(DATABASE_URL="postgres://user:pass@ep-cloud.neon.tech/db")
    assert s1.DATABASE_URL.startswith("postgresql+psycopg://")

    s2 = Settings(DATABASE_URL="postgresql://user:pass@db.supabase.co:5432/db")
    assert s2.DATABASE_URL.startswith("postgresql+psycopg://")


def test_cors_origins_comma_separated_parsing():
    """Verify that comma-separated string for CORS_ORIGINS is parsed into a list."""
    s = Settings(CORS_ORIGINS="https://app.vercel.app, https://admin.vercel.app")
    assert s.CORS_ORIGINS == ["https://app.vercel.app", "https://admin.vercel.app"]


@pytest.mark.asyncio
async def test_health_and_readiness_endpoints():
    """Verify liveness (/health) and readiness (/ready) endpoints."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # Liveness
        h = await client.get("/health")
        assert h.status_code == 200
        assert h.json()["status"] == "healthy"

        # Readiness
        r = await client.get("/ready")
        assert r.status_code == 200
        assert r.json()["status"] == "ready"
        assert r.json()["database"] == "connected"


@pytest.mark.asyncio
async def test_request_size_limit_middleware():
    """Verify that oversized requests are rejected with HTTP 413."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # Send a request with a header indicating Content-Length > 15MB
        headers = {"Content-Length": str(20 * 1024 * 1024)}
        resp = await client.post("/health", headers=headers, content=b"")
        assert resp.status_code == 413
        assert "Request entity too large" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_rate_limiter_in_memory_behavior():
    """Verify that rate limiter throttles excessive requests."""
    from app.services.rate_limiter import check_rate_limit

    key = "test:unit_throttle"
    # Allow 3 requests in 10 seconds
    for _ in range(3):
        allowed, retry_after = await check_rate_limit(key, max_requests=3, window_seconds=10)
        assert allowed is True

    # 4th request must be denied
    allowed, retry_after = await check_rate_limit(key, max_requests=3, window_seconds=10)
    assert allowed is False
    assert retry_after > 0
