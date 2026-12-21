# -*- coding: utf-8 -*-
"""Чтение и сохранение выбранного языка.
"""
import os

from pixeltweak_bootstrap import core
from pixeltweak_config import LANG_FILE
from pixeltweak_langs import CODES


def load_lang() -> str:
    code = core.read_file(LANG_FILE).strip()
    return code if code in CODES else "ru"


def save_lang(code: str):
    try:
        os.makedirs(os.path.dirname(LANG_FILE), exist_ok=True)
        with open(LANG_FILE, "w", encoding="utf-8") as f:
            f.write(code + "\n")
    except OSError:
        pass
