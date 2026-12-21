"""Подключение локальных шрифтов (выполняется при импорте)."""
from pathlib import Path

from easyhelper_config import APP_DIR


def register_local_fonts():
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
 
 
register_local_fonts()
