"""Проверка и одноразовая установка системного помощника."""
import json
import os
import subprocess

from pixeltweak_assets import BOOTSTRAP_CODE
from pixeltweak_config import HELPER_PATH, JOB_TIMEOUT
from pixeltweak_jobs_base import bg, set_busy
from pixeltweak_log import log_write
from pixeltweak_manifest import BOOTSTRAP_FILES, PRESERVE_IF_EXISTS
from pixeltweak_state import state
from pixeltweak_ui import ask, toast
from pixeltweak_utils import read_file


# Проверка выполняется перед каждым root-действием.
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


# Объясняет, что будет установлено, ставит помощник и вызывает then().
def install_helper(parent, then):
    body = (
        "Чтобы менять системные настройки, PixelTweak один раз устанавливает небольшой "
        f"системный помощник ({HELPER_PATH}) и правило polkit. Помощник умеет только заранее "
        "разрешённые операции (файлы настроек и несколько команд systemctl/sysctl).\n\n"
        "Уже существующий скрипт очистки кэша (cacheclean.sh) не изменяется.\n\n"
        "Сейчас система спросит пароль для установки — в этом окне будет упомянут python3, это нормально. "
        "Дальше окно пароля будет называться «PixelTweak хочет изменить настройки производительности»."
    )
 
    def go(_rid):
        state.job_seq += 1
        my_seq = state.job_seq
        set_busy(True)
        files = [{"path": p, "content": s, "mode": m,
                  "keep_existing": p in PRESERVE_IF_EXISTS}
                 for p, s, m in BOOTSTRAP_FILES]
 
        def work():
            if my_seq != state.job_seq:
                return -1, "отменено"
            proc = subprocess.Popen(
                ["pkexec", "/usr/bin/python3", "-c", BOOTSTRAP_CODE],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True,
            )
            state.current_proc = proc
            if my_seq != state.job_seq:
                proc._pt_cancelled = True
                try:
                    proc.terminate()
                except OSError:
                    pass
            try:
                _out, err = proc.communicate(input=json.dumps(files), timeout=JOB_TIMEOUT)
            except subprocess.TimeoutExpired:
                try:
                    proc.kill()
                except OSError:
                    pass
                try:
                    proc.communicate(timeout=3)
                except Exception:  # noqa: BLE001
                    pass
                return -1, f"превышен таймаут ({JOB_TIMEOUT} с)"
            finally:
                if state.current_proc is proc:
                    state.current_proc = None
            log_write(f"установка helper: код {proc.returncode} {err.strip()}")
            return proc.returncode, err
 
        def done(res):
            if my_seq != state.job_seq:
                return
            set_busy(False)
            if isinstance(res, Exception):
                toast(f"Установка помощника: {res}", details=True)
                return
            rc, err = res
            if rc == 0 and helper_ok():
                toast("Помощник установлен")
                then()
            elif rc in (126, 127):
                toast("Установка отменена")
            else:
                last = (err.strip().splitlines() or [f"код {rc}"])[-1]
                toast(f"Не удалось установить помощник: {last}", details=True)
 
        bg(work, done)
 
    ask(parent, "Одноразовая установка помощника", body,
        [("install", "Установить", False)], go)
