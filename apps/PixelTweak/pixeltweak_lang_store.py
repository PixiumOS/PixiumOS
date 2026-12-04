#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Сохранение и загрузка выбранного языка интерфейса (файл LANG_FILE).
"""
import os

from pixeltweak_bootstrap import core
from pixeltweak_config import LANG_FILE
from pixeltweak_i18n_langs import CODES


def load_lang() -> str:
    """Читает код языка из файла; при ошибке или неизвестном коде — русский."""
    code = core.read_file(LANG_FILE).strip()
    return code if code in CODES else "ru"


def save_lang(code: str):
    """Записывает код языка; ошибки записи молча игнорируются."""
    try:
        os.makedirs(os.path.dirname(LANG_FILE), exist_ok=True)
        with open(LANG_FILE, "w", encoding="utf-8") as f:
            f.write(code + "\n")
    except OSError:
        pass
