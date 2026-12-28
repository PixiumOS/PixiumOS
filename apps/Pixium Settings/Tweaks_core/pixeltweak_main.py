#!/usr/bin/env python3
"""PixelTweak v3. Точка входа: запуск окна или --uninstall-helper."""
import os
import sys

from pixeltweak_app import PixelTweakApp
from pixeltweak_config import HELPER_PATH
from pixeltweak_ops import summarize
from pixeltweak_root import run_root


if __name__ == "__main__":
    if "--uninstall-helper" in sys.argv:
        if os.path.exists(HELPER_PATH):
            res = run_root([{"op": "uninstall_helper"}])
            ok, msg = summarize(res)
            print("Помощник удалён." if ok else f"Ошибка: {msg}")
            sys.exit(0 if ok else 1)
        print("Помощник не установлен.")
        sys.exit(0)
    app = PixelTweakApp()
    sys.exit(app.run(sys.argv))
