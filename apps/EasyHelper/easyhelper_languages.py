"""Список поддерживаемых языков интерфейса и связанные константы.

Все переводы встроены в программу — интернет не нужен.
Кортеж языка: (код, название на своём языке, название по-английски, служебное поле).
ru / en / zh_CN — ручные переводы прямо в коде (функция L и словари TR/DESC_TR);
uk, fr, es, pt, de, fi, id, hi, ko, tr, ja — офлайн-таблицы (easyhelper_offline_data).
"""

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
BUILTIN = {"ru": "ru", "en": "en", "zh_CN": "zh"}   # языки с переводами прямо в коде
RTL_LANGS = set()
DEFAULT_LANG = "ru"

# Порядок языков в офлайн-таблицах (после английского оригинала)
LANG_ORDER = ("uk", "fr", "es", "pt", "de", "fi", "id", "hi", "ko", "tr", "ja")
