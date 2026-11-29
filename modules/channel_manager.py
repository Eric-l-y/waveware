import json, os

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "config.json")


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_config(cfg):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def get_devices(dev_type):
    return load_config()["devices"].get(dev_type, {})


def update_device(dev_type, dev_id, updates):
    cfg = load_config()
    devs = cfg["devices"].setdefault(dev_type, {})
    if dev_id not in devs:
        return False, "设备不存在"
    devs[dev_id].update(updates)
    save_config(cfg)
    return True, "已更新"
