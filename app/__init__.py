"""Taskboard: a small team task tracker (API + one-page web UI)."""
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, send_from_directory
from flask.typing import ResponseReturnValue

STATIC_DIR = Path(__file__).with_name("static")


def create_app(config: Mapping[str, Any] | None = None) -> Flask:
    app = Flask(__name__, static_folder="static", static_url_path="/static")
    app.config.update(
        DATABASE=os.environ.get("TASKBOARD_DB", "taskboard.db"),
        # Set TASKBOARD_COOKIE_SECURE=1 when serving over HTTPS.
        COOKIE_SECURE=os.environ.get("TASKBOARD_COOKIE_SECURE", "") == "1",
    )
    app.json.sort_keys = False  # type: ignore[attr-defined]
    if config:
        app.config.update(config)

    from app import auth, db
    from app.errors import ApiError
    from app.routes import auth as auth_routes
    from app.routes import projects, tasks

    app.teardown_appcontext(db.close_db)
    app.before_request(auth.require_login)
    app.register_blueprint(auth_routes.bp)
    app.register_blueprint(tasks.bp)
    app.register_blueprint(projects.bp)

    @app.errorhandler(ApiError)
    def api_error(exc: ApiError) -> ResponseReturnValue:
        return jsonify(exc.payload()), exc.status

    @app.get("/")
    def index() -> ResponseReturnValue:
        if not (STATIC_DIR / "index.html").exists():
            return "The web UI is not built. Run `npm ci && npm run build` in frontend/.", 503
        return send_from_directory(STATIC_DIR, "index.html")

    @app.get("/healthz")
    def healthz() -> ResponseReturnValue:
        return {"ok": True}

    @app.cli.command("init-db")
    def init_db_command() -> None:
        """Create (or reset) the database tables."""
        db.init_db()
        print("Initialized the database.")

    @app.cli.command("seed")
    def seed_command() -> None:
        """Load sample projects, members and tasks."""
        from app.seed import SEED_PASSWORD, seed

        db.init_db()
        seed()
        print(f"Seeded sample data. Log in as priya@example.com with password {SEED_PASSWORD!r}.")

    return app
