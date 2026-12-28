"""EasyHelper: идентификаторы, пути, языки и подключение шрифтов."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import sys
from pathlib import Path
from gi.repository import GLib

# Код ниже ожидает, что __file__ указывает на файл запуска приложения.
__file__ = sys.modules["__main__"].__file__


# ======================================================================
# EasyHelp (integrated from easyhelper.py)
# ======================================================================
APP_ID = "org.easyhelper.App"

APP_DIR = Path(GLib.get_user_data_dir()) / "easyhelper"

CONTAINER = "easyhelper-sandbox"

LOGO_PATH = "/usr/share/ksnip_20261111-174102-removebg-preview.png"

SETTINGS_FILE = APP_DIR / "settings.json"


def _eh_register_local_fonts():
    """Подключает .ttf/.otf из папок fonts/ (рядом с программой и в ~/.local/share/easyhelper/fonts)."""
    try:
        import ctypes
        import ctypes.util
        lib = ctypes.util.find_library("fontconfig")
        if not lib:
            return
        fc = ctypes.CDLL(lib)
        fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        fc.FcConfigAppFontAddFile.restype = ctypes.c_int
        for d in (APP_DIR / "fonts", Path(__file__).resolve().parent / "fonts"):
            if d.is_dir():
                for p in sorted(list(d.glob("*.ttf")) + list(d.glob("*.otf"))):
                    fc.FcConfigAppFontAddFile(None, str(p).encode())
    except Exception as e:  # noqa
        print("font register error:", e)

_eh_register_local_fonts()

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
