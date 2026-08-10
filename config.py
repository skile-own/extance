import json
import threading
from pathlib import Path

CONFIG_PATH = Path(__file__).parent / "config.json"

_lock = threading.Lock()
_cfg = None


def load_config():
    global _cfg
    with open(CONFIG_PATH, encoding="utf-8") as f:
        _cfg = json.load(f)
    return _cfg


def get_config():
    global _cfg
    if _cfg is None:
        with _lock:
            if _cfg is None:
                load_config()
    return _cfg


def reload_config():
    with _lock:
        return load_config()
