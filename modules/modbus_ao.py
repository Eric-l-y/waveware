from .modbus_common import get_client, get_port_lock


def write_channel(dev_conf, value, port_map, baudrate=9600):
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
            if dev_conf["unit"] == "V":
                reg_value = int(round(value * 1000))
            else:
                reg_value = int(round(value * 1000))
            addr = int(dev_conf["register"], 16)
            result = client.write_register(
                address=addr, value=reg_value, slave=dev_conf["slave_id"]
            )
            if result.isError():
                return False, f"Modbus 错误: {result}"
            return True, f"写入成功: {value} {dev_conf['unit']}"
        except Exception as e:
            return False, f"异常: {e}"
        finally:
            client.close()
