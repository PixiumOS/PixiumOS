#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Подключение оригинального ядра приложения (pixeltweak_core.py).

Ядро не изменяется: оно отвечает за helper, polkit, бэкапы, откаты и журнал,
а также задаёт версии GTK/libadwaita. Поэтому любой модуль, которому нужен
gi.repository, должен сначала импортировать `core` отсюда.

ВАЖНО: старый pixeltweak.py с ядром нужно переименовать в pixeltweak_core.py
и положить рядом с остальными файлами.
"""
import os
import sys

# Папка приложения — в начало путей поиска, чтобы найти pixeltweak_core
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import pixeltweak_core as core  # оригинальное приложение, без изменений
except ImportError as _e:
    sys.stderr.write(
        f"Не найден оригинальный файл ядра pixeltweak_core.py рядом с этим файлом ({_e}).\n"
        "Переименуйте старый (оригинальный) pixeltweak.py в pixeltweak_core.py "
        "и положите его в эту же папку.\n"
    )
    sys.exit(1)
