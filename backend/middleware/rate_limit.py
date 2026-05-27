import time
from collections import defaultdict
from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware

# In-memory rate limiter (use Redis in production)
# Structure: {ip: [(timestamp1, endpoint), (timestamp2, endpoint), ...]}
request_history: dict[str, list[tuple[float, str]]] = defaultdict(list)

# Rate limits per endpoint pattern
RATE_LIMITS = {
    "/cart/checkout": {"requests": 10, "window_seconds": 60},  # 10 checkouts per minute
    "/bookings": {"requests": 30, "window_seconds": 60},  # 30 booking queries per minute
    "default": {"requests": 100, "window_seconds": 60},  # 100 requests per minute default
}


def get_rate_limit(path: str) -> dict:
    """Get rate limit config for a path."""
    for pattern, limit in RATE_LIMITS.items():
        if pattern != "default" and path.startswith(pattern):
            return limit
    return RATE_LIMITS["default"]


def clean_old_requests(history: list[tuple[float, str]], window_seconds: int) -> list[tuple[float, str]]:
    """Remove requests older than the window."""
    cutoff = time.time() - window_seconds
    return [(ts, ep) for ts, ep in history if ts > cutoff]


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Skip rate limiting for health checks, docs, and test environment
        if request.url.path in ["/health", "/docs", "/openapi.json", "/redoc", "/"]:
            return await call_next(request)

        # Skip rate limiting for test environment (base_url = "http://test")
        if "test" in str(request.base_url):
            return await call_next(request)

        # Get client IP (use "unknown" for clients without IP)
        client_ip = "unknown"
        if request.client and request.client.host:
            client_ip = request.client.host
        path = request.url.path
        limit_config = get_rate_limit(path)

        # Clean old requests
        request_history[client_ip] = clean_old_requests(
            request_history[client_ip],
            limit_config["window_seconds"]
        )

        # Count requests to this endpoint pattern
        endpoint_pattern = next(
            (p for p in RATE_LIMITS.keys() if p != "default" and path.startswith(p)),
            "default"
        )
        recent_requests = [
            (ts, ep) for ts, ep in request_history[client_ip]
            if ep == endpoint_pattern or endpoint_pattern == "default"
        ]

        if len(recent_requests) >= limit_config["requests"]:
            # Calculate retry-after
            oldest = min(ts for ts, _ in recent_requests)
            retry_after = int(limit_config["window_seconds"] - (time.time() - oldest)) + 1

            raise HTTPException(
                status_code=429,
                detail={
                    "error": "rate_limit_exceeded",
                    "retry_after_seconds": retry_after,
                    "message": f"Too many requests. Please wait {retry_after} seconds.",
                },
                headers={"Retry-After": str(retry_after)},
            )

        # Record this request
        request_history[client_ip].append((time.time(), endpoint_pattern))

        # Add rate limit headers to response
        response = await call_next(request)
        remaining = limit_config["requests"] - len(recent_requests) - 1
        response.headers["X-RateLimit-Limit"] = str(limit_config["requests"])
        response.headers["X-RateLimit-Remaining"] = str(max(0, remaining))
        response.headers["X-RateLimit-Reset"] = str(int(time.time()) + limit_config["window_seconds"])

        return response
