"""
增强版自动控制服务 - 包含计算通道功能
"""

import math
import threading
import time

from modules import modbus_ai, modbus_ao, modbus_di, modbus_do
from modules.channel_manager import load_config
from modules.electrolyzer import write_setpoint
from modules.logic_engine import apply_rules, as_bool
from modules.calculator import calculate_channel, sync_calculations

_runtime = None
_runtime_lock = threading.Lock()


def _safe_value(cfg, spec):
    if spec.get("source") == "electrolyzer":
        return float(cfg["electrolyzer"].get("min", 0))
    kind = spec.get("channel_type")
    channel = cfg["channels"].get(kind, {}).get(str(spec.get("channel_id")), {})
    if kind == "do":
        return False
    try:
        return float(channel.get("min", 0))
    except (TypeError, ValueError):
        return 0.0


def _coerce(spec, value):
    if spec.get("source") == "electrolyzer" or spec.get("channel_type") == "ao":
        return float(value)
    if spec.get("channel_type") == "do":
        return as_bool(value)
    return value


class Runtime:
    def __init__(self):
        self.mode = "idle"
        self.fault_reason = ""
        self.power_request = 0.0
        self.inputs_ok = True
        self.last_error = ""
        self.image = {}
        self.calc_results = {}  # 计算通道结果
        self.last_outputs = {}
        self._enter_run = False
        self._lock = threading.Lock()
        self._stop = False
        self._thread = None

    def start(self):
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop = False
            self._thread = threading.Thread(target=self._loop, name="waveware-scan", daemon=True)
            self._thread.start()

    def manual_allowed(self):
        with self._lock:
            return self.mode == "idle"

    def set_mode(self, mode):
        with self._lock:
            if mode == "idle":
                self.mode = "idle"
                self.fault_reason = ""
                self._enter_run = False
                return True, "已进入待机"
            if mode != "run":
                return False, "模式无效"
            if self.mode == "fault":
                return False, "故障已锁定，请先回到待机"
            if self.mode != "run":
                self.last_outputs = {}
                self._enter_run = True
            self.mode = "run"
            self.fault_reason = ""
            return True, "已进入运行"

    def set_power(self, value):
        cfg = load_config()
        low = float(cfg["electrolyzer"].get("min", 0))
        high = float(cfg["electrolyzer"].get("max", 100))
        if low > high:
            low, high = high, low
        try:
            number = float(value)
        except (TypeError, ValueError):
            return False, "电源设定需为数字"
        if not math.isfinite(number) or number < low or number > high:
            return False, f"电源设定需在 {low:g} 到 {high:g} 之间"
        with self._lock:
            self.power_request = number
        return True, "电源设定已更新"

    def snapshot(self):
        cfg = load_config()
        with self._lock:
            rows = []
            
            # 添加普通信号
            for name, spec in cfg["signals"].items():
                point = self.image.get(name, {})
                if spec.get("source") == "electrolyzer":
                    unit = cfg["electrolyzer"].get("unit", "")
                else:
                    channel = cfg["channels"].get(spec.get("channel_type"), {}).get(str(spec.get("channel_id")), {})
                    unit = channel.get("unit", "")
                rows.append({
                    "name": name,
                    "direction": spec.get("direction"),
                    "source": spec.get("source"),
                    "value": point.get("value"),
                    "ok": bool(point.get("ok", False)),
                    "error": point.get("error", ""),
                    "unit": unit,
                    "type": "signal"
                })
            
            # 添加计算通道结果
            for calc_id, result in self.calc_results.items():
                calc_config = cfg.get("calculations", {}).get(calc_id, {})
                rows.append({
                    "name": calc_config.get("name", calc_id),
                    "direction": "output",
                    "source": "calculation",
                    "value": result.get("value"),
                    "ok": result.get("ok", False),
                    "error": result.get("error", ""),
                    "unit": calc_config.get("output_unit", ""),
                    "type": "calculation"
                })
            
            return {
                "mode": self.mode,
                "fault_reason": self.fault_reason,
                "power_request": self.power_request,
                "inputs_ok": self.inputs_ok,
                "last_error": self.last_error,
                "signals": rows,
            }

    def _loop(self):
        while not self._stop:
            started = time.time()
            interval = 0.5
            try:
                interval = self.cycle()
            except Exception as exc:
                with self._lock:
                    self.last_error = f"扫描异常: {exc}"
            delay = max(0.05, float(interval) - (time.time() - started))
            time.sleep(delay)

    def cycle(self):
        cfg = load_config()
        readings = self._read_inputs(cfg)

        with self._lock:
            self._apply_readings(cfg, readings)
            image_snapshot = {name: dict(point) for name, point in self.image.items()}

        # 执行计算通道（使用加锁后的信号快照，避免并发读 self.image）
        calc_results = self._run_calculations(cfg, image_snapshot)

        with self._lock:
            self.calc_results = calc_results

            mode = self.mode
            if mode == "run" and not self.inputs_ok:
                self.mode = "fault"
                self.fault_reason = self._input_fault_text(cfg)
                mode = "fault"
            entering = self._enter_run
            self._enter_run = False
            power = self.power_request

            if entering:
                self.last_outputs = {}

            outputs = None if mode == "idle" else self._desired(cfg, mode, power, entering, calc_results)
        
        if outputs is not None:
            results = self._write_outputs(cfg, outputs)
            failed = [name for name, (ok, _msg, _value) in results.items() if not ok]
            with self._lock:
                for name, (ok, msg, value) in results.items():
                    self.last_outputs[name] = value
                    self.image[name] = {
                        "value": value,
                        "ok": ok,
                        "ts": time.time(),
                        "error": "" if ok else msg,
                    }
                if failed and self.mode == "run":
                    self.mode = "fault"
                    self.fault_reason = "输出写入失败: " + "、".join(failed)
        return cfg["scan_interval"]

    def _read_inputs(self, cfg):
        readings = {}
        timeout = cfg["io_timeout"]
        readers = {"ai": modbus_ai.read_channel, "di": modbus_di.read_channel}
        needed = set()
        
        for spec in cfg["signals"].values():
            if spec.get("direction") == "input" and spec.get("source") == "channel":
                needed.add((spec.get("channel_type"), str(spec.get("channel_id"))))
        
        for kind, cid in needed:
            dev = cfg["channels"].get(kind, {}).get(cid)
            reader = readers.get(kind)
            if not dev or not dev.get("enabled") or reader is None:
                continue
            ok, msg, value = reader(dev, cfg["ports"], cfg["baudrate"], timeout)
            readings[(kind, cid)] = (ok, msg, value, time.time())
        
        return readings

    def _run_calculations(self, cfg, image_snapshot):
        """执行所有计算通道"""
        results = {}
        calculations = cfg.get("calculations", {})
        sync_calculations(calculations)
        available = dict(image_snapshot)

        for calc_id, calc_config in calculations.items():
            if not calc_config.get("enabled", True):
                continue

            # 准备输入值
            input_values = {}

            for input_name, input_config in calc_config.get("inputs", {}).items():
                signal_name = input_config.get("signal")
                point = available.get(signal_name)

                if point is not None:
                    if point.get("ok") and point.get("value") is not None:
                        input_values[input_name] = point["value"]
                    elif "default" in input_config:
                        input_values[input_name] = input_config["default"]
                elif "default" in input_config:
                    input_values[input_name] = input_config["default"]

            # 执行计算
            success, msg, result = calculate_channel(calc_id, input_values, config=calc_config)
            ts = time.time()

            results[calc_id] = {
                "value": result,
                "ok": success,
                "error": msg if not success else "",
                "ts": ts
            }

            output_signal = calc_config.get("output_signal")
            if success and output_signal and output_signal not in cfg.get("signals", {}):
                available[output_signal] = {"value": result, "ok": True, "ts": ts}

        return results

    def _apply_readings(self, cfg, readings):
        now = time.time()
        stale_after = float(cfg["safety"]["stale_timeout_s"])
        input_ok = True
        has_input = False
        
        for name, spec in cfg["signals"].items():
            if spec.get("direction") != "input":
                continue
            has_input = True
            kind = spec.get("channel_type")
            cid = str(spec.get("channel_id"))
            channel = cfg["channels"].get(kind, {}).get(cid)
            previous = self.image.get(name, {})
            
            if not channel or not channel.get("enabled"):
                self.image[name] = {
                    "value": previous.get("value"),
                    "ok": False,
                    "ts": previous.get("ts", 0),
                    "error": "通道未启用",
                }
                input_ok = False
                continue
            
            reading = readings.get((kind, cid))
            if reading and reading[0]:
                self.image[name] = {"value": reading[2], "ok": True, "ts": reading[3], "error": ""}
            else:
                self.image[name] = {
                    "value": previous.get("value"),
                    "ok": False,
                    "ts": previous.get("ts", 0),
                    "error": reading[1] if reading else "无读数",
                }
            
            point = self.image[name]
            if point["ok"] and now - point["ts"] > stale_after:
                point["ok"] = False
                point["error"] = "数据过期"
            
            if not point["ok"]:
                input_ok = False
        
        self.inputs_ok = input_ok or not has_input

    def _input_fault_text(self, cfg):
        names = []
        for name, spec in cfg["signals"].items():
            if spec.get("direction") != "input":
                continue
            if not self.image.get(name, {}).get("ok", False):
                names.append(name)
        if not names:
            return "输入失效"
        return "输入失效: " + "、".join(names)

    def _desired(self, cfg, mode, power, entering, calc_results):
        specs = {
            name: spec for name, spec in cfg["signals"].items()
            if spec.get("direction") == "output"
        }
        desired = {name: _safe_value(cfg, spec) for name, spec in specs.items()}
        
        if mode == "fault":
            for item in cfg["safety"]["on_input_fault"]:
                name = item.get("signal")
                if name in specs:
                    desired[name] = _coerce(specs[name], item.get("value"))
            return desired
        
        if not entering:
            for name in desired:
                if name in self.last_outputs:
                    desired[name] = self.last_outputs[name]
        
        # 应用电解电源设定
        for name, spec in specs.items():
            if spec.get("source") == "electrolyzer":
                desired[name] = power

        # 应用计算通道输出到对应的信号（在逻辑规则之前，确保安全规则等逻辑动作可覆盖计算输出）
        for calc_id, result in calc_results.items():
            if not result["ok"]:
                continue
            calc_config = cfg.get("calculations", {}).get(calc_id, {})
            output_signal = calc_config.get("output_signal")

            if output_signal and output_signal in specs:
                desired[output_signal] = _coerce(specs[output_signal], result["value"])

        # 应用逻辑规则
        combined_image = self.image.copy()
        # 将计算通道结果也加入image，供规则使用
        for calc_id, result in calc_results.items():
            calc_config = cfg.get("calculations", {}).get(calc_id, {})
            output_signal = calc_config.get("output_signal")
            if output_signal and result["ok"]:
                combined_image[output_signal] = {
                    "value": result["value"],
                    "ok": result["ok"],
                    "ts": result["ts"]
                }

        ruled = apply_rules(cfg["logic"], combined_image)
        for name, value in ruled.items():
            if name in specs:
                desired[name] = _coerce(specs[name], value)

        return desired

    def _write_outputs(self, cfg, desired):
        results = {}
        timeout = cfg["io_timeout"]
        
        for name, value in desired.items():
            spec = cfg["signals"].get(name)
            if not spec:
                # 可能是计算通道输出，但尚未绑定到信号
                continue
                
            if spec.get("source") == "electrolyzer":
                ok, msg = write_setpoint(cfg["electrolyzer"], value, cfg["ports"], cfg["baudrate"], timeout)
                results[name] = (ok, msg, value)
                continue
            
            kind = spec.get("channel_type")
            channel = cfg["channels"].get(kind, {}).get(str(spec.get("channel_id")))
            if not channel or not channel.get("enabled"):
                results[name] = (False, "通道未启用", value)
                continue
            
            if kind == "ao":
                ok, msg = modbus_ao.write_channel(channel, value, cfg["ports"], cfg["baudrate"], timeout)
            else:
                ok, msg = modbus_do.set_channel(channel, bool(value), cfg["ports"], cfg["baudrate"], timeout)
            results[name] = (ok, msg, value)
        
        return results


def get_runtime():
    global _runtime
    with _runtime_lock:
        if _runtime is None:
            _runtime = Runtime()
        return _runtime


def start_runtime():
    get_runtime().start()