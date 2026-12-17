from flask import Blueprint, jsonify, request

from modules.channel_manager import load_config
from services.auto_control_with_calc import get_runtime

auto_bp = Blueprint("auto", __name__)


def _json():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


@auto_bp.route("/api/bootstrap", methods=["GET"])
def api_bootstrap():
    cfg = load_config()
    return jsonify({
        "ports": cfg["ports"],
        "baudrate": cfg["baudrate"],
        "scan_interval": cfg["scan_interval"],
        "io_timeout": cfg["io_timeout"],
        "channels": cfg["channels"],
        "signals": cfg["signals"],
        "logic": cfg["logic"],
        "safety": cfg["safety"],
        "electrolyzer": cfg["electrolyzer"],
        "runtime": get_runtime().snapshot(),
    })


@auto_bp.route("/api/runtime", methods=["GET"])
def api_runtime():
    return jsonify(get_runtime().snapshot())


@auto_bp.route("/api/runtime/mode", methods=["POST"])
def api_runtime_mode():
    ok, msg = get_runtime().set_mode(_json().get("mode"))
    return jsonify({"ok": ok, "msg": msg, "runtime": get_runtime().snapshot()}), (200 if ok else 409)


@auto_bp.route("/api/runtime/power", methods=["POST"])
def api_runtime_power():
    ok, msg = get_runtime().set_power(_json().get("value"))
    status = 200 if ok else 400
    return jsonify({"ok": ok, "msg": msg, "runtime": get_runtime().snapshot()}), status


@auto_bp.route("/api/runtime/reset", methods=["POST"])
def api_runtime_reset():
    ok, msg = get_runtime().set_mode("idle")
    return jsonify({"ok": ok, "msg": msg, "runtime": get_runtime().snapshot()}), (200 if ok else 400)
