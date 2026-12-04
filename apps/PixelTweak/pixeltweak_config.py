#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Константы интерфейса: путь к файлу с выбранным языком и пороги ширины окна
для адаптивной раскладки.
"""
import os

# Файл, где хранится код выбранного языка
LANG_FILE = os.path.join(
    os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
    "pixeltweak", "lang",
)

# Ширина (sp), при которой вкладки уходят из шапки во вторую строку,
# и ширина, при которой «Журнал» и язык сжимаются до значков.
WIDTH_TABS_ROW = 900
WIDTH_COMPACT = 440
