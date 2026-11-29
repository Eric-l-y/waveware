from .modbus_common import get_client, get_port_lock


def read_channel(dev_conf, port_map, baudrate=9600):
    port_key = dev_conf["port"]
    port_path = port_map.get(port_key)
    if not port_path:
        return False, f"端口 {port_key} 未配置", None

    lock = get_port_lock(port_key)
    with lock:
        client = get_client(port_path, baudrate)
        if not client.connect():
            return False, "串口连接失败", None
        try:
            addr = int(dev_conf["register"], 16)
            result = client.read_holding_registers(
                address=addr, count=1, slave=dev_conf["slave_id"]
            )
            if result.isError():
                return False, f"Modbus 错误: {result}", None
            raw = result.registers[0]
            scale = dev_conf.get("scale", 1.0)
            value = raw * scale
            return True, "读取成功", value
        except Exception as e:
            return False, f"异常: {e}", None
        finally:
            client.close()
