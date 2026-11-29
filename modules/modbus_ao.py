from .modbus_common import write_register


def write_channel(dev_conf, value, port_map, baudrate=9600, timeout=1):
    low = float(dev_conf.get("min", 0))
    high = float(dev_conf.get("max", 10))
    if low > high:
        low, high = high, low
    value = min(high, max(low, float(value)))
    scale = float(dev_conf.get("scale", 1000))
    reg_value = int(round(value * scale))
    ok, msg = write_register(dev_conf, port_map, baudrate, timeout, reg_value)
    if not ok:
        return False, msg
    return True, f"写入成功: {value} {dev_conf.get('unit', '')}".strip()
