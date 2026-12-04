"""Функции перевода строк-ключей, плейсхолдеров команд и описаний команд."""
import re

from easyhelper_i18n import DESC_OFF, current_lang, mt, ui_lang
from easyhelper_translations_data import DESC_TR, PH, TR


def T(s):
    """Перевод строки-ключа (русский оригинал) на выбранный язык."""
    ui = ui_lang()
    if ui == "ru":
        return s
    e = TR.get(s)
    if not e:
        return s
    if ui == "en":
        return e[0]
    if ui == "zh":
        return e[1]
    if e[0] == s:
        return s
    return mt(e[0])


def tr_cmd(cmd):
    """Переводит плейсхолдеры в команде: <пакет> → <package> / <软件包>."""
    ui = ui_lang()
    if ui == "ru":
        return cmd

    def rep(m):
        name = m.group(1)
        v = PH.get(name)
        if not v:
            return "<" + name + ">"
        if ui == "en":
            w = v[0]
        elif ui == "zh":
            w = v[1]
        else:
            w = v[0]
            if "." not in w and w != "PID":
                w = mt(w)
            w = w.replace("<", "").replace(">", "").strip() or v[0]
        return "<" + w + ">"

    return re.sub(r"<([^<>]+)>", rep, cmd)


def tr_desc(cmd, desc):
    """Описание команды на выбранном языке (ключ — команда на русском)."""
    ui = ui_lang()
    if ui == "ru":
        return desc
    e = DESC_TR.get(cmd)
    if not e:
        return desc
    if ui == "en":
        return e[0]
    if ui == "zh":
        return e[1]
    return DESC_OFF.get(cmd, {}).get(current_lang()) or e[0]
