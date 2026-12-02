import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.config import Settings
from app.database import make_engine, sessions
from app.middleware.guards import Guards
from app.routers import admin, auth, incidents, tickets
from app.security.tokens import PASSWORDS

SWAGGER = Path(__file__).resolve().parent / "swagger"


def create_app(settings: Settings | None = None):
    settings = settings or Settings()
    engine = make_engine(settings)
    session_factory = sessions(engine)

    @asynccontextmanager
    async def lifespan(_):
        try:
            yield
        finally:
            engine.dispose()

    local = settings.environment == "local"
    app = FastAPI(
        title="Enterprise Help Desk Security Lab", version="1.0.0",
        docs_url=None, openapi_url="/openapi.json" if local else None,
        redoc_url=None, lifespan=lifespan,
    )
    if local:
        app.mount("/docs/assets", StaticFiles(directory=SWAGGER / "assets"), name="swagger-assets")

        @app.get("/docs", include_in_schema=False)
        def docs():
            return FileResponse(SWAGGER / "index.html", media_type="text/html")

    app.state.settings = settings
    app.state.sessions = session_factory
    app.state.dummy_hash = PASSWORDS.hash(secrets.token_urlsafe(32))
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware, allow_origins=settings.cors_origins,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
            allow_headers=["Authorization", "Content-Type"],
        )
    app.add_middleware(Guards, settings=settings, sessions=session_factory)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, _exc: RequestValidationError):
        # Pydantic diagnostics can contain full rejected values, including credentials.
        return JSONResponse({"detail": "Invalid request"}, status_code=422)

    @app.get("/healthz", include_in_schema=False)
    def health():
        with session_factory() as db:
            db.execute(text("SELECT 1"))
        return {"status": "ok"}

    for router in (auth.router, tickets.router, incidents.router, admin.router):
        app.include_router(router, prefix="/api/v1")
    return app
