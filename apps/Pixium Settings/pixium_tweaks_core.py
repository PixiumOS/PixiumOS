"""Tweaks: поиск и загрузка внешнего ядра tweaks_core / pixeltweak_core."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import os
import sys

# Код ниже ожидает, что __file__ указывает на файл запуска приложения.
__file__ = sys.modules["__main__"].__file__


# ══════════════════════════════════════════════════════════════════════
#  ЧАСТЬ 2. Слой интерфейса: системная тема + кнопка выбора языка
#  Ядро (pixeltweak_core.py) НЕ изменяется: здесь подменяется только
#  оформление (CSS по теме системы), тосты/диалоги (перевод) и окно-оболочка.
#  Вся логика (helper, polkit, бэкапы, откаты, журнал) работает как раньше.
# ══════════════════════════════════════════════════════════════════════
 
# Папки поиска ядра. realpath() раскрывает симлинк, поэтому запуск из другой папки
# или через ссылку находит pixeltweak_core.py рядом с настоящим файлом; папка самой
# ссылки проверяется вторым приоритетом.
_HERE = os.path.dirname(os.path.realpath(__file__))

_SEARCH_DIRS = list(dict.fromkeys((_HERE, os.path.dirname(os.path.abspath(__file__)))))

for _d in reversed(_SEARCH_DIRS):
    if _d in sys.path:
        sys.path.remove(_d)
    sys.path.insert(0, _d)

_CORE_PATH = os.path.join(_HERE, "pixeltweak_core.py")


def _find_other_copies():
    """Другие pixeltweak*.py / *.bak / *.orig / *~ рядом: их легко запустить или
    отредактировать по ошибке. Сам этот файл и ядро в список не входят."""
    me = os.path.realpath(__file__)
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
            if os.path.isfile(p) and p not in (me, core_real) and p not in found:
                found.append(p)
    return found

_OTHER_COPIES = _find_other_copies()

_SHOW_COPY_WARNING = bool(_OTHER_COPIES)

if _OTHER_COPIES:
    sys.stderr.write(
        "PixelTweak: рядом найдены другие копии — проверьте, что запускаете и правите нужный файл.\n"
        f"  запущен: {os.path.realpath(__file__)}\n"
        + "".join(f"  найдено: {p}\n" for p in _OTHER_COPIES)
    )

_TWEAKS_CORE_PATH = "/home/pixiumuser/Tweaks/tweaks_core.py"

_PT_CORE_ERROR = None

core = None

if os.path.isfile(_TWEAKS_CORE_PATH):
    import importlib.util as _ilu
    _pt_dir = os.path.dirname(_TWEAKS_CORE_PATH)
    if _pt_dir not in sys.path:
        sys.path.insert(0, _pt_dir)
    _spec = _ilu.spec_from_file_location("tweaks_core", _TWEAKS_CORE_PATH)
    if _spec and _spec.loader:
        core = _ilu.module_from_spec(_spec)
        sys.modules["tweaks_core"] = core
        _spec.loader.exec_module(core)

if core is None:
    try:
        import tweaks_core as core
    except ModuleNotFoundError:
        try:
            import pixeltweak_core as core  # оригинальное приложение, без изменений
        except ModuleNotFoundError as _e:
            if _e.name not in ("pixeltweak_core", "tweaks_core"):
                raise
            core = None
            _PT_CORE_ERROR = (
                f"Не найден файл ядра: {_TWEAKS_CORE_PATH}\n"
                "Искали также в: " + ", ".join(_SEARCH_DIRS)
            )

if core is not None:
    _core_dir = os.path.dirname(os.path.realpath(getattr(core, "__file__", "") or ""))
    if _core_dir and _core_dir not in [os.path.realpath(d) for d in _SEARCH_DIRS]:
        # ядро подхвачено не из папки приложения (например, установленная копия)
        sys.stderr.write(f"PixelTweak: ядро загружено из другой папки: {core.__file__}\n")
        _SHOW_COPY_WARNING = True

from gi.repository import Gtk, Adw, Gdk, Gio, GLib  # noqa: E402  (версии уже заданы в core)
