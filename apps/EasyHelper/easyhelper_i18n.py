import re
from easyhelper_gi import Gtk
from easyhelper_i18n_registry import OFFLINE
from easyhelper_lang_constants import BUILTIN, DEFAULT_LANG, LANG_INDEX, RTL_LANGS
from easyhelper_settings import load_lang


 
CUR = DEFAULT_LANG      # выбранный язык (код из LANGUAGES)
UI_LANG = "ru"          # ru / en / zh — переводы в коде; auto — офлайн-таблицы
 
_TRANS = {}             # кэш системных gettext-переводов
HAS_LETTER = re.compile(r"[^\W\d_]")


 
 
def set_lang(code):
    global CUR, UI_LANG
    if code not in LANG_INDEX:
        code = DEFAULT_LANG
    CUR = code
    UI_LANG = BUILTIN.get(code, "auto")
    _TRANS.clear()
 
 
def apply_direction():
    rtl = CUR.split("_")[0] in RTL_LANGS
    Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL if rtl else Gtk.TextDirection.LTR)
 
 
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
 
 
set_lang(load_lang())


import sys

_set_lang_original = set_lang


def set_lang(code):
    _set_lang_original(code)
    for name, module in list(sys.modules.items()):
        if name.startswith("easyhelper_"):
            for attr in ("CUR", "UI_LANG"):
                if hasattr(module, attr):
                    setattr(module, attr, globals()[attr])
