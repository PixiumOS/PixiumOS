#!/usr/bin/env python3
"""
PixelTweak v3 — минималистичный пиксельный центр настроек для Ubuntu / GNOME.
Управляет: ZRAM, sysctl, earlyoom, gamemode, CPU (через sysfs), cacheclean (systemd-таймер).

Как работают права:
  * один раз ставится маленький системный помощник /usr/libexec/pixeltweak-helper
    и polkit-правило с нормальным описанием («PixelTweak хочет изменить настройки…»);
  * помощник умеет ТОЛЬКО заранее разрешённые операции (белый список файлов и команд);
  * каждое действие — один вызов pkexec, в фоне, с отчётом по каждому шагу;
  * перед каждой записью делается бэкап (+ «исходная» версия), есть откат;
  * всё пишется в журнал ~/.local/state/pixeltweak.log.

cacheclean:
  * /usr/share/cacheclean/cacheclean.sh — пользовательский скрипт; PixelTweak создаёт его
    минимальную версию ТОЛЬКО если файла нет, и никогда не перезаписывает существующий;
  * базовые cacheclean.service / cacheclean.timer не перезаписываются, если уже существуют;
  * интервал учитывается с drop-in'ами cacheclean.timer.d/*.conf (например 30min.conf);
    при смене интервала PixelTweak пишет СВОЙ drop-in 99-pixeltweak.conf и не трогает чужие.
"""
import os
import sys

from pixeltweak_app import PixelTweakApp
from pixeltweak_constants import HELPER_PATH
from pixeltweak_root_ops import run_root, summarize


def uninstall_helper_cli() -> int:
    """Режим `--uninstall-helper`: удалить помощник без запуска GUI."""
    if os.path.exists(HELPER_PATH):
        res = run_root([{"op": "uninstall_helper"}])
        ok, msg = summarize(res)
        print("Помощник удалён." if ok else f"Ошибка: {msg}")
        return 0 if ok else 1
    print("Помощник не установлен.")
    return 0


def main() -> int:
    if "--uninstall-helper" in sys.argv:
        return uninstall_helper_cli()
    app = PixelTweakApp()
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
