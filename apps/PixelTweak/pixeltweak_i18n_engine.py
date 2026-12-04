#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Движок перевода (офлайн, без сети и ИИ).

Собирает словарь из модулей pixeltweak_i18n_strings_*, переводит строки
«русский → выбранный язык» и подставляет значения в шаблоны с «{}».
Строки, которых нет в словаре, остаются по-русски (как в оригинале).
"""
import re

from pixeltweak_i18n_langs import LANGS, CODES
from pixeltweak_i18n_strings_common import STRINGS_COMMON
from pixeltweak_i18n_strings_helper import STRINGS_HELPER
from pixeltweak_i18n_strings_zram import STRINGS_ZRAM
from pixeltweak_i18n_strings_kernel import STRINGS_KERNEL
from pixeltweak_i18n_strings_gamemode import STRINGS_GAMEMODE
from pixeltweak_i18n_strings_cpu import STRINGS_CPU
from pixeltweak_i18n_strings_cache import STRINGS_CACHE

# Все строки словаря в одном списке: (ключ_по-русски, перевод_1, ..., перевод_13)
_RAW = (STRINGS_COMMON + STRINGS_HELPER + STRINGS_ZRAM + STRINGS_KERNEL
        + STRINGS_GAMEMODE + STRINGS_CPU + STRINGS_CACHE)

_N_TRANSLATIONS = len(CODES) - 1  # без русского
_EXACT = {}       # точные строки: ключ -> кортеж переводов
_TEMPLATES = []   # шаблоны с «{}»: (длина без «{}», regex, переводы)


def _build():
    """Раскладывает _RAW на точные строки и шаблоны; проверяет число переводов в строке."""
    for row in _RAW:
        key, vals = row[0], row[1:]
        if len(vals) != _N_TRANSLATIONS:
            raise ValueError("словарь: %d переводов вместо %d у «%s»" % (len(vals), _N_TRANSLATIONS, key[:40]))
        if "{}" in key:
            rx = re.compile("(.+?)".join(re.escape(p) for p in key.split("{}")), re.S)
            _TEMPLATES.append((len(key.replace("{}", "")), rx, vals))
        else:
            _EXACT[key] = vals
    # более длинные (конкретные) шаблоны проверяются раньше коротких
    _TEMPLATES.sort(key=lambda t: -t[0])


_build()

_lang = "ru"
_idx = -1  # индекс перевода в строке словаря; -1 — русский (без перевода)
_TIERS = (" · ", "; ", " — ", ": ")  # разделители для перевода составных строк по частям
_SENT = re.compile(r"(?<=[.!?])\s+")


def set_lang(code):
    """Выбирает текущий язык; неизвестный код заменяется на русский."""
    global _lang, _idx
    if code not in CODES:
        code = "ru"
    _lang = code
    _idx = CODES.index(code) - 1


def get_lang():
    return _lang


def lang_name(code):
    """Название языка на нём самом (для кнопки и списка выбора)."""
    for c, n in LANGS:
        if c == code:
            return n
    return code


def _fill(tpl, parts):
    """Подставляет уже переведённые части вместо «{}» в шаблон перевода."""
    chunks = tpl.split("{}")
    out = chunks[0]
    for i, tail in enumerate(chunks[1:]):
        out += (parts[i] if i < len(parts) else "") + tail
    return out


def _lookup(s):
    """Ищет строку целиком: сначала точное совпадение, затем шаблоны с «{}»."""
    vals = _EXACT.get(s)
    if vals is not None:
        return vals[_idx]
    for _n, rx, vals in _TEMPLATES:
        m = rx.fullmatch(s)
        if m:
            return _fill(vals[_idx], [_tr(g) for g in m.groups()])
    return None


def _tr(s):
    """Перевод одной строки; если целиком не найдена — по строкам, предложениям и разделителям."""
    if not s:
        return s
    stripped = s.strip()
    if stripped != s:
        lead = s[: len(s) - len(s.lstrip())]
        trail = s[len(s.rstrip()):]
        return lead + _tr(stripped) + trail
    found = _lookup(s)
    if found is not None:
        return found
    if "\n" in s:
        return "\n".join(_tr(p) if p.strip() else p for p in s.split("\n"))
    sentences = _SENT.split(s)
    if len(sentences) > 1:
        return " ".join(_tr(x) for x in sentences)
    for sep in _TIERS:
        if sep in s:
            return sep.join(_tr(p) for p in s.split(sep))
    return s


def tr(s):
    """Перевести строку (русский → выбранный язык). Неизвестное остаётся как есть."""
    if _idx < 0 or not isinstance(s, str):
        return s
    return _tr(s)
