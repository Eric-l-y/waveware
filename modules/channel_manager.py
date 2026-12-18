import json
import math
import os
import re
import threading
import uuid

CONFIG_PATH = os.environ.get("WAVEWARE_CONFIG") or os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "config.json")
)
_lock = threading.RLock()
TYPES = ("ai", "di", "ao", "do")
REGISTER_RE = re.compile(r"^0x[0-9A-Fa-f]{1,4}$")
FUNCTIONS = {
    "ai": ("holding", "input"),
    "di": ("holding", "discrete", "coil"),
    "ao": ("holding",),
    "do": ("holding", "coil"),
}
CHANNEL_FIELDS = (
    "enabled", "port", "slave_id", "register", "function",
    "scale", "offset", "unit", "min", "max", "desc",
)


def _empty():
    return {
        "ports": {
            "A": "/dev/rs485_portA",
            "B": "/dev/rs485_portB",
            "C": "/dev/rs485_portC",
            "D": "/dev/rs485_portD",
        },
        "baudrate": 9600,
        "scan_interval": 0.5,
        "io_timeout": 0.5,
        "channels": {kind: {} for kind in TYPES},
        "signals": {},
        "electrolyzer": {
            "enabled": False,
            "port": "B",
            "slave_id": 1,
            "setpoint_register": "0x0000",
            "scale": 1,
            "unit": "A",
            "min": 0,
            "max": 100,
        },
        "logic": [],
        "calculations": {},
        "safety": {"stale_timeout_s": 3, "on_input_fault": []},
        "pid": {
            "kp": 1.0,
            "ki": 0.1,
            "kd": 0.05,
            "setpoint": 25.0,
            "output_min": 0.0,
            "output_max": 10.0,
        },
    }


def _num(raw, key, default):
    try:
        val = float(raw.get(key, default))
        return val if math.isfinite(val) else float(default)
    except (TypeError, ValueError):
        return float(default)


def _clean_channel(kind, raw):
    raw = raw if isinstance(raw, dict) else {}
    function = raw.get("function") or ("discrete" if kind == "di" else "holding")
    if function not in FUNCTIONS[kind]:
        function = FUNCTIONS[kind][0]
    try:
        slave = int(raw.get("slave_id", 1))
    except (TypeError, ValueError):
        slave = 1
    low = _num(raw, "min", 0)
    high = _num(raw, "max", 10 if kind == "ao" else 100)
    return {
        "enabled": bool(raw.get("enabled", True)),
        "port": str(raw.get("port") or "A"),
        "slave_id": min(247, max(1, slave)),
        "register": str(raw.get("register") or "0x0000"),
        "function": function,
        "scale": _num(raw, "scale", 1000 if kind == "ao" else 1),
        "offset": _num(raw, "offset", 0),
        "unit": str(raw.get("unit") if raw.get("unit") is not None else ("V" if kind == "ao" else "")),
        "min": low,
        "max": high,
        "desc": str(raw.get("desc") or ""),
    }


def _clean_signal(raw):
    raw = raw if isinstance(raw, dict) else {}
    source = raw.get("source")
    if source not in ("channel", "electrolyzer"):
        source = "channel"
    direction = raw.get("direction")
    channel_type = raw.get("channel_type")
    if source == "electrolyzer":
        direction = "output"
        channel_type = ""
        channel_id = ""
    else:
        if channel_type not in TYPES:
            channel_type = "ai"
        direction = "input" if channel_type in ("ai", "di") else "output"
        channel_id = str(raw.get("channel_id") or "")
    return {
        "direction": direction,
        "source": source,
        "channel_type": channel_type,
        "channel_id": channel_id,
    }


