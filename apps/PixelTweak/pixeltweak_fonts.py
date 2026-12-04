#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Подключение локальных пиксельных шрифтов: Pixelify Sans (интерфейс)
и GNU Unifont (запасной, покрывает CJK, хинди, корейский и т. д.).

Шрифты регистрируются при импорте модуля, до создания окон.
"""
from pixeltweak_bootstrap import core  # noqa: F401  (задаёт версии GTK до импорта gi)
from gi.repository import GLib  # noqa: E402


def register_local_fonts():
    """Подключает .ttf/.otf из папок fonts/:
       ~/.local/share/pixeltweak/fonts, fonts/ рядом с программой,
       ~/.local/share/easyhelper/fonts (если шрифты уже лежат у EasyHelper)."""
    try:
        import ctypes
        import ctypes.util
        from pathlib import Path
        lib = ctypes.util.find_library("fontconfig")
        if not lib:
            return
        fc = ctypes.CDLL(lib)
        fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        fc.FcConfigAppFontAddFile.restype = ctypes.c_int
        data = Path(GLib.get_user_data_dir())
        for d in (data / "pixeltweak" / "fonts",
                  Path(__file__).resolve().parent / "fonts",
                  data / "easyhelper" / "fonts"):
            if d.is_dir():
                for p in sorted(list(d.glob("*.ttf")) + list(d.glob("*.otf"))):
                    fc.FcConfigAppFontAddFile(None, str(p).encode())
    except Exception as e:  # noqa: BLE001
        print("font register error:", e)


register_local_fonts()
