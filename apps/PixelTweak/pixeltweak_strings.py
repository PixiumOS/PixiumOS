# -*- coding: utf-8 -*-
"""Сборка всех разделов словаря в одну таблицу.
"""
from pixeltweak_strings_common import ROWS as _COMMON
from pixeltweak_strings_helper import ROWS as _HELPER
from pixeltweak_strings_zram import ROWS as _ZRAM
from pixeltweak_strings_kernel import ROWS as _KERNEL
from pixeltweak_strings_earlyoom import ROWS as _EARLYOOM
from pixeltweak_strings_gamemode import ROWS as _GAMEMODE
from pixeltweak_strings_cpu import ROWS as _CPU
from pixeltweak_strings_cache import ROWS as _CACHE


# Порядок разделов важен: шаблоны равной длины проверяются в порядке добавления.
RAW = (
    _COMMON
    + _HELPER
    + _ZRAM
    + _KERNEL
    + _EARLYOOM
    + _GAMEMODE
    + _CPU
    + _CACHE
)
