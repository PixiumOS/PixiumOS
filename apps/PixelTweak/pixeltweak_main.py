#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PixelTweak — точка входа: системная тема и выбор языка поверх pixeltweak_core.

Запуск:  python3 pixeltweak_main.py
         python3 pixeltweak_main.py --uninstall-helper

Оригинальный pixeltweak.py с ядром должен лежать рядом под именем pixeltweak_core.py.
"""
import os
import sys

from pixeltweak_bootstrap import core
from pixeltweak_app import App


def uninstall_helper():
    """Удаляет системный помощник без запуска окна. Возвращает код выхода."""
    if not os.path.exists(core.HELPER_PATH):
        print("Помощник не установлен.")
        return 0
    res = core.run_root([{"op": "uninstall_helper"}])
    ok, msg = core.summarize(res)
    print("Помощник удалён." if ok else f"Ошибка: {msg}")
    return 0 if ok else 1


if __name__ == "__main__":
    if "--uninstall-helper" in sys.argv:
        sys.exit(uninstall_helper())
    sys.exit(App().run(sys.argv))
