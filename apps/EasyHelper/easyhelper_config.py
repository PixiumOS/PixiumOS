"""Константы: ID приложения, пути, имя контейнера."""
from pathlib import Path

from easyhelper_gi import GLib


APP_ID = "org.easyhelper.App"
APP_DIR = Path(GLib.get_user_data_dir()) / "easyhelper"
CONTAINER = "easyhelper-sandbox"
LOGO_PATH = "/usr/share/ksnip_20261111-174102-removebg-preview.png"
SETTINGS_FILE = APP_DIR / "settings.json"
