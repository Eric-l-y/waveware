from flask import Blueprint, request, jsonify
from modules.channel_manager import save_pid
from state import get_pid

pid_bp = Blueprint('pid', __name__)


@pid_bp.route('/api/pid', methods=['GET', 'POST'])
def api_pid():
    _pid = get_pid()
    if request.method == 'POST':
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"ok": False, "msg": "请求体必须是 JSON 对象"}), 400
        ok, msg, updates = save_pid(data)
        if not ok:
            return jsonify({"ok": False, "msg": msg}), 400
        _pid.set_params(**updates)
        return jsonify({"ok": True, "msg": msg})
    return jsonify({
        "kp": _pid.kp,
        "ki": _pid.ki,
        "kd": _pid.kd,
        "setpoint": _pid.setpoint,
        "output_min": _pid.output_min,
        "output_max": _pid.output_max,
    })
