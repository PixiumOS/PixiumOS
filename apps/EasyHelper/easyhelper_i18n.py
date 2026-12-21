"""Язык интерфейса: состояние CUR / UI_LANG и всё, что его читает
(функции перевода, системный gettext, кнопка выбора языка)."""
import gettext
import json
import re

from easyhelper_config import APP_DIR, SETTINGS_FILE
from easyhelper_gi import GLib, Gtk
from easyhelper_keys_data import DOCK_KEYS, KEY_PATTERNS, KEY_RU
from easyhelper_strings import DESC_TR, PH, TR


# ════════════════════════════════════════════════════════════════════
#  ЯЗЫКИ  (все переводы встроены в программу — интернет НЕ нужен)
#  (код, название на своём языке, название по-английски, служебное поле)
#  ru / en / zh_CN — ручные переводы прямо в коде (функция L и словари TR/DESC_TR).
#  uk, fr, es, pt, de, fi, id, hi, ko, tr, ja — офлайн-таблицы в конце файла.
# ════════════════════════════════════════════════════════════════════
LANGUAGES = [
    ("ru", "Русский", "Russian", "ru"),
    ("uk", "Українська", "Ukrainian", "uk"),
    ("en", "English", "English", "en"),
    ("fr", "Français", "French", "fr"),
    ("es", "Español", "Spanish", "es"),
    ("pt", "Português", "Portuguese", "pt"),
    ("de", "Deutsch", "German", "de"),
    ("fi", "Suomi", "Finnish", "fi"),
    ("id", "Bahasa Indonesia", "Indonesian", "id"),
    ("zh_CN", "简体中文", "Chinese (Mandarin)", "zh-CN"),
    ("hi", "हिन्दी", "Hindi", "hi"),
    ("ko", "한국어", "Korean", "ko"),
    ("tr", "Türkçe", "Turkish", "tr"),
    ("ja", "日本語", "Japanese", "ja"),
]
LANG_INDEX = {l[0]: l for l in LANGUAGES}
BUILTIN = {"ru": "ru", "en": "en", "zh_CN": "zh"}
RTL_LANGS = set()
DEFAULT_LANG = "ru"
 
CUR = DEFAULT_LANG      # выбранный язык (код из LANGUAGES)
UI_LANG = "ru"          # ru / en / zh — переводы в коде; auto — офлайн-таблицы
 
_TRANS = {}             # кэш системных gettext-переводов
HAS_LETTER = re.compile(r"[^\W\d_]")
 
# Порядок языков в офлайн-таблицах (после английского оригинала)
LANG_ORDER = ("uk", "fr", "es", "pt", "de", "fi", "id", "hi", "ko", "tr", "ja")
OFFLINE = {c: {} for c in LANG_ORDER}     # язык -> {английский текст: перевод}
DESC_OFF = {}                             # команда -> {язык: описание}
 
 
def reg_rows(rows):
    """Строка: (english, uk, fr, es, pt, de, fi, id, hi, ko, tr, ja)."""
    for r in rows:
        if len(r) != 1 + len(LANG_ORDER):
            print("offline row skipped:", r[0])
            continue
        for code, tr in zip(LANG_ORDER, r[1:]):
            OFFLINE[code][r[0]] = tr
 
 
def reg_desc(rows):
    """Строка: (команда, uk, fr, es, pt, de, fi, id, hi, ko, tr, ja)."""
    for r in rows:
        if len(r) != 1 + len(LANG_ORDER):
            print("offline desc skipped:", r[0])
            continue
        DESC_OFF[r[0]] = dict(zip(LANG_ORDER, r[1:]))
 
 
def load_lang():
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            code = json.load(f).get("lang")
        if code in LANG_INDEX:
            return code
    except Exception:
        pass
    return DEFAULT_LANG
 
 
def save_lang(code):
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump({"lang": code}, f)
    except Exception as e:  # noqa
        print("settings error:", e)
 
 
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


