"""Переводы интерфейса настроек: выбор языка и функция _()."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import gettext
import json
import os
from pathlib import Path
from gi.repository import GLib


CONF = Path(GLib.get_user_config_dir()) / "pixium-settings.json"

LANGS = {"ru": "Русский", "uk": "Українська", "en": "English", "fr": "Français", "es": "Español",
         "pt": "Português", "de": "Deutsch", "fi": "Suomi", "id": "Bahasa Indonesia", "zh_CN": "简体中文",
         "hi": "हिन्दी", "ko": "한국어", "tr": "Türkçe", "ja": "日本語"}

CATALOG = {}

CUR = "en"


# Язык из конфига приложения, иначе из переменной окружения LANG.
def load_lang():
    try:
        return json.loads(CONF.read_text())["lang"]
    except Exception:
        env = os.environ.get("LANG", "en").split(".")[0]
        return env if env in LANGS else env.split("_")[0]


def set_lang(code):
    """Use GNOME's own translation catalogs, ignoring mnemonic underscores."""
    global CUR
    CUR = code
    os.environ["LANGUAGE"] = code
    CATALOG.clear()
    if code == "en":
        return
    for dom in ("gtk40", "gnome-shell", "gsettings-desktop-schemas", "gnome-control-center-2.0"):
        for base in ("/usr/share/locale", "/usr/share/locale-langpack"):
            try:
                cat = gettext.translation(dom, base, [code])._catalog
            except OSError:
                continue
            for k, v in cat.items():
                if isinstance(k, str) and v:
                    CATALOG[k.split("\x04")[-1].replace("_", "")] = v.replace("_", "")


# Перевод строки: сначала офлайн-таблица, затем системные каталоги GNOME.
def _(text):
    return OFFLINE.get(CUR, {}).get(text) or CATALOG.get(text, text)

# ── built-in offline translations (same reg_rows tables as EasyHelper) ─
LANG_ORDER = ("ru", "uk", "fr", "es", "pt", "de", "fi", "id", "zh_CN", "hi", "ko", "tr", "ja")

OFFLINE = {c: {} for c in LANG_ORDER}


def reg_rows(rows):
    for line in rows.strip().splitlines():
        r = line.split("|")
        if len(r) != 1 + len(LANG_ORDER):
            print("offline row skipped:", r[0])
            continue
        for code, tr in zip(LANG_ORDER, r[1:]):
            OFFLINE[code][r[0]] = tr
