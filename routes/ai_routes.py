from flask import Blueprint, jsonify

from modules import modbus_ai
from modules.channel_manager import load_config

ai_bp = Blueprint("ai", __name__)


@ai_bp.route("/api/input/ai/<dev_id>", methods=["GET"])
def api_input_ai(dev_id):
    cfg = load_config()
    dev = cfg["channels"]["ai"].get(dev_id)
    if not dev or not dev["enabled"]:
        return jsonify({"ok": False, "msg": "AI 未启用", "value": None})
    ok, msg, value = modbus_ai.read_channel(dev, cfg["ports"], cfg["baudrate"], cfg["io_timeout"])
    return jsonify({"ok": ok, "msg": msg, "value": value})
