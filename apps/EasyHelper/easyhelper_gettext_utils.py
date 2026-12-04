"""Системные переводы GNOME через gettext: названия клавиш на выбранном языке.

Если системного перевода нет, пробуется встроенная офлайн-таблица, иначе — оригинал.
"""
import gettext

from easyhelper_i18n import TRANS_CACHE, current_lang, mt, ui_lang
from easyhelper_shortcuts_data import LOCALE_DIRS


def gettext_langs():
    """Список языков для поиска каталогов gettext (полный код и базовый, напр. zh_CN → zh)."""
    cur = current_lang()
    if cur == "en":
        return []
    langs = [cur]
    base = cur.split("_")[0]
    if base != cur:
        langs.append(base)
    return langs


def _get_trans(domain):
    """Возвращает (и кэширует) объект переводов для домена gettext."""
    t = TRANS_CACHE.get(domain)
    if t is None:
        t = gettext.NullTranslations()
        langs = gettext_langs()
        if langs:
            for d in LOCALE_DIRS:
                try:
                    t = gettext.translation(domain, d, languages=langs)
                    break
                except Exception:
                    continue
        TRANS_CACHE[domain] = t
    return t


def _gt(domain, msg, ctx=None):
    """Перевод одной строки в одном домене (с необязательным контекстом msgctxt)."""
    if not domain or current_lang() == "en":
        return msg
    t = _get_trans(domain)
    try:
        if ctx:
            m = ctx + "\x04" + msg
            r = t.gettext(m)
            return msg if r == m else r
        return t.gettext(msg)
    except Exception:
        return msg


def sys_tr(domains, msg, ctx=None):
    """Перевод строки по списку доменов; запасной вариант — офлайн-таблица или оригинал."""
    for d in domains:
        if not d:
            continue
        r = _gt(d, msg, ctx)
        if r != msg:
            return r
    # системного перевода нет: пробуем встроенную офлайн-таблицу (если есть), иначе оригинал
    return mt(msg) if ui_lang() == "auto" else msg