def T(s):
    """Перевод строки-ключа (русский оригинал) на выбранный язык."""
    if UI_LANG == "ru":
        return s
    e = TR.get(s)
    if not e:
        return s
    if UI_LANG == "en":
        return e[0]
    if UI_LANG == "zh":
        return e[1]
    if e[0] == s:
        return s
    return mt(e[0])


def tr_cmd(cmd):
    if UI_LANG == "ru":
        return cmd
 
    def rep(m):
        name = m.group(1)
        v = PH.get(name)
        if not v:
            return "<" + name + ">"
        if UI_LANG == "en":
            w = v[0]
        elif UI_LANG == "zh":
            w = v[1]
        else:
            w = v[0]
            if "." not in w and w != "PID":
                w = mt(w)
            w = w.replace("<", "").replace(">", "").strip() or v[0]
        return "<" + w + ">"
 
    return re.sub(r"<([^<>]+)>", rep, cmd)


def tr_desc(cmd, desc):
    if UI_LANG == "ru":
        return desc
    e = DESC_TR.get(cmd)
    if not e:
        return desc
    if UI_LANG == "en":
        return e[0]
    if UI_LANG == "zh":
        return e[1]
    return DESC_OFF.get(cmd, {}).get(CUR) or e[0]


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
 
 
def describe_key(schema, key, gcc, summaries):
    if UI_LANG == "ru":
        if key in KEY_RU:
            return KEY_RU[key]
        for pat, tpl in KEY_PATTERNS:
            m = re.fullmatch(pat, key)
            if m:
                return tpl.format(m.group(1))
        return gcc.get((schema, key)) or summaries.get((schema, key)) or key
    # другие языки: сначала системные (переведённые) описания GNOME
    if schema.endswith("dash-to-dock") and key in DOCK_KEYS:
        return T(KEY_RU[key])
    v = gcc.get((schema, key)) or summaries.get((schema, key))
    if v:
        return v
    for pat, tpl in KEY_PATTERNS:
        m = re.fullmatch(pat, key)
        if m:
            return T(tpl).format(m.group(1))
    return key


def make_lang_button(on_pick):
    """Кнопка выбора языка со списком и поиском."""
    cur = LANG_INDEX[CUR]
    btn = Gtk.MenuButton()
    btn.set_label("🌐 " + cur[1])
    btn.set_tooltip_text(L("Язык интерфейса", "Interface language", "界面语言"))
 
    pop = Gtk.Popover()
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=8, margin_bottom=8,
                  margin_start=8, margin_end=8)
    search = Gtk.SearchEntry(placeholder_text=L("Поиск языка…", "Search language…", "搜索语言…"))
    lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
    for code, native, eng, _g in LANGUAGES:
        row = Gtk.ListBoxRow()
        h = Gtk.Box(spacing=10, margin_top=4, margin_bottom=4, margin_start=6, margin_end=6)
        h.append(Gtk.Label(label=native, xalign=0, hexpand=True))
        if eng != native:
            h.append(Gtk.Label(label=eng, css_classes=["dim"]))
        h.append(Gtk.Label(label="✓" if code == CUR else "  "))
        row.set_child(h)
        lb.append(row)
 
    def flt(row):
        q = search.get_text().strip().lower()
        if not q:
            return True
        code, native, eng, _g = LANGUAGES[row.get_index()]
        return q in (native + " " + eng + " " + code).lower()
 
    lb.set_filter_func(flt)
    search.connect("search-changed", lambda *_: lb.invalidate_filter())
 
    def activated(_lb, row):
        code = LANGUAGES[row.get_index()][0]
        pop.popdown()
        GLib.idle_add(lambda: (on_pick(code), False)[1])
 
    lb.connect("row-activated", activated)
    lb.set_activate_on_single_click(True)
 
    sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, min_content_height=360, min_content_width=320)
    sw.set_child(lb)
    box.append(search)
    box.append(sw)
    pop.set_child(box)
    btn.set_popover(pop)
    return btn, "🌐 " + cur[1]
