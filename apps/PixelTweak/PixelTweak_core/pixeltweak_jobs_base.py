"""Фоновые потоки, блокировка кнопок на время root-задач и отмена."""
import threading

from pixeltweak_gi import GLib
from pixeltweak_log import log_write
from pixeltweak_state import state
from pixeltweak_ui import toast


def bg(func, done=None):
    """func() выполняется в фоне, done(результат) — в главном потоке."""
    def worker():
        try:
            res = func()
        except Exception as e:  # noqa: BLE001
            res = e
        if done is not None:
            GLib.idle_add(lambda: (done(res), False)[1])
    threading.Thread(target=worker, daemon=True).start()
 
 
# ── блокировка параллельных root-задач + отмена ──────────────────────
# Запоминает «собственную» доступность кнопки, чтобы вернуть её после задачи
def btn_enable(btn, enabled: bool):
    btn._pt_enabled = enabled
    btn.set_sensitive(enabled and not state.busy)
 
 
def set_busy(value: bool):
    state.busy = value
    for b in state.action_buttons:
        b.set_sensitive((not value) and getattr(b, "_pt_enabled", True))
    if state.cancel_btn is not None:
        state.cancel_btn.set_visible(value)
 
 
def cancel_current_job(_btn=None):
    """Отмена ожидания. Надёжно останавливает только окно пароля: если helper уже
    запущен от root, он дорабатывает сам, а его отчёт попадёт в журнал."""
    state.job_seq += 1
    proc = state.current_proc
    state.current_proc = None
    if proc is not None:
        proc._pt_cancelled = True
        try:
            proc.terminate()
        except OSError:
            pass
    set_busy(False)
    log_write("операция отменена пользователем")
    toast("Запрос отменён. Если пароль уже был введён, часть шагов могла выполниться — см. журнал",
          details=True)
