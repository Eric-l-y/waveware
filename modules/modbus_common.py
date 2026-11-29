import threading
from pymodbus.client import ModbusSerialClient

_port_locks = {}
_locks_guard = threading.Lock()


def get_port_lock(port_key):
    with _locks_guard:
        if port_key not in _port_locks:
            _port_locks[port_key] = threading.Lock()
        return _port_locks[port_key]


def get_client(port_path, baudrate=9600):
    return ModbusSerialClient(
        port=port_path,
        baudrate=baudrate,
        parity='N',
        stopbits=1,
        bytesize=8,
        timeout=1
    )
