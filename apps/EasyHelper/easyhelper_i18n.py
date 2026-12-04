"""Ядро локализации: текущий язык, офлайн-таблицы, функции mt() и L().

Текущий язык хранится здесь. Другие модули читают его через current_lang() и
ui_lang(), а не импортом переменных (иначе после смены языка они бы устарели).
"""
import re

from easyhelper_languages import BUILTIN, DEFAULT_LANG, LANG_INDEX, LANG_ORDER

CUR = DEFAULT_LANG      # выбранный язык (код из LANGUAGES)
UI_LANG = "ru"          # ru / en / zh — переводы в коде; auto — офлайн-таблицы

TRANS_CACHE = {}        # кэш системных gettext-переводов (сбрасывается при смене языка)
HAS_LETTER = re.compile(r"[^\W\d_]")

OFFLINE = {c: {} for c in LANG_ORDER}     # язык -> {английский текст: перевод}
DESC_OFF = {}                             # команда -> {язык: описание}


def current_lang():
    """Код выбранного языка (например, 'ru' или 'zh_CN')."""
    return CUR


def ui_lang():
    """Режим переводов: 'ru' / 'en' / 'zh' (в коде) или 'auto' (офлайн-таблицы)."""
    return UI_LANG


def reg_rows(rows):
    """Регистрирует строки интерфейса: (english, uk, fr, es, pt, de, fi, id, hi, ko, tr, ja)."""
    for r in rows:
        if len(r) != 1 + len(LANG_ORDER):
            print("offline row skipped:", r[0])
            continue
        for code, tr in zip(LANG_ORDER, r[1:]):
            OFFLINE[code][r[0]] = tr


def reg_desc(rows):
    """Регистрирует описания команд: (команда, uk, fr, es, pt, de, fi, id, hi, ko, tr, ja)."""
    for r in rows:
        if len(r) != 1 + len(LANG_ORDER):
            print("offline desc skipped:", r[0])
            continue
        DESC_OFF[r[0]] = dict(zip(LANG_ORDER, r[1:]))


def set_lang(code):
    """Переключает текущий язык и сбрасывает кэш системных переводов."""
    global CUR, UI_LANG
    if code not in LANG_INDEX:
        code = DEFAULT_LANG
    CUR = code
    UI_LANG = BUILTIN.get(code, "auto")
    TRANS_CACHE.clear()


def mt(text):
    """Офлайн-перевод английского текста на выбранный язык (из встроенных таблиц)."""
    if not text or not HAS_LETTER.search(text):
        return text
    core = text.strip()
    tr = OFFLINE.get(CUR, {}).get(core)
    if tr is None:
        return text
    lead = text[:len(text) - len(text.lstrip())]
    trail = text[len(text.rstrip()):]
    return lead + tr + trail


def L(ru, en, zh):
    """Выбрать строку под выбранный язык."""
    if UI_LANG == "ru":
        return ru
    if UI_LANG == "zh":
        return zh
    if UI_LANG == "en":
        return en
    return mt(en)
