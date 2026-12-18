from modules.pid import PIDController
from modules.channel_manager import load_config

_cfg = load_config()
_pid_cfg = _cfg.get("pid") or {}
_pid = PIDController(
    kp=float(_pid_cfg.get("kp", 1.0)),
    ki=float(_pid_cfg.get("ki", 0.1)),
    kd=float(_pid_cfg.get("kd", 0.05)),
    setpoint=float(_pid_cfg.get("setpoint", 25.0)),
    output_min=float(_pid_cfg.get("output_min", 0.0)),
    output_max=float(_pid_cfg.get("output_max", 10.0)),
)

def get_pid():
    return _pid
