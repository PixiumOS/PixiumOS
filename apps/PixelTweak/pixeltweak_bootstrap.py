# -*- coding: utf-8 -*-
"""Поиск и подключение ядра pixeltweak_core, предупреждение о лишних копиях.

Импортируется раньше gi: версии GTK/Adw задаёт ядро.
"""
import os
import sys


# Запущенный скрипт (может быть симлинком).
_SCRIPT = getattr(sys.modules.get("__main__"), "__file__", None) or __file__

# Собственные модули приложения: не считаются «лишними копиями».
_OWN_MODULES = (
    "main", "bootstrap", "app", "langmenu", "widgets", "dialogs", "settings",
    "theme", "css", "fonts", "config", "i18n", "langs", "strings",
    "strings_common", "strings_helper", "strings_zram", "strings_kernel",
    "strings_earlyoom", "strings_gamemode", "strings_cpu", "strings_cache",
)


# Папки поиска ядра. realpath() раскрывает симлинк, поэтому запуск из другой папки
# или через ссылку находит pixeltweak_core.py рядом с настоящим файлом; папка самой
# ссылки проверяется вторым приоритетом.
_HERE = os.path.dirname(os.path.realpath(__file__))
_SEARCH_DIRS = list(dict.fromkeys((_HERE, os.path.dirname(os.path.abspath(_SCRIPT)))))
for _d in reversed(_SEARCH_DIRS):
    if _d in sys.path:
        sys.path.remove(_d)
    sys.path.insert(0, _d)
_CORE_PATH = os.path.join(_HERE, "pixeltweak_core.py")


def _find_other_copies():
    """Другие pixeltweak*.py / *.bak / *.orig / *~ рядом: их легко запустить или
    отредактировать по ошибке. Модули приложения и ядро в список не входят."""
    own = {os.path.realpath(os.path.join(_HERE, f"pixeltweak_{m}.py")) for m in _OWN_MODULES}
    own.add(os.path.realpath(_SCRIPT))
    core_real = os.path.realpath(_CORE_PATH)
    found = []
    for d in _SEARCH_DIRS:
        try:
            names = sorted(os.listdir(d))
        except OSError:
            continue
        for n in names:
            low = n.lower()
            if not low.startswith("pixeltweak"):
                continue
            if not (low.endswith(".py") or ".bak" in low or ".orig" in low or low.endswith("~")):
                continue
            p = os.path.realpath(os.path.join(d, n))
            if os.path.isfile(p) and p not in own and p != core_real and p not in found:
                found.append(p)
    return found


_OTHER_COPIES = _find_other_copies()
_SHOW_COPY_WARNING = bool(_OTHER_COPIES)
if _OTHER_COPIES:
    sys.stderr.write(
        "PixelTweak: рядом найдены другие копии — проверьте, что запускаете и правите нужный файл.\n"
        f"  запущен: {os.path.realpath(_SCRIPT)}\n"
        + "".join(f"  найдено: {p}\n" for p in _OTHER_COPIES)
    )


try:
    import pixeltweak_core as core  # оригинальное приложение, без изменений
except ModuleNotFoundError as _e:
    if _e.name != "pixeltweak_core":
        raise  # не хватает чего-то внутри ядра (например gi) — показываем настоящую ошибку
    _hint = ""
    if any(os.path.basename(p).lower() == "pixeltweak.py" for p in _OTHER_COPIES):
        _hint = ("Похоже, старый pixeltweak.py с ядром лежит рядом — "
                 "переименуйте его в pixeltweak_core.py.\n")
    sys.stderr.write(
        "Не найден файл ядра pixeltweak_core.py.\n"
        "Искали в: " + ", ".join(_SEARCH_DIRS) + "\n"
        + _hint
        + "Переименуйте старый (оригинальный) pixeltweak.py в pixeltweak_core.py "
        "и положите его в ту же папку, где лежит этот файл.\n"
    )
    sys.exit(1)

_core_dir = os.path.dirname(os.path.realpath(getattr(core, "__file__", "") or ""))
if _core_dir and _core_dir not in [os.path.realpath(d) for d in _SEARCH_DIRS]:
    # ядро подхвачено не из папки приложения (например, установленная копия)
    sys.stderr.write(f"PixelTweak: ядро загружено из другой папки: {core.__file__}\n")
    _SHOW_COPY_WARNING = True


SHOW_COPY_WARNING = _SHOW_COPY_WARNING
