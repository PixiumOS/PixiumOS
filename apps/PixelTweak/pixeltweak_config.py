# -*- coding: utf-8 -*-
"""Константы приложения: путь к настройке языка и пороги ширины окна.
"""
import os


# ── Сохранение выбранного языка
LANG_FILE = os.path.join(
    os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
    "pixeltweak", "lang",
)


# Ширина (sp), при которой вкладки уходят из шапки во вторую строку,
# и ширина, при которой «Журнал» и язык сжимаются до значков.
WIDTH_TABS_ROW = 900
WIDTH_COMPACT = 440
