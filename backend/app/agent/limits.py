"""Limits on the routes that take case data: calls per minute and day, and the size of a request body.

The counts are in memory, for one server process; a restart clears them.
"""
import math
import time
from collections import deque
from collections.abc import Callable

from fastapi import HTTPException, Request
from starlette.responses import JSONResponse

from app.config import settings

MINUTE = 60
DAY = 24 * 60 * MINUTE

# The longest request body, in bytes, by path prefix
BODY_LIMITS = {
    f"{settings.API_V1_STR}/agent": 256 * 1024,
    f"{settings.API_V1_STR}/case-files": 1024 * 1024,
}


class RateLimiter:
    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self.clock = clock
        self.calls: deque[tuple[float, str]] = deque()  # accepted calls of the last day, oldest first

    def retry_after(self, ip: str) -> int | None:
        """Count a call from ip. If it is over a limit, return the seconds to wait and do not count it."""
        now = self.clock()
        while self.calls and self.calls[0][0] <= now - DAY:
            self.calls.popleft()
        mine = [at for at, who in self.calls if who == ip]
        everyone = [at for at, _ in self.calls if at > now - MINUTE]
        waits = [
            times[-limit] + window - now  # when the oldest call that counts drops out
            for times, limit, window in (
                ([at for at in mine if at > now - MINUTE], settings.AGENT_PER_IP_PER_MINUTE, MINUTE),
                (mine, settings.AGENT_PER_IP_PER_DAY, DAY),
                (everyone, settings.AGENT_TOTAL_PER_MINUTE, MINUTE),
            )
            if len(times) >= limit
        ]
        if waits:
            return math.ceil(max(waits))
        self.calls.append((now, ip))
        return None


limiter = RateLimiter()


async def check_rate(request: Request) -> None:
    wait = limiter.retry_after(request.client.host if request.client else "")
    if wait is not None:
        raise HTTPException(status_code=429, detail={"code": "rate_limited", "retry_after_s": wait})


class BodyLimit:
    """Answers 413 to a body over its path's limit before anything parses it.

    The body is counted as it arrives, so a missing or false Content-Length does not get past.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        limit = next((size for prefix, size in BODY_LIMITS.items() if path.startswith(prefix)), None)
        if scope["type"] != "http" or limit is None:
            return await self.app(scope, receive, send)

        body, more = bytearray(), True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body += message.get("body", b"")
            if len(body) > limit:
                return await JSONResponse({"detail": "too_large"}, status_code=413)(scope, receive, send)
            more = message.get("more_body", False)

        replay = [{"type": "http.request", "body": bytes(body), "more_body": False}]

        async def receive_again():
            # After the body, the real channel still tells us when the client goes away
            return replay.pop() if replay else await receive()

        await self.app(scope, receive_again, send)
