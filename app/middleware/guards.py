import logging
import time
from threading import Lock
from uuid import uuid4

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers, MutableHeaders, State
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.services.audit import record

LOG = logging.getLogger(__name__)


class WindowLimits:
    def __init__(self):
        self.lock = Lock()
        self.window = -1
        self.counts = {}

    def allow(self, source, group, limit):
        with self.lock:
            window = int(time.monotonic()) // 60
            if window != self.window:
                self.window = window
                self.counts.clear()
            key = source, group
            # Keep memory bounded. Saturation denies new keys until the next window.
            if key not in self.counts and len(self.counts) >= 4096:
                return False
            count = self.counts.get(key, 0)
            if count >= limit:
                return False
            self.counts[key] = count + 1
            return True


class Guards:
    def __init__(self, app, settings, sessions):
        self.app = app
        self.settings = settings
        self.sessions = sessions
        self.limits = WindowLimits()

    def audit_denial(self, scope, event):
        try:
            request = Request(scope)
            with self.sessions() as db:
                record(db, request, event, "denied")
                db.commit()
        except Exception:
            # Audit storage failures must not turn a denied request into an allowed response.
            LOG.error("audit_write_failed request_id=%s", scope["state"]["request_id"])

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        state = State(scope.setdefault("state", {}))
        state.request_id = str(uuid4())
        path, method = scope["path"], scope["method"]
        started = False

        async def secured_send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = state.request_id
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "no-referrer"
                headers["Cache-Control"] = "no-store"
                headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
                if self.settings.environment == "local" and path == "/docs":
                    headers["Content-Security-Policy"] = (
                        "default-src 'none'; frame-ancestors 'none'; connect-src 'self'; "
                        "script-src 'unsafe-inline' https://cdn.jsdelivr.net; "
                        "style-src 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data:"
                    )
            await send(message)

        async def reject(status, detail, event, headers=None):
            await run_in_threadpool(self.audit_denial, scope, event)
            await JSONResponse({"detail": detail}, status, headers=headers)(scope, receive, secured_send)

        if path.startswith("/api/v1/"):
            source = scope["client"][0] if scope.get("client") else "unknown"
            checks = [("all", self.settings.requests_per_minute)]
            if path in ("/api/v1/auth/login", "/api/v1/auth/refresh"):
                checks.append(("auth", self.settings.auth_per_minute))
            elif method in {"POST", "PUT", "PATCH", "DELETE"}:
                checks.append(("write", self.settings.writes_per_minute))
            if not all(self.limits.allow(source, group, limit) for group, limit in checks):
                await reject(429, "Rate limit exceeded", "rate_limit_exceeded", {"Retry-After": "60"})
                return
        if method in {"POST", "PUT", "PATCH", "DELETE"}:
            length = Headers(scope=scope).get("Content-Length")
            if length is not None and (not length.isascii() or not length.isdigit()):
                await reject(400, "Invalid request", "invalid_content_length")
                return
            maximum = self.settings.body_limit
            if length is not None and (len(length) > 12 or int(length) > maximum):
                await reject(413, "Request too large", "body_limit_exceeded")
                return
            content = bytearray()
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                chunk = message.get("body", b"")
                if len(content) + len(chunk) > maximum:
                    await reject(413, "Request too large", "body_limit_exceeded")
                    return
                content.extend(chunk)
                if not message.get("more_body"):
                    break
            original_receive = receive

            async def replay():
                nonlocal content
                if content is None:
                    return await original_receive()
                result = {"type": "http.request", "body": bytes(content), "more_body": False}
                content = None
                return result

            receive = replay
        try:
            await self.app(scope, receive, secured_send)
        except Exception:
            # Keep request data and exception payloads out of ordinary process logs.
            LOG.error("request_failed request_id=%s", state.request_id)
            if started:
                raise
            await JSONResponse({"detail": "Internal error"}, 500)(scope, receive, secured_send)
        if getattr(state, "denial", None):
            await run_in_threadpool(self.audit_denial, scope, state.denial)
