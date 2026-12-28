"""Переиспользуемые строки и кнопки для вкладок настроек."""
from pixeltweak_gi import Adw, Gtk
from pixeltweak_jobs import apply_job
from pixeltweak_jobs_base import bg
from pixeltweak_state import state
from pixeltweak_ui import ask, toast


# Неактивная строка «Текущее состояние» вверху вкладки.
def make_status_row(icon: str = "emblem-ok-symbolic") -> Adw.ActionRow:
    row = Adw.ActionRow()
    row.set_title("Текущее состояние")
    row.set_icon_name(icon)
    row.set_subtitle("…")
    row.set_activatable(False)
    row.add_css_class("status-row")
    return row
 
 
# info_func() читает состояние в фоне, чтобы окно не зависало.
def set_status_async(row: Adw.ActionRow, info_func):
    def done(res):
        row.set_subtitle(res if isinstance(res, str) else f"ошибка: {res}")
    bg(info_func, done)
 
 
def action_button(group, title: str, btn_label: str, callback, css="suggested-action", root=True):
    """callback(btn) вызывается по клику. root=True — кнопка блокируется на время root-задач."""
    row = Adw.ActionRow(title=title)
    btn = Gtk.Button(label=btn_label)
    if css:
        btn.add_css_class(css)
    btn.set_valign(Gtk.Align.CENTER)
    btn._pt_enabled = True
    btn.connect("clicked", lambda b: callback(b))
    row.add_suffix(btn)
    group.add(row)
    if root:
        state.action_buttons.append(btn)
    return btn
 
 
def add_refresh(group, refresh_func):
    def cb(_btn):
        refresh_func()
        toast("Статус обновлён")
    action_button(group, "Перечитать live-статус", "↻ Обновить", cb, css=None, root=False)
 
 
def add_rollback(group, name, build_ops, refresh, ok_note=None):
    """Кнопка отката: предыдущая версия или исходная (до PixelTweak).
    build_ops(mode) вызывается ПОСЛЕ выбора — состояние системы читается в этот момент."""
    def click(btn):
        def on_mode(mode):
            built = build_ops(mode)
            if isinstance(built, tuple):
                ops, msg = built
            else:
                ops = built
                msg = ok_note or f"{name}: откат выполнен (перезапустите PixelTweak, чтобы обновить поля)"
            apply_job(btn, ops, msg, f"{name}: откат", after=lambda ok: refresh())
 
        ask(
            btn.get_root(), f"Откатить настройки «{name}»?",
            "«Предыдущая» — то, что было до последнего сохранения. «Исходная» — самая первая "
            "версия до PixelTweak (если файла раньше не было, он будет удалён).",
            [("last", "Предыдущую", False), ("orig", "Исходную", True)],
            on_mode,
        )
    return action_button(group, f"Откатить «{name}»", "↩ Откатить", click, css=None)
