"""Вспомогательные функции для терминала VTE: оформление, запуск процесса, подача данных."""
from easyhelper_gi import Gdk, GLib, Gtk, Pango, Vte


def rgba(r, g, b, a=1.0):
    """Создаёт Gdk.RGBA из компонент 0..1."""
    c = Gdk.RGBA()
    c.red, c.green, c.blue, c.alpha = r, g, b, a
    return c


def style_terminal(t):
    """Шрифт, цвета (полупрозрачный фон), прокрутка и Ctrl+Shift+C / Ctrl+Shift+V."""
    t.set_font(Pango.FontDescription("Unifont,VT323,Monospace 12"))
    try:
        t.set_cursor_shape(Vte.CursorShape.BLOCK)
    except Exception:
        pass
    t.set_color_foreground(rgba(0.90, 0.88, 0.94))
    t.set_color_background(rgba(0, 0, 0, 0.62))          # чёрный полупрозрачный
    t.set_color_cursor(rgba(0.66, 0.33, 0.97))
    t.set_scrollback_lines(20000)
    t.set_scroll_on_keystroke(True)
    t.set_audible_bell(False)
    t.set_allow_hyperlink(True)
    t.set_hexpand(True)
    t.set_vexpand(True)
    kc = Gtk.EventControllerKey()
    kc.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)

    def pressed(_c, keyval, _code, state):
        m = state & Gtk.accelerator_get_default_mod_mask()
        if m == (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK):
            if keyval in (Gdk.KEY_C, Gdk.KEY_c):
                t.copy_clipboard_format(Vte.Format.TEXT)
                return True
            if keyval in (Gdk.KEY_V, Gdk.KEY_v):
                t.paste_clipboard()
                return True
        return False

    kc.connect("key-pressed", pressed)
    t.add_controller(kc)


def spawn(term, argv, on_pid=None, cwd=None):
    """Асинхронно запускает процесс в терминале (с учётом разных сигнатур spawn_async в версиях VTE)."""
    def cb(_t, pid, err, *_a):
        if err:
            print("spawn error:", err)
        elif on_pid:
            on_pid(pid)

    args = (Vte.PtyFlags.DEFAULT, cwd, argv, None, GLib.SpawnFlags.DEFAULT, None, None, -1, None, cb)
    try:
        term.spawn_async(*args)
    except TypeError:
        term.spawn_async(*args, None)


def term_feed_text(term, text):
    """Выводит текст прямо в терминал (без запуска процесса)."""
    data = text.replace("\n", "\r\n").encode()
    try:
        term.feed(data)
    except TypeError:
        term.feed(data.decode(), -1)


def term_feed_child(term, data: bytes):
    """Отправляет байты в ввод дочернего процесса (как будто пользователь набрал их)."""
    try:
        term.feed_child(data)
    except TypeError:
        term.feed_child(data.decode(), -1)
