from .modbus_ao import write_channel


def write_setpoint(dev_conf, value, port_map, baudrate=9600, timeout=1):
    if not dev_conf.get("enabled"):
        return False, "电解电源未启用"
    mapped = {
        "port": dev_conf.get("port"),
        "slave_id": dev_conf.get("slave_id", 1),
        "register": dev_conf.get("setpoint_register", "0x0000"),
        "scale": dev_conf.get("scale", 1),
        "min": dev_conf.get("min", 0),
        "max": dev_conf.get("max", 100),
        "unit": dev_conf.get("unit", "A"),
        "function": "holding",
    }
    return write_channel(mapped, value, port_map, baudrate, timeout)
