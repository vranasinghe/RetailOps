"""Small JSON-only API boundary independent of Content-Length and request framing."""

import re
import time
from collections import OrderedDict
from threading import Lock

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import Settings


class HttpSecurity:
    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        self.app = app
        self.settings = settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def secured(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "no-referrer"
                headers["Cache-Control"] = "no-store"
                if self.settings.secure:
                    headers["Strict-Transport-Security"] = "max-age=31536000"
            await send(message)

        async def reject(status: int, code: str) -> None:
            await JSONResponse(
                {"detail": {"code": code, "detail": "request refused"}}, status_code=status
            )(scope, receive, secured)

        headers = Headers(scope=scope)
        # Reject ambiguous framing or security decisions before reading a request body.
        if any(
            len(headers.getlist(name)) > 1 for name in ("origin", "content-type", "x-csrf-token")
        ):
            return await reject(400, "ambiguous_headers")
        size = headers.get("content-length")
        if size is not None and "transfer-encoding" in headers:
            return await reject(400, "invalid_length")
        limit = self.settings.max_body_bytes
        if size is not None:
            if not re.fullmatch("[0-9]{1,16}", size) or len(headers.getlist("content-length")) != 1:
                return await reject(400, "invalid_length")
            if int(size) > limit:
                return await reject(413, "request_too_large")
        if scope["method"] in {"POST", "PUT", "PATCH", "DELETE"}:
            origin = headers.get("origin")
            if (
                origin is not None
                and (self.settings.secure or self.settings.allowed_origins)
                and origin not in self.settings.allowed_origins
            ):
                return await reject(403, "origin_rejected")
            chunks = bytearray()
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                chunk = message.get("body", b"")
                if len(chunks) + len(chunk) > limit:
                    return await reject(413, "request_too_large")
                chunks.extend(chunk)
                if not message.get("more_body"):
                    break
            if (
                chunks
                and headers.get("content-type", "").split(";")[0].strip().lower()
                != "application/json"
            ):
                return await reject(415, "json_required")
            sent = False

            async def replay() -> Message:
                nonlocal sent
                if sent:
                    return await receive()
                sent = True
                return {"type": "http.request", "body": bytes(chunks), "more_body": False}

            await self.app(scope, replay, secured)
        else:
            await self.app(scope, receive, secured)


class WriteLimit:
    """Per-process fixed window per authenticated principal with bounded state."""

    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.lock = Lock()
        self.windows: OrderedDict[str, tuple[float, int]] = OrderedDict()

    def allow(self, key: str) -> bool:
        with self.lock:
            now = time.monotonic()
            start, count = self.windows.get(key, (now, 0))
            if now - start >= 60:
                start, count = now, 0
            if count >= self.limit:
                return False
            self.windows[key] = (start, count + 1)
            self.windows.move_to_end(key)
            if len(self.windows) > 10000:
                self.windows.popitem(last=False)
            return True
