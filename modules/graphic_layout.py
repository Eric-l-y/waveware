import json
import os
import threading
import uuid
from datetime import datetime

LAYOUT_PATH = os.environ.get("WAVEWARE_GRAPHIC_LAYOUT") or os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "graphic_layout.json")
)
_lock = threading.RLock()
HISTORY_LIMIT = 30
ELEMENT_LIMIT = 200
TYPES = ("rectangle", "text", "valueBox")
EFFECTS = ("none", "blink", "bgBlink", "colorChange")


def _num(raw, key, default, low, high):
    try:
        value = float(raw.get(key, default))
    except (TypeError, ValueError):
        value = float(default)
    return max(low, min(high, value))


def _text(raw, key, limit, default=""):
    value = raw.get(key, default)
    if value is None:
        value = default
    return str(value)[:limit]


def _color(raw, key, default):
    value = str(raw.get(key) or default).strip()
    if len(value) == 7 and value.startswith("#"):
        hexpart = value[1:]
        if all(ch in "0123456789abcdefABCDEF" for ch in hexpart):
            return "#" + hexpart.lower()
    return default


def _clean_effect(raw):
    raw = raw if isinstance(raw, dict) else {}
    kind = raw.get("type") if raw.get("type") in EFFECTS else "none"
    return {
        "type": kind,
        "threshold": _num(raw, "threshold", 0, -1e9, 1e9),
        "color": _color(raw, "color", "#ff0000"),
    }


def _clean_element(raw):
    if not isinstance(raw, dict) or raw.get("type") not in TYPES:
        return None
    kind = raw.get("type")
    element = {
        "id": _text(raw, "id", 64) or uuid.uuid4().hex[:12],
        "type": kind,
        "x": _num(raw, "x", 0, -2000, 4000),
        "y": _num(raw, "y", 0, -2000, 4000),
        "width": _num(raw, "width", 120, 20, 2000),
        "height": _num(raw, "height", 60, 20, 2000),
        "label": _text(raw, "label", 80),
    }
    if kind == "rectangle":
        element.update({
            "text": _text(raw, "text", 80),
            "color": _color(raw, "color", "#d8d9da"),
            "backgroundColor": _color(raw, "backgroundColor", "#ffffff"),
            "borderColor": _color(raw, "borderColor", "#d1d5db"),
            "borderWidth": _num(raw, "borderWidth", 2, 1, 12),
        })
    elif kind == "text":
        element.update({
            "text": _text(raw, "text", 80, "标签文字"),
            "color": _color(raw, "color", "#374151"),
            "fontSize": _num(raw, "fontSize", 16, 8, 72),
        })
    else:
        element.update({
            "signalName": _text(raw, "signalName", 80),
            "unit": _text(raw, "unit", 16),
            "format": _text(raw, "format", 40, "{value} {unit}"),
            "color": _color(raw, "color", "#1f2937"),
            "fontSize": _num(raw, "fontSize", 24, 8, 72),
            "backgroundColor": _color(raw, "backgroundColor", "#f9fafb"),
            "borderColor": _color(raw, "borderColor", "#d1d5db"),
            "effect": _clean_effect(raw.get("effect")),
        })
    return element


def _clean_elements(raw):
    if not isinstance(raw, list):
        return []
    cleaned = []
    for item in raw[:ELEMENT_LIMIT]:
        element = _clean_element(item)
        if element:
            cleaned.append(element)
    return cleaned


def _empty():
    return {"elements": [], "history": []}


def _read():
    if not os.path.exists(LAYOUT_PATH):
        return _empty()
    try:
        with open(LAYOUT_PATH, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return _empty()
    if not isinstance(data, dict):
        return _empty()
    history = []
    for item in data.get("history") if isinstance(data.get("history"), list) else []:
        if not isinstance(item, dict):
            continue
        history.append({
            "id": _text(item, "id", 64) or uuid.uuid4().hex[:12],
            "saved_at": _text(item, "saved_at", 32),
            "elements": _clean_elements(item.get("elements")),
        })
    return {
        "elements": _clean_elements(data.get("elements")),
        "history": history[:HISTORY_LIMIT],
    }


def _write(data):
    folder = os.path.dirname(LAYOUT_PATH)
    os.makedirs(folder, exist_ok=True)
    tmp = LAYOUT_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    os.replace(tmp, LAYOUT_PATH)
    return data


def history_summary(data):
    return [
        {"id": item["id"], "saved_at": item["saved_at"], "count": len(item["elements"])}
        for item in data["history"]
    ]


def load_layout():
    with _lock:
        return _read()


def save_layout(elements):
    cleaned = _clean_elements(elements)
    with _lock:
        current = _read()
        changed = cleaned != current["elements"]
        if changed:
            if current["elements"] or current["history"]:
                current["history"].insert(0, {
                    "id": uuid.uuid4().hex[:12],
                    "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "elements": current["elements"],
                })
                current["history"] = current["history"][:HISTORY_LIMIT]
            current["elements"] = cleaned
            _write(current)
        return current, changed


def restore_layout(entry_id):
    with _lock:
        current = _read()
        match = next((item for item in current["history"] if item["id"] == str(entry_id or "")), None)
        if match is None:
            return None
        current["history"] = [item for item in current["history"] if item["id"] != match["id"]]
        if current["elements"] != match["elements"]:
            current["history"].insert(0, {
                "id": uuid.uuid4().hex[:12],
                "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "elements": current["elements"],
            })
        current["elements"] = match["elements"]
        current["history"] = current["history"][:HISTORY_LIMIT]
        _write(current)
        return current
