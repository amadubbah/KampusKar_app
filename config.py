"""
config.py
Database connection settings.

The values can be changed in three ways (the first one found wins):
  1. The "Database settings" panel on the login screen (saved to db_settings.json)
  2. Environment variables: KK_DB_HOST, KK_DB_PORT, KK_DB_NAME, KK_DB_USER, KK_DB_PASSWORD
  3. The defaults below
"""

import json
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SETTINGS_FILE = BASE_DIR / "db_settings.json"

DEFAULTS = {
    "host": "localhost",
    "port": 5432,
    "dbname": "kampuskar_db",
    "user": "postgres",
    "password": "",
}

APP_NAME = "KampusKar - Campus Ride-Hailing and Transport Management"
APP_SHORT_NAME = "KampusKar"
APP_VERSION = "1.0.0"


def load_db_settings():
    settings = dict(DEFAULTS)
    for key in settings:
        env_value = os.environ.get(f"KK_DB_{key.upper()}")
        if env_value is not None:
            settings[key] = env_value
    if SETTINGS_FILE.exists():
        try:
            settings.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
        except (ValueError, OSError):
            pass
    settings["port"] = int(settings["port"])
    return settings


def save_db_settings(settings):
    SETTINGS_FILE.write_text(json.dumps(settings, indent=2), encoding="utf-8")
