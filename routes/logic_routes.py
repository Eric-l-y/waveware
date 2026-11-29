from flask import Blueprint, jsonify, request

from modules.channel_manager import add_rule, delete_rule, load_config, save_safety, save_settings, update_rule

logic_bp = Blueprint("logic", __name__)


def _json():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


@logic_bp.route("/api/logic", methods=["GET", "POST"])
def api_logic():
    if request.method == "GET":
        return jsonify(load_config()["logic"])
    ok, msg, rule_id = add_rule(_json())
    return jsonify({"ok": ok, "msg": msg, "id": rule_id}), (200 if ok else 400)


@logic_bp.route("/api/logic/<rule_id>", methods=["PUT", "DELETE"])
def api_logic_item(rule_id):
    if request.method == "DELETE":
        ok, msg = delete_rule(rule_id)
    else:
        ok, msg = update_rule(rule_id, _json())
    return jsonify({"ok": ok, "msg": msg}), (200 if ok else 400)


@logic_bp.route("/api/safety", methods=["GET", "PUT"])
def api_safety():
    if request.method == "GET":
        return jsonify(load_config()["safety"])
    ok, msg = save_safety(_json())
    return jsonify({"ok": ok, "msg": msg}), (200 if ok else 400)


@logic_bp.route("/api/settings", methods=["GET", "PUT"])
def api_settings():
    cfg = load_config()
    if request.method == "GET":
        return jsonify({
            "ports": cfg["ports"],
            "baudrate": cfg["baudrate"],
            "scan_interval": cfg["scan_interval"],
            "io_timeout": cfg["io_timeout"],
            "electrolyzer": cfg["electrolyzer"],
        })
    ok, msg = save_settings(_json())
    return jsonify({"ok": ok, "msg": msg}), (200 if ok else 400)
