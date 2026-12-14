"""
Tiny JSON-backed storage so bot settings, warnings and the ticket counter
survive restarts. Everything lives in the ./data/ folder (git-ignored).

No database to install — just plain JSON files. Good enough for one server
and easy for a non-developer to open and read if they're curious.
"""
from __future__ import annotations

import json
import os
import threading
from typing import Any

# Where the JSON files live. On a cloud host you can set a DATA_DIR
# environment variable pointing at a persistent volume (e.g. /data) so
# warnings, tickets and settings survive redeploys. Locally it's ./data.
DATA_DIR = os.environ.get("DATA_DIR") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "data"
)

# One lock protects all file writes so two events can't corrupt a file.
_lock = threading.Lock()


def _path(name: str) -> str:
    return os.path.join(DATA_DIR, name)


def _load(name: str, default: Any) -> Any:
    path = _path(name)
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        # Corrupt or unreadable file — fall back to default rather than crash.
        return default


def _save(name: str, data: Any) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    path = _path(name)
    tmp = path + ".tmp"
    with _lock:
        # Write to a temp file first, then atomically replace, so a crash
        # mid-write never leaves a half-written (corrupt) file.
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)


# ---------------------------------------------------------------------------
#  Server settings (staff role, log channel, ticket category, welcome channel)
#  These can be set in-server with the /config commands and override whatever
#  is in the .env file.
# ---------------------------------------------------------------------------
_SETTINGS_FILE = "settings.json"

# Keys we recognise. Values are Discord IDs stored as ints (or None if unset).
SETTING_KEYS = (
    "staff_role_id",
    "log_channel_id",
    "ticket_category_id",
    "ticket_log_channel_id",
    "welcome_channel_id",
    "verified_role_id",
)


def get_settings() -> dict:
    return _load(_SETTINGS_FILE, {})


def get_setting(key: str) -> int | None:
    val = get_settings().get(key)
    return int(val) if val is not None else None


def set_setting(key: str, value: int | None) -> None:
    settings = get_settings()
    if value is None:
        settings.pop(key, None)
    else:
        settings[key] = int(value)
    _save(_SETTINGS_FILE, settings)


def get_setting_str(key: str) -> str | None:
    """Like get_setting but for text values (e.g. a logo image URL)."""
    val = get_settings().get(key)
    return str(val) if val is not None else None


def set_setting_str(key: str, value: str | None) -> None:
    settings = get_settings()
    if not value:
        settings.pop(key, None)
    else:
        settings[key] = str(value)
    _save(_SETTINGS_FILE, settings)


# ---------------------------------------------------------------------------
#  Warnings — a list of warning records per (guild, user).
# ---------------------------------------------------------------------------
_WARNINGS_FILE = "warnings.json"


def _warn_key(guild_id: int, user_id: int) -> str:
    return f"{guild_id}:{user_id}"


def add_warning(guild_id: int, user_id: int, record: dict) -> int:
    """Store a warning record. Returns the new total warning count."""
    data = _load(_WARNINGS_FILE, {})
    key = _warn_key(guild_id, user_id)
    data.setdefault(key, []).append(record)
    _save(_WARNINGS_FILE, data)
    return len(data[key])


def get_warnings(guild_id: int, user_id: int) -> list[dict]:
    data = _load(_WARNINGS_FILE, {})
    return data.get(_warn_key(guild_id, user_id), [])


def clear_warnings(guild_id: int, user_id: int) -> int:
    """Remove all warnings for a user. Returns how many were removed."""
    data = _load(_WARNINGS_FILE, {})
    key = _warn_key(guild_id, user_id)
    removed = len(data.get(key, []))
    if key in data:
        del data[key]
        _save(_WARNINGS_FILE, data)
    return removed


# ---------------------------------------------------------------------------
#  Ticket counter — an ever-increasing number so tickets are named
#  ticket-0001, ticket-0002, ... even across restarts.
# ---------------------------------------------------------------------------
_TICKETS_FILE = "tickets.json"


def next_ticket_number(guild_id: int) -> int:
    data = _load(_TICKETS_FILE, {})
    key = str(guild_id)
    current = int(data.get(key, 0)) + 1
    data[key] = current
    _save(_TICKETS_FILE, data)
    return current
