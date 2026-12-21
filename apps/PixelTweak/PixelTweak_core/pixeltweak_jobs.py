"""Выполнение root-задачи из интерфейса: от клика до отчёта."""
from pixeltweak_install import helper_ok, install_helper
from pixeltweak_jobs_base import bg, set_busy
from pixeltweak_log import log_job
from pixeltweak_ops import summarize
from pixeltweak_root import run_root
from pixeltweak_state import state
from pixeltweak_ui import toast


def apply_job(btn, ops, ok_text, fail_text, after=None):
    """Выполнить root-задачу: проверка helper'а → один pkexec → отчёт по шагам → журнал."""
    if state.busy:
        toast("Подождите: другая операция ещё выполняется")
        return
    parent = btn.get_root() if btn is not None else None
 
    def start():
        state.job_seq += 1
        my_seq = state.job_seq
        set_busy(True)
 
        def work():
            res = run_root(ops, seq=my_seq)
            log_job(fail_text, res)
            return res
 
        def done(res):
            if my_seq != state.job_seq:  # задачу отменили — интерфейс уже свободен
                return
            set_busy(False)
            if isinstance(res, Exception):
                res = {"status": "error", "error": str(res), "results": []}
            ok, msg = summarize(res)
            if ok:
                toast(ok_text)
            else:
                toast(f"{fail_text}: {msg}", details=res["status"] != "cancel")
            if after is not None:
                after(ok)
 
        bg(work, done)
 
    if helper_ok():
        start()
    else:
        install_helper(parent, start)
