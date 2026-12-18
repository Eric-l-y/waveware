from flask import Blueprint, jsonify, request

from modules.channel_manager import load_config, update_channel
from routes.channel_routes import api_channel_test

ao_bp = Blueprint("ao", __name__)


@ao_bp.route("/api/ao_list", methods=["GET"])
def api_ao_list():
    cfg = load_config()
    result = []
    for cid, dev in cfg["channels"]["ao"].items():
        if dev.get("enabled"):
            result.append({
                "id": cid,
                "desc": dev.get("desc", f"AO-{cid}"),
                "unit": dev.get("unit", "V"),
                "min": dev.get("min", 0),
                "max": dev.get("max", 10),
            })
    return jsonify(result)


@ao_bp.route("/api/output/ao/<dev_id>", methods=["POST"])
def api_output_ao(dev_id):
    return api_channel_test("ao", dev_id)


@ao_bp.route("/api/ao_config", methods=["GET"])
def api_ao_config():
    return jsonify(load_config()["channels"]["ao"])


@ao_bp.route("/api/ao_config/<dev_id>", methods=["POST"])
def api_ao_config_update(dev_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"ok": False, "msg": "请求体必须是 JSON 对象"}), 400
    ok, msg = update_channel("ao", dev_id, data)
    return jsonify({"ok": ok, "msg": msg}), (200 if ok else 400)
