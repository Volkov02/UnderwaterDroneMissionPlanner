"""
Mission save/load manager.
Handles serialization of missions to JSON files.
"""

import json
import os
from datetime import datetime


MISSIONS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "missions")


def ensure_missions_dir():
    os.makedirs(MISSIONS_DIR, exist_ok=True)


def save_mission(name, waypoints, metadata=None):
    """Save mission to a JSON file."""
    ensure_missions_dir()
    mission = {
        "name": name,
        "created": datetime.now().isoformat(),
        "waypoints": waypoints,
        "metadata": metadata or {}
    }
    filepath = os.path.join(MISSIONS_DIR, f"{_safe_filename(name)}.json")
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(mission, f, indent=2, ensure_ascii=False)
    return filepath


def load_mission(filepath):
    """Load mission from a JSON file."""
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def list_missions():
    """List all saved missions."""
    ensure_missions_dir()
    missions = []
    for fname in os.listdir(MISSIONS_DIR):
        if fname.endswith(".json"):
            filepath = os.path.join(MISSIONS_DIR, fname)
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                missions.append({
                    "name": data.get("name", fname),
                    "created": data.get("created", ""),
                    "waypoint_count": len(data.get("waypoints", [])),
                    "filepath": filepath
                })
            except (json.JSONDecodeError, KeyError):
                continue
    missions.sort(key=lambda m: m["created"], reverse=True)
    return missions


def delete_mission(filepath):
    """Delete a mission file."""
    if os.path.exists(filepath):
        os.remove(filepath)


def _safe_filename(name):
    """Convert mission name to a safe filename."""
    safe = "".join(c if c.isalnum() or c in " _-" else "_" for c in name)
    return safe.strip()[:100] or "mission"
