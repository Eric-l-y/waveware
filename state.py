from modules.pid import PIDController
from modules.channel_manager import load_config

_cfg = load_config()
_pid = PIDController(
    kp=_cfg["pid"]["kp"], ki=_cfg["pid"]["ki"], kd=_cfg["pid"]["kd"],
    setpoint=_cfg["pid"]["setpoint"],
    output_min=_cfg["pid"]["output_min"], output_max=_cfg["pid"]["output_max"]
)

def get_pid():
    return _pid
