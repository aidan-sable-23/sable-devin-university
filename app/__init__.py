"""Taskboard: a small team task tracker (API + one-page web UI)."""
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

from app import db
from app.auth import current_member
from app.errors import ApiError
from app.routes import auth as auth_routes
from app.routes import projects, tasks

STATIC_DIR = Path(__file__).with_name("static")


def create_app(database_url: str | None = None, cookie_secure: bool | None = None) -> FastAPI:
    engine = db.make_engine(database_url)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()

    app = FastAPI(title="Taskboard", lifespan=lifespan)
    app.state.engine = engine
    # Set TASKBOARD_COOKIE_SECURE=1 when serving over HTTPS.
    app.state.cookie_secure = (
        os.environ.get("TASKBOARD_COOKIE_SECURE", "") == "1" if cookie_secure is None else cookie_secure
    )

    session = [Depends(db.request_session)]
    login = [*session, Depends(current_member)]
    app.include_router(auth_routes.router, dependencies=session)
    app.include_router(tasks.router, dependencies=login)
    app.include_router(projects.router, dependencies=login)

    @app.exception_handler(ApiError)
    def api_error(_request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse({"error": str(exc)}, status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    def validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [{"type": e["type"], "loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]
        return JSONResponse({"errors": errors}, status_code=400)

    @app.get("/", include_in_schema=False)
    def index() -> Response:
        if not (STATIC_DIR / "index.html").exists():
            return PlainTextResponse(
                "The web UI is not built. Run `npm ci && npm run build` in frontend/.", status_code=503
            )
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/healthz", include_in_schema=False)
    def healthz() -> dict[str, bool]:
        return {"ok": True}

    app.mount("/static", StaticFiles(directory=STATIC_DIR, check_dir=False), name="static")
    return app
