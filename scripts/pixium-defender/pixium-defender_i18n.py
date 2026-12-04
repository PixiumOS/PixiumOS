"""Локализация: список языков, текущий язык интерфейса и функции перевода."""
import os

from pixium_defender_config import SETTINGS
from pixium_defender_utils import load_json, save_json
from pixium_defender_strings import TEXT

# (код, название на своём языке, название по-английски, тег BCP-47)
LANGUAGES = [
    ("ru", "Русский", "Russian", "ru"),
    ("uk", "Українська", "Ukrainian", "uk"),
    ("en", "English", "English", "en"),
    ("fr", "Français", "French", "fr"),
    ("es", "Español", "Spanish", "es"),
    ("pt", "Português", "Portuguese", "pt"),
    ("de", "Deutsch", "German", "de"),
    ("fi", "Suomi", "Finnish", "fi"),
    ("id", "Bahasa Indonesia", "Indonesian", "id"),
    ("zh_CN", "简体中文", "Chinese (Mandarin)", "zh-CN"),
    ("hi", "हिन्दी", "Hindi", "hi"),
    ("ko", "한국어", "Korean", "ko"),
    ("tr", "Türkçe", "Turkish", "tr"),
    ("ja", "日本語", "Japanese", "ja"),
]
LANG_INDEX = {l[0]: l for l in LANGUAGES}
LANGS = [(l[0], l[1]) for l in LANGUAGES]        # код -> название на своём языке
LANG_POS = {l[0]: i for i, l in enumerate(LANGUAGES)}
RTL_LANGS = set()


def default_lang():
    """Язык из общего файла настроек EasyHelper, иначе — по локали системы."""
    code = load_json(SETTINGS, {}).get("lang")
    if code in LANG_INDEX:
        return code
    env = os.environ.get("LC_ALL") or os.environ.get("LANG") or "ru"
    return "uk" if env.startswith("uk") else "en" if env.startswith("en") else "ru"


def save_lang(code):
    """Записывает язык в общий файл настроек, не трогая остальные ключи."""
    data = load_json(SETTINGS, {})
    data["lang"] = code
    save_json(SETTINGS, data)


# Текущий язык хранится в одном месте, чтобы его видели все модули.
_LANG_STATE = {"cur": default_lang()}


def current_lang():
    return _LANG_STATE["cur"]


def set_lang(code):
    _LANG_STATE["cur"] = code


def tx(key, lang=None):
    """Перевод ключа из TEXT; для неизвестного языка — английский, для неизвестного ключа — сам ключ."""
    row = TEXT.get(key)
    if not row:
        return key
    return row[LANG_POS.get(lang or current_lang(), 2)]


def L(ru, uk, en):
    """Сообщения терминала: ru / uk, для остальных языков — английский."""
    return (ru, uk, en)[{"ru": 0, "uk": 1}.get(current_lang(), 2)]
