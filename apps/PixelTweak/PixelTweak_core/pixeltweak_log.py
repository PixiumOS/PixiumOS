"""
Журнал ~/.local/state/pixeltweak.log: потокобезопасная запись с ротацией и отчёт по root-задачам.
"""
import os
import threading
from datetime import datetime

from pixeltweak_constants import LOG_PATH
from pixeltweak_utils import read_file

_LOG_LOCK = threading.Lock()


def log_write(text: str):
    """Дописывает строку в журнал; при размере > 512 КБ оставляет только хвост."""
    with _LOG_LOCK:
        try:
            os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
            if os.path.exists(LOG_PATH) and os.path.getsize(LOG_PATH) > 512 * 1024:
                tail = read_file(LOG_PATH)[-200000:]
                with open(LOG_PATH, "w", encoding="utf-8") as f:
                    f.write(tail)
            with open(LOG_PATH, "a", encoding="utf-8") as f:
                f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {text}\n")
        except OSError:
            pass


def log_job(title: str, res: dict):
    """Записывает результат root-задачи: статус, ошибку и итог по каждому шагу."""
    lines = [f"── {title}: {res['status']}"]
    if res.get("error"):
        lines.append(f"   ошибка: {res['error']}")
    if res.get("stderr"):
        lines.append("   stderr: " + res["stderr"].strip().replace("\n", " | "))
    for r in res.get("results", []):
        mark = "OK  " if r.get("ok") else "FAIL"
        if r.get("skipped"):
            mark = "SKIP"
        tail = f" — {r['msg']}" if r.get("msg") else ""
        lines.append(f"   [{mark}] {r['step']}{tail}")
    log_write("\n".join(lines))
