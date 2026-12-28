"""Мелкие хелперы: чтение файлов и доступ к GSettings."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
from pathlib import Path
from gi.repository import Gio


def read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ""


def settings(schema, key):
    s = Gio.SettingsSchemaSource.get_default().lookup(schema, True)
    return Gio.Settings.new(schema) if s and s.has_key(key) else None
