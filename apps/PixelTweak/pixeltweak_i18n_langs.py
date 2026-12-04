#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Список поддерживаемых языков интерфейса.

Исходный язык — русский: его строки служат ключами словаря переводов.
Порядок кодов (без "ru") в этом списке совпадает с порядком переводов
в каждой строке словаря: uk, en, fr, es, pt, de, fi, id, zh, hi, ko, tr, ja.
"""

# (код, название на родном языке) — порядок задаёт порядок в окне выбора языка
LANGS = [
    ("ru", "Русский"),
    ("uk", "Українська"),
    ("en", "English"),
    ("fr", "Français"),
    ("es", "Español"),
    ("pt", "Português"),
    ("de", "Deutsch"),
    ("fi", "Suomi"),
    ("id", "Bahasa Indonesia"),
    ("zh", "简体中文"),
    ("hi", "हिन्दी"),
    ("ko", "한국어"),
    ("tr", "Türkçe"),
    ("ja", "日本語"),
]
CODES = [c for c, _n in LANGS]

# Английские названия — для второй колонки в окне выбора языка
LANG_EN = {
    "ru": "Russian",
    "uk": "Ukrainian",
    "en": "",
    "fr": "French",
    "es": "Spanish",
    "pt": "Portuguese",
    "de": "German",
    "fi": "Finnish",
    "id": "Indonesian",
    "zh": "Chinese (Mandarin)",
    "hi": "Hindi",
    "ko": "Korean",
    "tr": "Turkish",
    "ja": "Japanese",
}
