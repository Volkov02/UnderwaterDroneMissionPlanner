"""
Persistent settings manager.
Saves/loads rover parameters to JSON so they actually affect the app.
"""

import json
import os

SETTINGS_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "settings.json"
)

DEFAULTS = {
    "max_speed": 3.0,
    "max_depth": 50,
    "default_speed": 1.0,
    "default_pause_time": 10,
    "transfer_path": "",
    "protocol": "USB/SD-карта",
    "address": "",
}


def load_settings():
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            # Merge with defaults for any missing keys
            merged = {**DEFAULTS, **saved}
            return merged
        except (json.JSONDecodeError, OSError):
            pass
    return dict(DEFAULTS)


def save_settings(settings):
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2, ensure_ascii=False)
