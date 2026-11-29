from flask import Blueprint, jsonify
from modules.channel_manager import load_config
from modules import modbus_di

di_bp = Blueprint('di', __name__)


@di_bp.route('/api/di/<dev_id>', methods=['GET'])
def api_di(dev_id):
    cfg = load_config()
    dev = cfg["devices"]["di"].get(dev_id)
    if not dev or not dev["enabled"]:
        return jsonify({"ok": False, "msg": "DI 未启用", "value": None})
    ok, msg, value = modbus_di.read_channel(dev, cfg["ports"], cfg["baudrate"])
    return jsonify({"ok": ok, "msg": msg, "value": value})
