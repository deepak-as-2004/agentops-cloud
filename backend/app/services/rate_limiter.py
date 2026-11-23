"""Production-ready Rate Limiter with Redis backend and in-memory fallback."""
import time
import logging
import asyncio
from typing import Callable
from fastapi import Request, HTTPException, status
from app.config import get_settings

logger = logging.getLogger("agentops.rate_limiter")
settings = get_settings()

# In-memory storage fallback: key -> list of float timestamps
_memory_store: dict[str, list[float]] = {}
_memory_lock = asyncio.Lock()

# Cached Redis client
_redis_client = None
_redis_checked = False


async def get_redis():
    """Lazily initialize Redis client if available."""
    global _redis_client, _redis_checked
    if _redis_checked:
        return _redis_client

    try:
        import redis.asyncio as aioredis
        client = aioredis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            socket_timeout=2.0,
            socket_connect_timeout=2.0,
        )
        await client.ping()
        _redis_client = client
        logger.info("Connected to Redis for distributed rate limiting (%s)", settings.REDIS_URL.split("@")[-1])
    except Exception as exc:
        logger.warning("Redis unavailable for rate limiting (%s). Falling back to in-memory sliding window.", exc)
        _redis_client = None
    finally:
        _redis_checked = True

    return _redis_client


def get_client_identifier(request: Request, scope: str = "ip") -> str:
    """Extract a unique client identifier for rate limiting."""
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
    """Check if a request is allowed under sliding window policy.
    
    Returns:
        tuple[bool, int]: (is_allowed, retry_after_seconds)
    """
    if not settings.RATE_LIMIT_ENABLED:
        return True, 0

    # In local development mode, allow higher burst capacity for automated test suites
    if settings.ENVIRONMENT == "development" and not key.startswith("test:"):
        max_requests = max(max_requests, 300)

    now = time.time()
    redis = await get_redis()

    if redis:
        try:
            rkey = f"rl:{key}"
            pipe = redis.pipeline()
            pipe.zremrangebyscore(rkey, 0, now - window_seconds)
            pipe.zadd(rkey, {str(now): now})
            pipe.zcard(rkey)
            pipe.expire(rkey, window_seconds + 5)
            results = await pipe.execute()
            count = results[2]

            if count > max_requests:
                # Calculate retry after
                oldest_elements = await redis.zrange(rkey, 0, 0, withscores=True)
                if oldest_elements:
                    oldest_ts = oldest_elements[0][1]
                    retry_after = max(1, int(oldest_ts + window_seconds - now))
                else:
                    retry_after = window_seconds
                return False, retry_after
            return True, 0
        except Exception as exc:
            logger.debug("Redis rate limit check error: %s. Using memory fallback.", exc)

    # In-memory sliding window fallback
    async with _memory_lock:
        timestamps = _memory_store.get(key, [])
        cutoff = now - window_seconds
        timestamps = [ts for ts in timestamps if ts > cutoff]

        if len(timestamps) >= max_requests:
            retry_after = max(1, int(timestamps[0] + window_seconds - now))
            _memory_store[key] = timestamps
            return False, retry_after

        timestamps.append(now)
        _memory_store[key] = timestamps
        return True, 0


def rate_limit(max_requests: int, window_seconds: int, scope: str = "ip") -> Callable:
    """FastAPI dependency for endpoint rate limiting."""
    async def dependency(request: Request):
        ident = get_client_identifier(request, scope=scope)
        endpoint_key = f"{request.method}:{request.url.path}:{ident}"
        allowed, retry_after = await check_rate_limit(endpoint_key, max_requests, window_seconds)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded. Maximum {max_requests} requests per {window_seconds}s. Please retry in {retry_after}s.",
                headers={"Retry-After": str(retry_after)},
            )
    return dependency