def _normalize(cfg):
    base = _empty()
    if not isinstance(cfg, dict):
        return base
    channels = cfg.get("channels") if isinstance(cfg.get("channels"), dict) else {}
    legacy = cfg.get("devices") if isinstance(cfg.get("devices"), dict) else {}
    if not any(isinstance(channels.get(kind), dict) and channels.get(kind) for kind in TYPES):
        for kind in TYPES:
            if isinstance(legacy.get(kind), dict) and legacy.get(kind):
                channels[kind] = legacy[kind]
    ports = cfg.get("ports") if isinstance(cfg.get("ports"), dict) else None
    if ports:
        cleaned_ports = {
            str(key): str(path)
            for key, path in ports.items()
            if str(key) and not str(key).startswith("_") and str(path)
        }
        if cleaned_ports:
            base["ports"] = cleaned_ports
    try:
        base["baudrate"] = int(cfg.get("baudrate", 9600))
    except (TypeError, ValueError):
        pass
    try:
        base["scan_interval"] = min(5.0, max(0.1, float(cfg.get("scan_interval", 0.5))))
    except (TypeError, ValueError):
        pass
    try:
        base["io_timeout"] = min(3.0, max(0.1, float(cfg.get("io_timeout", 0.5))))
    except (TypeError, ValueError):
        pass
    for kind in TYPES:
        source = channels.get(kind) if isinstance(channels.get(kind), dict) else {}
        base["channels"][kind] = {
            str(cid): _clean_channel(kind, dev)
            for cid, dev in source.items()
            if not str(cid).startswith("_") and isinstance(dev, dict)
        }
    signals = cfg.get("signals") if isinstance(cfg.get("signals"), dict) else {}
    base["signals"] = {
        str(name): _clean_signal(spec)
        for name, spec in signals.items()
        if str(name).strip() and not str(name).strip().startswith("_") and isinstance(spec, dict)
    }
    el = cfg.get("electrolyzer") if isinstance(cfg.get("electrolyzer"), dict) else {}
    base["electrolyzer"] = _clean_electrolyzer(el, base["electrolyzer"])
    logic = cfg.get("logic") if isinstance(cfg.get("logic"), list) else []
    cleaned_rules = []
    for rule in logic:
        if isinstance(rule, dict):
            cleaned_rules.append(_clean_rule(rule))
    base["logic"] = cleaned_rules
    base["calculations"] = _clean_calculations(cfg.get("calculations"))
    safety = cfg.get("safety") if isinstance(cfg.get("safety"), dict) else {}
    try:
        base["safety"]["stale_timeout_s"] = min(30.0, max(0.5, float(safety.get("stale_timeout_s", 3))))
    except (TypeError, ValueError):
        pass
    actions = safety.get("on_input_fault")
    if isinstance(actions, list):
        base["safety"]["on_input_fault"] = [
            {"signal": str(item.get("signal") or ""), "value": item.get("value")}
            for item in actions
            if isinstance(item, dict) and str(item.get("signal") or "").strip()
        ]
    if isinstance(cfg.get("pid"), dict):
        merged_pid = dict(base["pid"])
        merged_pid.update(cfg["pid"])
        base["pid"] = merged_pid
    return base


def _clean_electrolyzer(raw, fallback):
    out = dict(fallback)
    out["enabled"] = bool(raw.get("enabled", False))
    if raw.get("port"):
        out["port"] = str(raw.get("port"))
    try:
        out["slave_id"] = min(247, max(1, int(raw.get("slave_id", out["slave_id"]))))
    except (TypeError, ValueError):
        pass
    reg = str(raw.get("setpoint_register") or out["setpoint_register"])
    out["setpoint_register"] = reg
    out["scale"] = _num(raw, "scale", out["scale"])
    out["min"] = _num(raw, "min", out["min"])
    out["max"] = _num(raw, "max", out["max"])
    if raw.get("unit") is not None:
        out["unit"] = str(raw.get("unit"))
    return out


def _clean_rule(raw):
    rule_id = str(raw.get("id") or uuid.uuid4().hex[:8])
    level = raw.get("level") if raw.get("level") in ("safety", "normal") else "normal"
    when = raw.get("when") if isinstance(raw.get("when"), dict) else {}
    actions = raw.get("actions") if isinstance(raw.get("actions"), list) else []
    return {
        "id": rule_id,
        "name": str(raw.get("name") or "未命名规则"),
        "level": level,
        "enabled": bool(raw.get("enabled", True)),
        "when": {
            "signal": str(when.get("signal") or ""),
            "op": when.get("op") if when.get("op") in (">", ">=", "<", "<=", "==", "!=") else ">",
            "value": when.get("value", 0),
        },
        "actions": [
            {"signal": str(item.get("signal") or ""), "value": item.get("value")}
            for item in actions
            if isinstance(item, dict)
        ][:8],
    }


def _optional_num(value):
    if value is None or value == "":
        return None
    try:
        val = float(value)
        return val if math.isfinite(val) else None
    except (TypeError, ValueError):
        return None


