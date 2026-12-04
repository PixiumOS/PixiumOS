"""Хранение пользовательских настроек (сейчас — только выбранный язык) в settings.json."""
import json

from easyhelper_config import APP_DIR, SETTINGS_FILE
from easyhelper_languages import DEFAULT_LANG, LANG_INDEX


def load_lang():
    """Читает код языка из файла настроек; при ошибке возвращает язык по умолчанию."""
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            code = json.load(f).get("lang")
        if code in LANG_INDEX:
            return code
    except Exception:
        pass
    return DEFAULT_LANG


def save_lang(code):
    """Сохраняет выбранный язык в файл настроек."""
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump({"lang": code}, f)
    except Exception as e:  # noqa
        print("settings error:", e)
