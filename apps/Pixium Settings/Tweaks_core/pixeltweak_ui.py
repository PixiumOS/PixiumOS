"""Базовые элементы интерфейса: всплывающие уведомления и диалоги."""
from pixeltweak_gi import Adw
from pixeltweak_state import state


def toast(text: str, details: bool = False):
    """details=True добавляет кнопку «Подробности» (открывает журнал)."""
    if state.toast_overlay is None:
        return
    t = Adw.Toast.new(text[:200])
    if hasattr(t, "set_use_markup"):
        t.set_use_markup(False)
    if details:
        t.set_button_label("Подробности")
        t.set_action_name("win.show-log")
        t.set_timeout(10)
    state.toast_overlay.add_toast(t)
 
 
def ask(parent, heading, body, options, on_choice, extra=None, cancel_label="Отмена"):
    """Диалог. options: [(id, подпись, destructive)]. on_choice(id) — при выборе не-«отмены»."""
    use_alert = hasattr(Adw, "AlertDialog")
    if use_alert:
        d = Adw.AlertDialog(heading=heading, body=body)
    else:
        d = Adw.MessageDialog(transient_for=parent, heading=heading, body=body)
    d.add_response("cancel", cancel_label)
    for rid, label, destructive in options:
        d.add_response(rid, label)
        if destructive:
            d.set_response_appearance(rid, Adw.ResponseAppearance.DESTRUCTIVE)
    d.set_default_response("cancel")
    d.set_close_response("cancel")
    if extra is not None:
        d.set_extra_child(extra)
 
    def on_resp(_d, rid):
        if rid != "cancel" and on_choice is not None:
            on_choice(rid)
 
    d.connect("response", on_resp)
    if use_alert:
        d.present(parent)
    else:
        d.present()
