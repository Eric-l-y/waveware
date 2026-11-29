from flask import Blueprint, request, jsonify
from modules.channel_manager import load_config
from modules import modbus_do

do_bp = Blueprint('do', __name__)


@do_bp.route('/api/do/<dev_id>', methods=['POST'])
def api_do(dev_id):
    data = request.get_json()
    cfg = load_config()
    dev = cfg["devices"]["do"].get(dev_id)
    if not dev or not dev["enabled"]:
        return jsonify({"ok": False, "msg": "DO 未启用"})
    ok, msg = modbus_do.set_channel(dev, bool(data.get("on")), cfg["ports"], cfg["baudrate"])
    return jsonify({"ok": ok, "msg": msg})