def _clean_calculation(raw, fallback_name=""):
    raw = raw if isinstance(raw, dict) else {}
    inputs = {}
    raw_inputs = raw.get("inputs") if isinstance(raw.get("inputs"), dict) else {}
    for var_name, spec in raw_inputs.items():
        var_key = str(var_name or "").strip()
        if not var_key or not isinstance(spec, dict):
            continue
        item = {"signal": str(spec.get("signal") or "").strip()}
        if "default" in spec and spec.get("default") is not None and spec.get("default") != "":
            try:
                val = float(spec["default"])
                if math.isfinite(val):
                    item["default"] = val
            except (TypeError, ValueError):
                pass
        inputs[var_key] = item
    constants = {}
    raw_constants = raw.get("constants") if isinstance(raw.get("constants"), dict) else {}
    for const_name, const_val in raw_constants.items():
        const_key = str(const_name or "").strip()
        if not const_key:
            continue
        try:
            val = float(const_val)
            if math.isfinite(val):
                constants[const_key] = val
        except (TypeError, ValueError):
            continue
    cleaned = {
        "name": str(raw.get("name") or fallback_name),
        "enabled": bool(raw.get("enabled", True)),
        "formula": str(raw.get("formula") or "").strip(),
        "inputs": inputs,
        "output_signal": str(raw.get("output_signal") or "").strip(),
        "output_scale": _num(raw, "output_scale", 1),
        "output_offset": _num(raw, "output_offset", 0),
        "output_min": _optional_num(raw.get("output_min")),
        "output_max": _optional_num(raw.get("output_max")),
        "output_unit": str(raw.get("output_unit") or ""),
        "description": str(raw.get("description") or ""),
    }
    if constants:
        cleaned["constants"] = constants
    return cleaned


def _clean_calculations(raw):
    if not isinstance(raw, dict):
        return {}
    cleaned = {}
    for calc_id, spec in raw.items():
        key = str(calc_id or "").strip()
        if key and not key.startswith("_") and isinstance(spec, dict):
            cleaned[key] = _clean_calculation(spec, key)
    return cleaned


def _read():
    with open(CONFIG_PATH, "r", encoding="utf-8") as handle:
        return _normalize(json.load(handle))


