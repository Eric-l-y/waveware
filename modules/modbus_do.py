from .modbus_common import write_bit


def set_channel(dev_conf, on, port_map, baudrate=9600, timeout=1):
    function = dev_conf.get("function", "holding")
    if function not in ("holding", "coil"):
        function = "holding"
    ok, msg = write_bit(dev_conf, port_map, baudrate, timeout, bool(on), function)
    if not ok:
        return False, msg
    return True, "DO 开 成功" if on else "DO 关 成功"
