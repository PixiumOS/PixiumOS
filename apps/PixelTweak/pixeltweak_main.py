#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PixelTweak — точка входа.

Запуск:  python3 pixeltweak_main.py
Служебный ключ:  --uninstall-helper  — удалить системный помощник и polkit-правило
                 без запуска интерфейса.
"""
import os
import sys

from pixeltweak_bootstrap import core
from pixeltweak_app import App

if __name__ == "__main__":
    if "--uninstall-helper" in sys.argv:
        if os.path.exists(core.HELPER_PATH):
            res = core.run_root([{"op": "uninstall_helper"}])
            ok, msg = core.summarize(res)
            print("Помощник удалён." if ok else f"Ошибка: {msg}")
            sys.exit(0 if ok else 1)
        print("Помощник не установлен.")
        sys.exit(0)
    sys.exit(App().run(sys.argv))
