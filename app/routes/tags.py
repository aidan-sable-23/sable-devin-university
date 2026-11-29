from flask import Blueprint, jsonify, request

from app.models import TagPatch, validate
from app.services import tags

bp = Blueprint("tags", __name__, url_prefix="/api/tags")


@bp.get("")
def list_tags():
    return jsonify(tags.list_tags(project_id=request.args.get("project_id", type=int)))


@bp.patch("/<int:tag_id>")
def rename_tag(tag_id):
    if tags.get_tag(tag_id) is None:
        return jsonify({"error": "not found"}), 404
    body, errors = validate(TagPatch, request.get_json(silent=True))
    if errors:
        return jsonify({"errors": errors}), 400
    try:
        return jsonify(tags.rename_tag(tag_id, body.name))
    except tags.Conflict as exc:
        return jsonify({"error": str(exc)}), 409
