from .modbus_common import read_register


def read_channel(dev_conf, port_map, baudrate=9600, timeout=1):
    function = dev_conf.get("function", "holding")
    if function not in ("holding", "input"):
        function = "holding"
    ok, msg, raw = read_register(dev_conf, port_map, baudrate, timeout, function)
    if not ok:
        return False, msg, None
    scale = float(dev_conf.get("scale", 1))
    offset = float(dev_conf.get("offset", 0))
    return True, "读取成功", raw * scale + offset
