from flask import Blueprint, request, jsonify
from modules.channel_manager import load_config, update_device
from modules import modbus_ao

ao_bp = Blueprint('ao', __name__)


@ao_bp.route('/api/ao_list', methods=['GET'])
def api_ao_list():
    cfg = load_config()
    result = []
    for ch_id, dev in cfg["devices"]["ao"].items():
        if dev.get("enabled"):
            result.append({
                "id": ch_id,
                "desc": dev.get("desc", f"AO-{ch_id}"),
                "unit": dev.get("unit", "V"),
                "min": dev.get("min", 0),
                "max": dev.get("max", 10)
            })
    return jsonify(result)


@ao_bp.route('/api/output/ao/<dev_id>', methods=['POST'])
def api_output_ao(dev_id):
    data = request.get_json()
    cfg = load_config()
    dev = cfg["devices"]["ao"].get(dev_id)
    if not dev or not dev["enabled"]:
        return jsonify({"ok": False, "msg": "AO 未启用"})
    try:
        value = float(data.get("value", 0))
    except (TypeError, ValueError):
        return jsonify({"ok": False, "msg": "请输入有效数字"})
    ok, msg = modbus_ao.write_channel(dev, value, cfg["ports"], cfg["baudrate"])
    return jsonify({"ok": ok, "msg": msg})


@ao_bp.route('/api/ao_config', methods=['GET'])
def api_ao_config():
    cfg = load_config()
    return jsonify(cfg["devices"]["ao"])


@ao_bp.route('/api/ao_config/<dev_id>', methods=['POST'])
def api_ao_config_update(dev_id):
    updates = request.get_json()
    ok, msg = update_device("ao", dev_id, updates)
    return jsonify({"ok": ok, "msg": msg})
