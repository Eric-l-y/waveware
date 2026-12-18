import os
import threading
from pymodbus.client import ModbusSerialClient

_port_locks = {}
_locks_guard = threading.Lock()
_clients = {}
_generation = 0


def get_port_lock(port_key):
    with _locks_guard:
        if port_key not in _port_locks:
            _port_locks[port_key] = threading.Lock()
        return _port_locks[port_key]


def invalidate_clients():
    global _generation
    with _locks_guard:
        _generation += 1


def parse_register(text):
    raw = str(text).strip()
    try:
        if raw.lower().startswith("0x"):
            return int(raw, 16)
        return int(raw, 0)
    except (TypeError, ValueError):
        return None


def _invoke(method, address, slave, **extra):
    kwargs = {"address": address, "slave": slave, **extra}
    try:
        return method(**kwargs)
    except TypeError:
        kwargs["device_id"] = kwargs.pop("slave")
        return method(**kwargs)


def _client(port_path, baudrate, timeout):
    key = (port_path, int(baudrate), float(timeout))
    stale_client = None
    with _locks_guard:
        generation = _generation
        cached = _clients.get(key)
        if cached is not None:
            client, gen = cached
            if gen != generation:
                _clients.pop(key, None)
                stale_client = client
                cached = None
    if stale_client is not None:
        try:
            stale_client.close()
        except Exception:
            pass
    if cached is None:
        client = ModbusSerialClient(
            port=port_path,
            baudrate=int(baudrate),
            parity="N",
            stopbits=1,
            bytesize=8,
            timeout=float(timeout),
        )
        if not client.connect():
            try:
                client.close()
            except Exception:
                pass
            return None
        with _locks_guard:
            _clients[key] = (client, generation)
        return client
    client = cached[0]
    try:
        connected = client.connected
    except Exception:
        connected = False
    if connected:
        return client
    if client.connect():
        return client
    with _locks_guard:
        if _clients.get(key) is cached:
            _clients.pop(key, None)
    try:
        client.close()
    except Exception:
        pass
    return None


def _drop(port_path, baudrate, timeout):
    key = (port_path, int(baudrate), float(timeout))
    with _locks_guard:
        cached = _clients.pop(key, None)
    if not cached:
        return
    try:
        cached[0].close()
    except Exception:
        pass


def _session(dev_conf, port_map, baudrate, timeout):
    port_key = dev_conf.get("port")
    port_path = port_map.get(port_key) if port_map else None
    if not port_path:
        return None, f"端口 {port_key} 未配置"
    if not os.path.exists(port_path):
        return None, f"串口不存在: {port_path}"
    addr = parse_register(dev_conf.get("register"))
    if addr is None:
        return None, "寄存器地址无效"
    try:
        slave_id = int(dev_conf.get("slave_id", 1))
    except (TypeError, ValueError):
        return None, "从站地址无效"
    resolved_path = os.path.realpath(port_path)
    lock = get_port_lock(resolved_path)
    return (lock, resolved_path, addr, slave_id), ""


def read_register(dev_conf, port_map, baudrate, timeout, function):
    session, err = _session(dev_conf, port_map, baudrate, timeout)
    if session is None:
        return False, err, None
    lock, port_path, addr, slave_id = session
    method_name = "read_input_registers" if function == "input" else "read_holding_registers"
    with lock:
        client = _client(port_path, baudrate, timeout)
        if client is None:
            return False, "串口连接失败", None
        try:
            result = _invoke(
                getattr(client, method_name), addr, slave_id, count=1
            )
            if result.isError():
                return False, f"Modbus 错误: {result}", None
            return True, "读取成功", result.registers[0]
        except Exception as exc:
            _drop(port_path, baudrate, timeout)
            return False, f"异常: {exc}", None


def read_bit(dev_conf, port_map, baudrate, timeout, function):
    if function == "holding":
        ok, msg, raw = read_register(dev_conf, port_map, baudrate, timeout, "holding")
        if not ok:
            return False, msg, None
        return True, "读取成功", bool(raw)
    session, err = _session(dev_conf, port_map, baudrate, timeout)
    if session is None:
        return False, err, None
    lock, port_path, addr, slave_id = session
    method_name = "read_coils" if function == "coil" else "read_discrete_inputs"
    with lock:
        client = _client(port_path, baudrate, timeout)
        if client is None:
            return False, "串口连接失败", None
        try:
            result = _invoke(getattr(client, method_name), addr, slave_id, count=1)
            if result.isError():
                return False, f"Modbus 错误: {result}", None
            return True, "读取成功", bool(result.bits[0])
        except Exception as exc:
            _drop(port_path, baudrate, timeout)
            return False, f"异常: {exc}", None


def write_register(dev_conf, port_map, baudrate, timeout, reg_value):
    session, err = _session(dev_conf, port_map, baudrate, timeout)
    if session is None:
        return False, err
    lock, port_path, addr, slave_id = session
    reg_value = max(0, min(65535, int(reg_value)))
    with lock:
        client = _client(port_path, baudrate, timeout)
        if client is None:
            return False, "串口连接失败"
        try:
            result = _invoke(
                client.write_register, addr, slave_id, value=reg_value
            )
            if result.isError():
                return False, f"Modbus 错误: {result}"
            return True, "写入成功"
        except Exception as exc:
            _drop(port_path, baudrate, timeout)
            return False, f"异常: {exc}"


def write_bit(dev_conf, port_map, baudrate, timeout, on, function):
    if function == "holding":
        ok, msg = write_register(dev_conf, port_map, baudrate, timeout, 1 if on else 0)
        return ok, msg
    session, err = _session(dev_conf, port_map, baudrate, timeout)
    if session is None:
        return False, err
    lock, port_path, addr, slave_id = session
    with lock:
        client = _client(port_path, baudrate, timeout)
        if client is None:
            return False, "串口连接失败"
        try:
            result = _invoke(client.write_coil, addr, slave_id, value=bool(on))
            if result.isError():
                return False, f"Modbus 错误: {result}"
            return True, "写入成功"
        except Exception as exc:
            _drop(port_path, baudrate, timeout)
            return False, f"异常: {exc}"
