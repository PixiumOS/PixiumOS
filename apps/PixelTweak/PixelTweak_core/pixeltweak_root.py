"""Запуск помощника через pkexec."""
import json
import subprocess

from pixeltweak_config import HELPER_PATH
from pixeltweak_ops import job_timeout
from pixeltweak_state import state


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
