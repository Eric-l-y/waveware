from flask import Blueprint, jsonify, request

from modules.channel_manager import delete_signal, load_config, save_signal

signal_bp = Blueprint("signals", __name__)


def _json():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


@signal_bp.route("/api/signals", methods=["GET", "POST"])
def api_signals():
    if request.method == "GET":
        return jsonify(load_config()["signals"])
    data = _json()
    name = data.get("name")
    ok, msg = save_signal(name, data)
    return jsonify({"ok": ok, "msg": msg}), (200 if ok else 400)


@signal_bp.route("/api/signals/<name>", methods=["DELETE"])
def api_signal_item(name):
    ok, msg = delete_signal(name)
    return jsonify({"ok": ok, "msg": msg}), (200 if ok else 400)
