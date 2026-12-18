from flask import Blueprint, jsonify, render_template, request

from modules.graphic_layout import history_summary, load_layout, restore_layout, save_layout

custom_bp = Blueprint("custom", __name__)


@custom_bp.route("/custom")
def custom_blocks():
    """自定义界面"""
    return render_template("custom_blocks.html")


@custom_bp.route("/api/graphic-layout", methods=["GET"])
def get_graphic_layout():
    data = load_layout()
    return jsonify({"elements": data["elements"], "history": history_summary(data)})


def _json():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


@custom_bp.route("/api/graphic-layout", methods=["PUT"])
def put_graphic_layout():
    body = _json()
    data, changed = save_layout(body.get("elements"))
    return jsonify({
        "ok": True,
        "changed": changed,
        "elements": data["elements"],
        "history": history_summary(data),
    })


@custom_bp.route("/api/graphic-layout/restore", methods=["POST"])
def restore_graphic_layout():
    body = _json()
    data = restore_layout(body.get("id"))
    if data is None:
        return jsonify({"ok": False, "msg": "没有这个历史版本"}), 404
    return jsonify({
        "ok": True,
        "elements": data["elements"],
        "history": history_summary(data),
    })
