from flask import Blueprint, request, jsonify
from modules.channel_manager import load_config, save_config
from state import get_pid

pid_bp = Blueprint('pid', __name__)


@pid_bp.route('/api/pid', methods=['GET', 'POST'])
def api_pid():
    _pid = get_pid()
    if request.method == 'POST':
        data = request.get_json()
        _pid.set_params(**{k: float(v) for k, v in data.items()})
        cfg = load_config()
        cfg["pid"].update({k: float(v) for k, v in data.items()})
        save_config(cfg)
        return jsonify({"ok": True, "msg": "PID 参数已更新"})
    return jsonify({
        "kp": _pid.kp, "ki": _pid.ki, "kd": _pid.kd, "setpoint": _pid.setpoint
    })
