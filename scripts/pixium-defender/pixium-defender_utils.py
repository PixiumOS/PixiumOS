"""Общие утилиты: JSON-файлы, безопасный вывод текста, журнал и хеширование файлов."""
import hashlib
import json
import os
import re
import stat
import time

from pixium_defender_config import STATE_DIR, LOG


def load_json(path, default):
    """Читает JSON; при ошибке или неожиданном типе возвращает default."""
    try:
        with open(path, encoding="utf-8") as f:
            v = json.load(f)
        return v if isinstance(v, type(default)) else default
    except (OSError, ValueError):
        return default


def save_json(path, value):
    """Атомарная запись JSON через временный файл и os.replace."""
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(value, f)
    os.replace(tmp, path)


def clean(s):
    """Безопасный для показа текст: без управляющих и «переворачивающих» символов."""
    s = s.encode("utf-8", "replace").decode("utf-8")
    return re.sub("[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]", "?", s)


def log(msg):
    """Пишет строку в журнал; при размере > 1 МБ журнал ротируется в .1."""
    try:
        os.makedirs(STATE_DIR, mode=0o700, exist_ok=True)
        if os.path.exists(LOG) and os.path.getsize(LOG) > 1_000_000:
            os.replace(LOG, LOG + ".1")
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("%F %T ") + clean(msg) + "\n")
    except OSError:
        pass


def sha256_file(path):
    """SHA-256 обычного файла; симлинки и не-файлы отвергаются (OSError)."""
    h = hashlib.sha256()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise OSError("not a regular file")
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
