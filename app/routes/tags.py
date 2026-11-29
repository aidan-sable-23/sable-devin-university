from flask import Blueprint, jsonify, request

from app.services import tags

bp = Blueprint("tags", __name__, url_prefix="/api")


@bp.get("/tags")
def list_tags():
    project_id = request.args.get("project_id", type=int)
    return jsonify(tags.list_tags(project_id))
