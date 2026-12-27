import gettext
from easyhelper_i18n import CUR, UI_LANG, _TRANS, mt


 
 
# ── системные переводы (gettext) — названия клавиш на выбранном языке
GCC_DOMAINS = ("gnome-control-center-2.0", "gnome-control-center", "gnome-settings-daemon", "mutter", "gnome-shell")
LOCALE_DIRS = ("/usr/share/locale-langpack", "/usr/share/locale")
 
 
def gettext_langs():
    if CUR == "en":
        return []
    langs = [CUR]
    base = CUR.split("_")[0]
    if base != CUR:
        langs.append(base)
    return langs
 
 
def _get_trans(domain):
    t = _TRANS.get(domain)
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
        _TRANS[domain] = t
    return t
 
 
def _gt(domain, msg, ctx=None):
    if not domain or CUR == "en":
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
    for d in domains:
        if not d:
            continue
        r = _gt(d, msg, ctx)
        if r != msg:
            return r
    # системного перевода нет: пробуем встроенную офлайн-таблицу (если есть), иначе оригинал
    return mt(msg) if UI_LANG == "auto" else msg
