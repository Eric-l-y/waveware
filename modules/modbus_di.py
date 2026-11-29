from .modbus_common import read_bit


def read_channel(dev_conf, port_map, baudrate=9600, timeout=1):
    function = dev_conf.get("function", "discrete")
    if function not in ("holding", "discrete", "coil"):
        function = "discrete"
    return read_bit(dev_conf, port_map, baudrate, timeout, function)
