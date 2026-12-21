# -*- coding: utf-8 -*-
"""Офлайн-движок перевода (русский → выбранный язык).

«{}» в ключе означает подстановку. Строки, которых нет в словаре,
показываются по-русски.
"""
import re

from pixeltweak_langs import CODES, LANGS
from pixeltweak_strings import RAW as _RAW


_N_TRANSLATIONS = len(CODES) - 1  # без русского
_EXACT = {}
_TEMPLATES = []


# Раскладывает словарь на точные строки и шаблоны (длинные шаблоны первыми).
def _build():
    for row in _RAW:
        key, vals = row[0], row[1:]
        if len(vals) != _N_TRANSLATIONS:
            raise ValueError("словарь: %d переводов вместо %d у «%s»" % (len(vals), _N_TRANSLATIONS, key[:40]))
        if "{}" in key:
            rx = re.compile("(.+?)".join(re.escape(p) for p in key.split("{}")), re.S)
            _TEMPLATES.append((len(key.replace("{}", "")), rx, vals))
        else:
            _EXACT[key] = vals
    _TEMPLATES.sort(key=lambda t: -t[0])


_build()


_lang = "ru"
_idx = -1
_TIERS = (" · ", "; ", " — ", ": ")
_SENT = re.compile(r"(?<=[.!?])\s+")


def set_lang(code):
    global _lang, _idx
    if code not in CODES:
        code = "ru"
    _lang = code
    _idx = CODES.index(code) - 1


def get_lang():
    return _lang


def lang_name(code):
    for c, n in LANGS:
        if c == code:
            return n
    return code


# Подставляет части в «{}» переведённого шаблона.
def _fill(tpl, parts):
    chunks = tpl.split("{}")
    out = chunks[0]
    for i, tail in enumerate(chunks[1:]):
        out += (parts[i] if i < len(parts) else "") + tail
    return out


# Точное совпадение, затем шаблоны; None, если перевода нет.
def _lookup(s):
    vals = _EXACT.get(s)
    if vals is not None:
        return vals[_idx]
    for _n, rx, vals in _TEMPLATES:
        m = rx.fullmatch(s)
        if m:
            return _fill(vals[_idx], [_tr(g) for g in m.groups()])
    return None


# Составные строки без своего ключа переводятся по частям: строки,
# предложения, затем фрагменты по разделителям _TIERS.
def _tr(s):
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
