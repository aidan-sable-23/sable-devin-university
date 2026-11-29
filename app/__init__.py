"""Taskboard: a small team task tracker (API + one-page web UI)."""
import os

from flask import Flask, send_from_directory


def create_app(config=None):
    app = Flask(__name__, static_folder="static", static_url_path="/static")
    app.config.update(DATABASE=os.environ.get("TASKBOARD_DB", "taskboard.db"), JSON_SORT_KEYS=False)
    if config:
        app.config.update(config)

    from app import db
    from app.routes import projects, tags, tasks

    app.teardown_appcontext(db.close_db)
    app.register_blueprint(tasks.bp)
    app.register_blueprint(projects.bp)
    app.register_blueprint(tags.bp)

    @app.get("/")
    def index():
        return send_from_directory(app.static_folder, "index.html")

    @app.get("/healthz")
    def healthz():
        return {"ok": True}

    @app.cli.command("init-db")
    def init_db_command():
        """Create (or reset) the database tables."""
        db.init_db()
        print("Initialized the database.")

    @app.cli.command("seed")
    def seed_command():
        """Load sample projects, members and tasks."""
        from app.seed import seed

        db.init_db()
        seed()
        print("Seeded sample data.")

    return app
