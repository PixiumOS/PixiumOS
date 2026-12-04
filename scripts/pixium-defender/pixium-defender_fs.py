"""Работа с файловой системой: какие каталоги проверять, какие пропускать, и обход дерева."""
import os
import re
from collections import OrderedDict

from pixium_defender_config import HOME, USER, DATA_DIR, STATE_DIR, CONF_DIR

# Каталоги, которые не стоит проверять: кэши, сборки, профили браузеров и т. п.
SKIP_NAMES = {".cache", "node_modules", ".git", "__pycache__", "Cache", "CacheStorage", "Code Cache", "GPUCache",
              "cache2", ".npm", ".cargo", ".rustup", ".gradle", ".m2", "site-packages", ".venv", "venv", "shadercache",
              ".mozilla", "google-chrome", "chromium", "BraveSoftware", "steamapps", ".thumbnails"}
# Собственные данные программы (в том числе карантин)
SKIP_PATHS = {DATA_DIR, STATE_DIR, CONF_DIR}


def user_dirs():
    """«Загрузки» и «Рабочий стол» из user-dirs.dirs плюс типичные локализованные имена."""
    names = ["Downloads", "Desktop", "Загрузки", "Завантаження", "Рабочий стол", "Стільниця"]
    found = []
    try:
        with open(os.path.join(HOME, ".config/user-dirs.dirs"), encoding="utf-8") as f:
            for m in re.finditer(r'XDG_(DOWNLOAD|DESKTOP)_DIR="\$HOME/([^"]+)"', f.read()):
                found.append(os.path.join(HOME, m.group(2)))
    except OSError:
        pass
    found += [os.path.join(HOME, n) for n in names]
    return [d for d in OrderedDict.fromkeys(found) if os.path.isdir(d)]


def hot_dirs():
    """Самые рискованные места: загрузки, рабочий стол, автозапуск, ~/.local/bin, пользовательские юниты."""
    extra = [".config/autostart", ".local/bin", ".config/systemd/user", ".local/share/applications"]
    return user_dirs() + [p for p in (os.path.join(HOME, e) for e in extra) if os.path.isdir(p)]


def removable_roots():
    """Точки монтирования флешек и внешних дисков текущего пользователя."""
    out = []
    for base in ("/media/" + USER, "/run/media/" + USER, "/mnt"):
        try:
            out += [e.path for e in os.scandir(base) if e.is_dir(follow_symlinks=False)]
        except OSError:
            pass
    return out


def walk(root, skip=True, max_depth=40):
    """Обход каталогов без перехода по симлинкам: yield (каталог, список DirEntry)."""
    stack = [(root, 0)]
    while stack:
        d, depth = stack.pop()
        try:
            entries = list(os.scandir(d))
        except OSError:
            continue
        yield d, entries
        if depth < max_depth:
            for e in entries:
                try:
                    if e.is_dir(follow_symlinks=False) and e.path not in SKIP_PATHS and not (skip and e.name in SKIP_NAMES):
                        stack.append((e.path, depth + 1))
                except OSError:
                    pass