def _write(cfg):
    cfg = _normalize(cfg)
    folder = os.path.dirname(CONFIG_PATH)
    os.makedirs(folder, exist_ok=True)
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(cfg, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    os.replace(tmp, CONFIG_PATH)
    return cfg


def load_config():
    with _lock:
        return _read()


def save_config(cfg):
    with _lock:
        return _write(cfg)


def _next_id(channels):
    nums = []
    for cid in channels:
        try:
            nums.append(int(cid))
        except ValueError:
            continue
    return str(max(nums, default=0) + 1)


def validate_channel(kind, raw, ports, existing=None):
    if kind not in TYPES:
        return None, "通道类型无效"
    merged = dict(existing or {})
    merged.update(raw or {})
    if not str(merged.get("register") or "").strip():
        merged["register"] = "0x0000"
    if merged.get("function") not in FUNCTIONS[kind]:
        if "function" in (raw or {}):
            return None, "功能码与通道类型不匹配"
    cleaned = _clean_channel(kind, merged)
    if cleaned["port"] not in ports:
        return None, "串口别名不存在"
    if not REGISTER_RE.match(str(merged.get("register") or "")):
        return None, "寄存器需写成 0x 开头的十六进制"
    cleaned["register"] = str(merged.get("register"))
    if cleaned["function"] not in FUNCTIONS[kind]:
        return None, "功能码与通道类型不匹配"
    if cleaned["min"] > cleaned["max"]:
        return None, "最小值不能大于最大值"
    if not cleaned["desc"]:
        cleaned["desc"] = f"{kind.upper()}"
    return cleaned, ""


def add_channel(kind, fields=None):
    with _lock:
        cfg = _read()
        cid = _next_id(cfg["channels"][kind])
        cleaned, msg = validate_channel(kind, fields or {}, cfg["ports"])
        if cleaned is None:
            return False, msg, None
        if not (fields or {}).get("desc"):
            cleaned["desc"] = f"{kind.upper()}-{cid}"
        cfg["channels"][kind][cid] = cleaned
        _write(cfg)
        return True, "已添加", cid


def update_channel(kind, cid, fields):
    with _lock:
        cfg = _read()
        current = cfg["channels"].get(kind, {}).get(str(cid))
        if current is None:
            return False, "通道不存在"
        unknown = [key for key in (fields or {}) if key not in CHANNEL_FIELDS]
        if unknown:
            return False, "包含无法识别的字段"
        cleaned, msg = validate_channel(kind, fields or {}, cfg["ports"], current)
        if cleaned is None:
            return False, msg
        cfg["channels"][kind][str(cid)] = cleaned
        _write(cfg)
        return True, "已更新"


def update_device(kind, cid, fields):
    ok, msg = update_channel(kind, cid, fields)
    return ok, msg


def delete_channel(kind, cid):
    with _lock:
        cfg = _read()
        cid = str(cid)
        if cid not in cfg["channels"].get(kind, {}):
            return False, "通道不存在"
        used = [
            name for name, spec in cfg["signals"].items()
            if spec.get("source") == "channel"
            and spec.get("channel_type") == kind
            and spec.get("channel_id") == cid
        ]
        if used:
            return False, "仍被信号绑定: " + "、".join(used)
        del cfg["channels"][kind][cid]
        _write(cfg)
        return True, "已删除"


def _output_spec(spec):
    return spec.get("direction") == "output"


def _input_spec(spec):
    return spec.get("direction") == "input"


def validate_signal(cfg, spec):
    cleaned = _clean_signal(spec)
    if cleaned["source"] == "electrolyzer":
        return cleaned, ""
    kind = cleaned["channel_type"]
    cid = cleaned["channel_id"]
    if cid not in cfg["channels"].get(kind, {}):
        return None, "绑定的通道不存在"
    return cleaned, ""


def save_signal(name, spec):
    name = str(name or "").strip()
    if not name or len(name) > 32:
        return False, "信号名需为 1 到 32 个字符"
    with _lock:
        cfg = _read()
        cleaned, msg = validate_signal(cfg, spec)
        if cleaned is None:
            return False, msg
        existing = cfg["signals"].get(name)
        if existing and existing.get("direction") != cleaned["direction"]:
            used = [
                rule["name"]
                for rule in cfg["logic"]
                if rule["when"]["signal"] == name
                or any(item["signal"] == name for item in rule["actions"])
            ]
            if any(item["signal"] == name for item in cfg["safety"]["on_input_fault"]):
                used.append("安全输出")
            if used:
                return False, "信号仍被逻辑或安全策略引用，不能更改方向: " + "、".join(used)
        cfg["signals"][name] = cleaned
        _write(cfg)
        return True, "已保存"


def rename_signal(old_name, new_name):
    old_name = str(old_name or "").strip()
    new_name = str(new_name or "").strip()
    if not new_name or len(new_name) > 32:
        return False, "信号名需为 1 到 32 个字符"
    with _lock:
        cfg = _read()
        if old_name not in cfg["signals"]:
            return False, "信号不存在"
        if old_name == new_name:
            return True, "已保存"
        if new_name in cfg["signals"]:
            return False, "信号名已存在"
        rebuilt = {}
        for name, spec in cfg["signals"].items():
            rebuilt[new_name if name == old_name else name] = spec
        cfg["signals"] = rebuilt
        for rule in cfg["logic"]:
            if rule["when"]["signal"] == old_name:
                rule["when"]["signal"] = new_name
            for item in rule["actions"]:
                if item["signal"] == old_name:
                    item["signal"] = new_name
        for item in cfg["safety"]["on_input_fault"]:
            if item["signal"] == old_name:
                item["signal"] = new_name
        for calc in cfg["calculations"].values():
            if calc.get("output_signal") == old_name:
                calc["output_signal"] = new_name
            for inp in calc.get("inputs", {}).values():
                if inp.get("signal") == old_name:
                    inp["signal"] = new_name
        _write(cfg)
        return True, "已重命名"


def delete_signal(name):
    with _lock:
        cfg = _read()
        if name not in cfg["signals"]:
            return False, "信号不存在"
        used = []
        for rule in cfg["logic"]:
            if rule["when"]["signal"] == name or any(item["signal"] == name for item in rule["actions"]):
                used.append(rule["name"])
        if any(item["signal"] == name for item in cfg["safety"]["on_input_fault"]):
            used.append("安全输出")
        if used:
            return False, "仍被逻辑使用: " + "、".join(used)
        del cfg["signals"][name]
        _write(cfg)
        return True, "已删除"


def _coerce_for_signal(spec, value):
    if spec.get("source") == "electrolyzer" or spec.get("channel_type") == "ao":
        val = float(value)
        if not math.isfinite(val):
            raise ValueError("数值必须是有限数字")
        return val
    if spec.get("channel_type") == "do":
        from modules.logic_engine import as_bool
        return as_bool(value)
    return value


def _validate_rule(cfg, raw):
    rule = _clean_rule(raw)
    when_name = rule["when"]["signal"]
    when_spec = cfg["signals"].get(when_name)
    if when_spec is None or not _input_spec(when_spec):
        return None, "条件必须引用输入信号"
    if when_spec.get("channel_type") == "di":
        from modules.logic_engine import as_bool
        rule["when"]["value"] = as_bool(rule["when"]["value"])
    else:
        try:
            val = float(rule["when"]["value"])
        except (TypeError, ValueError):
            return None, "条件阈值需为数字"
        if not math.isfinite(val):
            return None, "条件阈值需为有限数字"
        rule["when"]["value"] = val
    if not rule["actions"]:
        return None, "规则至少要有一个输出动作"
    coerced = []
    for action in rule["actions"]:
        spec = cfg["signals"].get(action["signal"])
        if spec is None or not _output_spec(spec):
            return None, "动作必须引用输出信号"
        try:
            coerced.append({"signal": action["signal"], "value": _coerce_for_signal(spec, action["value"])})
        except (TypeError, ValueError):
            return None, "动作值无效"
    rule["actions"] = coerced
    return rule, ""


def add_rule(raw):
    with _lock:
        cfg = _read()
        rule, msg = _validate_rule(cfg, raw or {})
        if rule is None:
            return False, msg, None
        cfg["logic"].append(rule)
        _write(cfg)
        return True, "已添加", rule["id"]


def update_rule(rule_id, raw):
    with _lock:
        cfg = _read()
        found = next((rule for rule in cfg["logic"] if rule["id"] == str(rule_id)), None)
        if found is None:
            return False, "规则不存在"
        merged = dict(found)
        merged.update(raw or {})
        merged["id"] = found["id"]
        rule, msg = _validate_rule(cfg, merged)
        if rule is None:
            return False, msg
        cfg["logic"] = [rule if item["id"] == found["id"] else item for item in cfg["logic"]]
        _write(cfg)
        return True, "已更新"


def delete_rule(rule_id):
    with _lock:
        cfg = _read()
        kept = [rule for rule in cfg["logic"] if rule["id"] != str(rule_id)]
        if len(kept) == len(cfg["logic"]):
            return False, "规则不存在"
        cfg["logic"] = kept
        _write(cfg)
        return True, "已删除"


def save_safety(payload):
    with _lock:
        cfg = _read()
        try:
            timeout = float(payload.get("stale_timeout_s", cfg["safety"]["stale_timeout_s"]))
        except (TypeError, ValueError):
            return False, "失效时间需为数字"
        if not math.isfinite(timeout) or not 0.5 <= timeout <= 30:
            return False, "失效时间需在 0.5 到 30 秒之间"
        actions = []
        for item in payload.get("on_input_fault") or []:
            if not isinstance(item, dict):
                return False, "安全输出格式无效"
            name = str(item.get("signal") or "").strip()
            spec = cfg["signals"].get(name)
            if spec is None or not _output_spec(spec):
                return False, f"安全输出需绑定已有输出信号: {name or '空'}"
            try:
                actions.append({"signal": name, "value": _coerce_for_signal(spec, item.get("value"))})
            except (TypeError, ValueError):
                return False, "安全输出的值无效"
        cfg["safety"] = {"stale_timeout_s": timeout, "on_input_fault": actions}
        _write(cfg)
        return True, "已保存"


def save_settings(payload):
    with _lock:
        cfg = _read()
        try:
            baudrate = int(payload.get("baudrate", cfg["baudrate"]))
            interval = float(payload.get("scan_interval", cfg["scan_interval"]))
            timeout = float(payload.get("io_timeout", cfg["io_timeout"]))
        except (TypeError, ValueError):
            return False, "通信参数需为数字"
        if baudrate < 1200 or baudrate > 256000:
            return False, "波特率超出范围"
        if not math.isfinite(interval) or not 0.1 <= interval <= 5:
            return False, "扫描周期需在 0.1 到 5 秒之间"
        if not math.isfinite(timeout) or not 0.1 <= timeout <= 3:
            return False, "通信超时需在 0.1 到 3 秒之间"
        ports = payload.get("ports", cfg["ports"])
        if not isinstance(ports, dict) or not ports:
            return False, "至少保留一个串口"
        cleaned_ports = {}
        for key, path in ports.items():
            alias = str(key).strip()
            device = str(path).strip()
            if not alias or not device:
                return False, "串口别名和路径都不能为空"
            cleaned_ports[alias] = device
        used = {dev["port"] for kind in TYPES for dev in cfg["channels"][kind].values()}
        el_port = str((payload.get("electrolyzer") or cfg["electrolyzer"]).get("port") or "")
        if el_port:
            used.add(el_port)
        missing = sorted(port for port in used if port not in cleaned_ports)
        if missing:
            return False, "仍有通道使用串口 " + "、".join(missing)
        el_raw = payload.get("electrolyzer", cfg["electrolyzer"])
        if not isinstance(el_raw, dict):
            return False, "电解电源配置无效"
        el = _clean_electrolyzer(el_raw, cfg["electrolyzer"])
        if el["port"] not in cleaned_ports:
            return False, "电解电源的串口别名不存在"
        if not REGISTER_RE.match(str(el_raw.get("setpoint_register", el["setpoint_register"]))):
            return False, "电解电源寄存器需写成 0x 开头的十六进制"
        el["setpoint_register"] = str(el_raw.get("setpoint_register", el["setpoint_register"]))
        if el["min"] > el["max"]:
            return False, "电解电源量程无效"
        cfg["baudrate"] = baudrate
        cfg["scan_interval"] = interval
        cfg["io_timeout"] = timeout
        cfg["ports"] = cleaned_ports
        cfg["electrolyzer"] = el
        _write(cfg)
        from modules.modbus_common import invalidate_clients
        invalidate_clients()
        return True, "已保存"


def _validate_calculation(calc_id, raw):
    key = str(calc_id or "").strip()
    if not key:
        return None, None, "需要提供计算通道ID"
    if not isinstance(raw, dict):
        return None, None, "需要提供配置数据"
    cleaned = _clean_calculation(raw, key)
    if not cleaned["formula"]:
        return None, None, "需要提供计算公式"
    from modules.calculator import validate_formula
    ok_formula, err_formula = validate_formula(cleaned["formula"])
    if not ok_formula:
        return None, None, err_formula
    if not cleaned["inputs"]:
        return None, None, "需要至少一个输入"
    for var_name in cleaned["inputs"]:
        if not var_name.isidentifier() or var_name.startswith("_"):
            return None, None, f"无效的输入变量名: {var_name}"
    for const_name in cleaned.get("constants", {}):
        if not const_name.isidentifier() or const_name.startswith("_"):
            return None, None, f"无效的常量名: {const_name}"
    if cleaned["output_min"] is not None and cleaned["output_max"] is not None:
        if cleaned["output_min"] > cleaned["output_max"]:
            return None, None, "输出最小值不能大于最大值"
    return key, cleaned, ""


def save_calculation(calc_id, raw, create_only=False):
    key, cleaned, msg = _validate_calculation(calc_id, raw)
    if cleaned is None:
        return False, msg, None
    with _lock:
        cfg = _read()
        if create_only and key in cfg["calculations"]:
            return False, f"计算通道 {key} 已存在", None
        cfg["calculations"][key] = cleaned
        _write(cfg)
        return True, "已保存", cleaned


def delete_calculation(calc_id):
    key = str(calc_id or "").strip()
    with _lock:
        cfg = _read()
        if key not in cfg["calculations"]:
            return False, f"计算通道 {key} 不存在"
        del cfg["calculations"][key]
        _write(cfg)
        return True, f"计算通道 {key} 删除成功"


PID_NUMERIC_FIELDS = ("kp", "ki", "kd", "setpoint", "output_min", "output_max")


def save_pid(payload):
    if not isinstance(payload, dict) or not payload:
        return False, "需要提供有效的 PID 参数", None
    unknown = [k for k in payload if k not in PID_NUMERIC_FIELDS]
    if unknown:
        return False, f"包含不支持的 PID 字段: {', '.join(unknown)}", None
    updates = {}
    for k, v in payload.items():
        if isinstance(v, bool):
            return False, f"PID 参数 {k} 需为数字", None
        try:
            num = float(v)
        except (TypeError, ValueError):
            return False, f"PID 参数 {k} 需为数字", None
        if not math.isfinite(num):
            return False, f"PID 参数 {k} 必须是有限数字", None
        updates[k] = num
    with _lock:
        cfg = _read()
        merged = dict(cfg.get("pid") or {})
        merged.update(updates)
        if float(merged.get("output_min", 0.0)) > float(merged.get("output_max", 10.0)):
            return False, "PID 输出最小值不能大于最大值", None
        cfg["pid"] = merged
        _write(cfg)
        return True, "PID 参数已更新", updates
