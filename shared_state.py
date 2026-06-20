"""
shared_state.py
---------------
Single source of truth for the current invite URL and scheduler config.
Both the Flask web server and the Discord bot import from here so they
stay in sync without a database.
"""

import json
import os
import threading

STATE_FILE = os.path.join(os.path.dirname(__file__), "config", "state.json")

_lock = threading.Lock()

_defaults = {
    "invite_url": None,          # current Discord invite link
    "interval_seconds": 86400,   # refresh interval (None = "never")
    "interval_label": "1d",      # human-readable label shown in UI
    "running": False,            # whether the scheduler loop is active
    "last_created": None,        # ISO timestamp of last invite creation
    "next_refresh": None,        # ISO timestamp of next scheduled refresh
}


def _load() -> dict:
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r") as f:
                data = json.load(f)
                # Fill in any missing keys with defaults
                for k, v in _defaults.items():
                    data.setdefault(k, v)
                return data
        except (json.JSONDecodeError, OSError):
            pass
    return dict(_defaults)


def _save(state: dict) -> None:
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)


def get() -> dict:
    with _lock:
        return _load()


def update(**kwargs) -> dict:
    with _lock:
        state = _load()
        state.update(kwargs)
        _save(state)
        return state


def parse_interval(text: str):
    """
    Parse a human-readable interval string into total seconds.

    Supported units (combinable, e.g. "1d 12h 30m"):
        s  → seconds
        m  → minutes
        h  → hours
        d  → days

    Special value:
        "never" → returns None (no automatic refresh)

    Returns:
        int   – total seconds
        None  – for "never"

    Raises:
        ValueError if the string cannot be parsed.
    """
    text = text.strip().lower()
    if text == "never":
        return None

    import re
    pattern = re.compile(r"(\d+)\s*(d|h|m|s)")
    matches = pattern.findall(text)
    if not matches:
        raise ValueError(
            f"Cannot parse '{text}'. "
            "Use combinations like 1d, 12h, 30m, 45s, or 'never'."
        )

    unit_map = {"s": 1, "m": 60, "h": 3600, "d": 86400}
    total = sum(int(n) * unit_map[u] for n, u in matches)
    if total <= 0:
        raise ValueError("Interval must be greater than zero.")
    return total


def seconds_to_label(seconds) -> str:
    """Convert seconds back to a compact human-readable label."""
    if seconds is None:
        return "never"
    parts = []
    for unit, label in [(86400, "d"), (3600, "h"), (60, "m"), (1, "s")]:
        if seconds >= unit:
            parts.append(f"{seconds // unit}{label}")
            seconds %= unit
    return " ".join(parts) or "0s"
