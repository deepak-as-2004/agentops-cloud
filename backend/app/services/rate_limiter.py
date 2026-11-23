
"""AgentOps Cloud — Redis-backed rate limiter with in-memory fallback."""

import asyncio
import logging
import math
import time
from typing import Callable

import certifi
from fastapi import HTTPException, Request, status

from app.config import get_settings


logger = logging.getLogger("agentops.rate_limiter")
settings = get_settings()

# In-memory storage fallback: key -> list of timestamps
_memory_store: dict[str, list[float]] = {}
_memory_lock = asyncio.Lock()

# Cached Redis client
_redis_client = None
_redis_checked = False
_redis_init_lock = asyncio.Lock()


async def get_redis():
    """Initialize the Redis client and verify connectivity."""
    global _redis_client, _redis_checked

    if _redis_checked:
        return _redis_client

    async with _redis_init_lock:
        if _redis_checked:
            return _redis_client

        client = None

        try:
            import redis.asyncio as aioredis

            redis_options = {
                "decode_responses": True,
                "socket_timeout": 5.0,
                "socket_connect_timeout": 5.0,
            }

            # Use verified TLS for managed Redis services such as Upstash.
            if settings.REDIS_URL.startswith("rediss://"):
                redis_options["ssl_ca_certs"] = certifi.where()
                redis_options["ssl_cert_reqs"] = "required"

            client = aioredis.from_url(
                settings.REDIS_URL,
                **redis_options,
            )

            await client.ping()

            _redis_client = client

            logger.info(
                "Connected to Redis for distributed rate limiting"
            )

        except Exception as exc:
            logger.warning(
                "Redis unavailable for rate limiting (%s). "
                "Falling back to in-memory sliding window.",
                type(exc).__name__,
            )

            if client is not None:
                try:
                    await client.aclose()
                except Exception:
                    pass

            _redis_client = None

        finally:
            _redis_checked = True

    return _redis_client


def get_client_identifier(request: Request, scope: str = "ip") -> str:
    """Return a client identifier for rate limiting."""

    if scope == "ip":
        forwarded = request.headers.get("x-forwarded-for")

        if forwarded:
            ip = forwarded.split(",")[0].strip()
        elif request.client and request.client.host:
            ip = request.client.host
        else:
            ip = "unknown_client"

        return f"ip:{ip}"

    elif scope == "org":
        org_id = request.path_params.get("org_id") or "global_org"
        return f"org:{org_id}"

    elif scope == "agent":
        agent_id = request.path_params.get("agent_id") or "global_agent"
        return f"agent:{agent_id}"

    return f"gen:{scope}"


async def check_rate_limit(
    key: str,
    max_requests: int,
    window_seconds: int,
) -> tuple[bool, int]:
    """
    Check whether a request is allowed under a sliding-window policy.

    Returns:
        tuple[bool, int]:
            (is_allowed, retry_after_seconds)
    """

    if not settings.RATE_LIMIT_ENABLED:
        return True, 0

    # Higher limits for local development.
    if settings.ENVIRONMENT == "development" and not key.startswith("test:"):
        max_requests = max(max_requests, 300)

    now = time.time()
    redis_client = await get_redis()

    if redis_client is not None:
        try:
            rkey = f"rl:{key}"

            # Use a unique member to avoid overwriting simultaneous requests.
            import uuid
            member = f"{now}:{uuid.uuid4().hex}"

            pipe = redis_client.pipeline(transaction=True)

            pipe.zremrangebyscore(
                rkey,
                0,
                now - window_seconds,
            )

            pipe.zadd(
                rkey,
                {member: now},
            )

            pipe.zcard(rkey)
            pipe.expire(rkey, window_seconds + 5)

            results = await pipe.execute()
            count = results[2]

            if count > max_requests:
                oldest_elements = await redis_client.zrange(
                    rkey,
                    0,
                    0,
                    withscores=True,
                )

                if oldest_elements:
                    oldest_ts = oldest_elements[0][1]
                    retry_after = max(
                        1,
                        math.ceil(
                            oldest_ts + window_seconds - now
                        ),
                    )
                else:
                    retry_after = window_seconds

                return False, retry_after

            return True, 0

        except Exception as exc:
            logger.warning(
                "Redis rate limit operation failed (%s). "
                "Using in-memory fallback.",
                type(exc).__name__,
            )

    # In-memory fallback
    async with _memory_lock:
        timestamps = _memory_store.get(key, [])

        cutoff = now - window_seconds
        timestamps = [
            timestamp
            for timestamp in timestamps
            if timestamp > cutoff
        ]

        if len(timestamps) >= max_requests:
            retry_after = max(
                1,
                math.ceil(
                    timestamps[0] + window_seconds - now
                ),
            )

            _memory_store[key] = timestamps
            return False, retry_after

        timestamps.append(now)
        _memory_store[key] = timestamps

        return True, 0


def rate_limit(
    max_requests: int,
    window_seconds: int,
    scope: str = "ip",
) -> Callable:
    """FastAPI dependency enforcing request rate limits."""

    async def dependency(request: Request):
        ident = get_client_identifier(
            request,
            scope=scope,
        )

        endpoint_key = (
            f"{request.method}:{request.url.path}:{ident}"
        )

        allowed, retry_after = await check_rate_limit(
            endpoint_key,
            max_requests,
            window_seconds,
        )

        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"Rate limit exceeded. Maximum {max_requests} "
                    f"requests per {window_seconds}s. "
                    f"Please retry in {retry_after}s."
                ),
                headers={
                    "Retry-After": str(retry_after)
                },
            )

    return dependency
