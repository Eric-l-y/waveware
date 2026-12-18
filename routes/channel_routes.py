import math
from flask import Blueprint, jsonify, request

from modules import modbus_ao, modbus_do
from modules.channel_manager import TYPES, add_channel, delete_channel, load_config, update_channel
from services.auto_control_with_calc import get_runtime

channel_bp = Blueprint("channels", __name__)


def _json():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


@channel_bp.route("/api/channels/<kind>", methods=["GET", "POST"])
def api_channels(kind):
    if kind not in TYPES:
        return jsonify({"ok": False, "msg": "通道类型无效"}), 404
    if request.method == "GET":
        return jsonify(load_config()["channels"][kind])
    ok, msg, cid = add_channel(kind, _json())
    return jsonify({"ok": ok, "msg": msg, "id": cid}), (200 if ok else 400)


@channel_bp.route("/api/channels/<kind>/<cid>", methods=["PUT", "DELETE"])
def api_channel_item(kind, cid):
    if kind not in TYPES:
        return jsonify({"ok": False, "msg": "通道类型无效"}), 404
    if request.method == "DELETE":
        ok, msg = delete_channel(kind, cid)
    else:
        ok, msg = update_channel(kind, cid, _json())
    return jsonify({"ok": ok, "msg": msg}), (200 if ok else 400)


@channel_bp.route("/api/channels/<kind>/<cid>/test", methods=["POST"])
def api_channel_test(kind, cid):
    if kind not in ("ao", "do"):
        return jsonify({"ok": False, "msg": "只有 AO 和 DO 可以测试输出"}), 400
    runtime = get_runtime()
    if not runtime.manual_allowed():
        return jsonify({"ok": False, "msg": "运行或故障中不能直接写输出，请先回到待机"}), 409
    cfg = load_config()
    dev = cfg["channels"][kind].get(str(cid))
    if not dev or not dev.get("enabled"):
        return jsonify({"ok": False, "msg": "通道未启用"}), 400
    data = _json()
    timeout = cfg["io_timeout"]
    if kind == "ao":
        try:
            value = float(data.get("value", 0))
        except (TypeError, ValueError):
            return jsonify({"ok": False, "msg": "请输入有效数字"}), 400
        if not math.isfinite(value):
            return jsonify({"ok": False, "msg": "请输入有限数字"}), 400
        ok, msg = modbus_ao.write_channel(dev, value, cfg["ports"], cfg["baudrate"], timeout)
    else:
        ok, msg = modbus_do.set_channel(dev, bool(data.get("on")), cfg["ports"], cfg["baudrate"], timeout)
    return jsonify({"ok": ok, "msg": msg}), (200 if ok else 400)
