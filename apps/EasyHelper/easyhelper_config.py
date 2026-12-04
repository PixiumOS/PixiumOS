"""Глобальная конфигурация EasyHelper: идентификатор приложения, пути, шрифты."""
from pathlib import Path

from easyhelper_gi import GLib

APP_ID = "org.easyhelper.App"
APP_DIR = Path(GLib.get_user_data_dir()) / "easyhelper"   # рабочая папка приложения
CONTAINER = "easyhelper-sandbox"                           # имя контейнера песочницы
LOGO_PATH = "/usr/share/ksnip_20261111-174102-removebg-preview.png"
SETTINGS_FILE = APP_DIR / "settings.json"

# Пиксельные шрифты: интерфейс — Pixelify Sans, моноширинный/запасной — GNU Unifont
PIXEL_UI_FONT = "Pixelify Sans"
PIXEL_MONO_FONT = "Unifont"
