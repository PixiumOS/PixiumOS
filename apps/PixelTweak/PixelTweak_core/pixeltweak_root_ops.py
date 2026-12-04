"""
Низкоуровневая часть работы с root-помощником: конструкторы операций (W/R/D/C),
проверка установки helper'а, запуск одного pkexec на всё действие и разбор отчёта.
"""
import json
import os
import subprocess

from pixeltweak_constants import HELPER_PATH
from pixeltweak_state import state
from pixeltweak_system_files import BOOTSTRAP_FILES, PRESERVE_IF_EXISTS
from pixeltweak_utils import read_file


# ── операции для helper'а ────────────────────────────────────────────
def W(path, content, only_if_missing=False):
    """Записать файл (с бэкапом)."""
    return {"op": "write", "path": path, "content": content, "only_if_missing": only_if_missing}


def R(path, mode):
    """Восстановить файл из бэкапа: mode = 'last' | 'orig'."""
    return {"op": "restore", "path": path, "mode": mode}


def D(path):
    """Удалить файл (с бэкапом)."""
    return {"op": "remove", "path": path}


def C(cmd, **flags):
    """Выполнить разрешённую команду; flags: timeout, ignore, requires_prev, if_exists, if_missing."""
    op = {"op": "cmd", "cmd": cmd}
    op.update(flags)
    return op


def helper_ok() -> bool:
    """Всё ли установлено актуальным. Файлы из PRESERVE_IF_EXISTS (кастомный cacheclean.sh)
    проверяются только на наличие — их содержимое не сравнивается и не перезаписывается."""
    for p, src, _m in BOOTSTRAP_FILES:
        if p in PRESERVE_IF_EXISTS:
            if not os.path.exists(p):
                return False
        elif read_file(p) != src:
            return False
    return True


def job_timeout(ops: list) -> int:
    """180 с на ввод пароля + сумма таймаутов команд (иначе клиент оборвётся раньше helper'а)."""
    total = 180
    for op in ops:
        if op.get("op") == "cmd":
            try:
                total += min(int(op.get("timeout", 60)), 300)
            except (TypeError, ValueError):
                total += 60
    return total


def run_root(ops: list, timeout=None, seq=None) -> dict:
    """Один pkexec на всё действие, с таймаутом и поддержкой отмены."""
    if timeout is None:
        timeout = job_timeout(ops)
    if seq is not None and seq != state.job_seq:
        return {"status": "cancel", "results": []}
    try:
        proc = subprocess.Popen(
            ["pkexec", HELPER_PATH],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
    except FileNotFoundError:
        return {"status": "error", "error": "pkexec не найден", "results": []}
    state.current_proc = proc
    if seq is not None and seq != state.job_seq:  # отмена прилетела, пока запускались
        proc._pt_cancelled = True
        try:
            proc.terminate()
        except OSError:
            pass
    try:
        stdout, stderr = proc.communicate(input=json.dumps({"ops": ops}), timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            proc.kill()
        except OSError:
            pass
        try:
            proc.communicate(timeout=3)
        except Exception:  # noqa: BLE001
            pass
        return {"status": "error",
                "error": f"превышен таймаут ожидания ({timeout} с); helper мог продолжить работу — см. журнал",
                "results": []}
    except Exception as e:  # noqa: BLE001
        if getattr(proc, "_pt_cancelled", False):
            return {"status": "cancel", "results": []}
        return {"status": "error", "error": str(e), "results": []}
    finally:
        if state.current_proc is proc:
            state.current_proc = None

    try:
        results = json.loads(stdout)
        if not isinstance(results, list):
            raise ValueError("не список")
    except ValueError:
        results = None

    if getattr(proc, "_pt_cancelled", False) or proc.returncode in (126, 127, -15, -9):
        return {"status": "cancel", "results": results or []}
    if results is None:
        err = (stderr.strip().splitlines() or [f"код выхода {proc.returncode}"])[-1]
        return {"status": "error", "error": err, "results": [], "stderr": stderr}
    return {"status": "ok", "results": results}


def summarize(res: dict):
    """(успех?, краткий текст ошибки)."""
    if res["status"] == "cancel":
        return False, "отменено (пароль не введён)"
    if res["status"] == "error":
        return False, res.get("error", "неизвестная ошибка")
    results = res["results"]
    bad = [r for r in results if not r.get("ok")]
    if not bad:
        return True, ""
    done_n = sum(1 for r in results if r.get("ok") and not r.get("skipped"))
    parts = [f"{r['step']}: {r['msg']}" if r.get("msg") else r["step"] for r in bad]
    return False, f"выполнено {done_n} из {len(results)}; не удалось: " + "; ".join(parts)
