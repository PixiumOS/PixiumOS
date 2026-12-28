"""Окно журнала и удаление системного помощника из него."""
import os

from pixeltweak_config import HELPER_PATH, LOG_PATH, POLICY_PATH
from pixeltweak_gi import GLib, Gtk
from pixeltweak_jobs import apply_job
from pixeltweak_ui import ask
from pixeltweak_utils import read_file


# Последние записи журнала; прокрутка сразу в конец.
def show_log(parent):
    text = read_file(LOG_PATH, "").strip()[-12000:] or "Журнал пуст."
    view = Gtk.TextView()
    view.set_editable(False)
    view.set_cursor_visible(False)
    view.set_monospace(True)
    view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
    buf = view.get_buffer()
    buf.set_text(text)
    scroll = Gtk.ScrolledWindow()
    scroll.set_min_content_height(300)
    scroll.set_min_content_width(520)
    scroll.set_child(view)
 
    def to_end():
        view.scroll_to_iter(buf.get_end_iter(), 0.0, False, 0.0, 0.0)
        return False
    GLib.idle_add(to_end)
 
    opts = []
    if os.path.exists(HELPER_PATH) or os.path.exists(POLICY_PATH):
        opts.append(("uninstall", "Удалить помощник", True))
 
    def on_choice(rid):
        if rid != "uninstall":
            return
 
        def really(_r):
            apply_job(None, [{"op": "uninstall_helper"}],
                      "Системный помощник и polkit-правило удалены",
                      "Удаление помощника")
        ask(parent, "Удалить системный помощник?",
            "Будут удалены /usr/libexec/pixeltweak-helper и polkit-правило. Настройки, "
            "сервисы и бэкапы останутся. При следующем действии программа предложит "
            "установить помощник заново.",
            [("rm", "Удалить", True)], really)
 
    ask(parent, "Журнал PixelTweak", LOG_PATH, opts, on_choice,
        extra=scroll, cancel_label="Закрыть")
