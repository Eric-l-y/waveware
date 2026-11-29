from .modbus_common import get_client, get_port_lock


def set_channel(dev_conf, on, port_map, baudrate=9600):
    port_key = dev_conf["port"]
    port_path = port_map.get(port_key)
    if not port_path:
        return False, f"端口 {port_key} 未配置"

    lock = get_port_lock(port_key)
    with lock:
        client = get_client(port_path, baudrate)
        if not client.connect():
            return False, "串口连接失败"
        try:
            addr = int(dev_conf["register"], 16)
            val = 1 if on else 0
            result = client.write_register(
                address=addr, value=val, slave=dev_conf["slave_id"]
            )
            if result.isError():
                return False, f"Modbus 错误: {result}"
            return True, f"DO {'开' if on else '关'} 成功"
        except Exception as e:
            return False, f"异常: {e}"
        finally:
            client.close()
