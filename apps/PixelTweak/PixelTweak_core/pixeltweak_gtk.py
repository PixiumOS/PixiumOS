"""
Безопасная загрузка GTK4 / Libadwaita.
Остальные модули импортируют Gtk, Adw, Gdk, Gio, GLib отсюда, поэтому при отсутствии
пакетов пользователь получает понятное сообщение, а не traceback.
"""
import sys

try:
    import gi
    gi.require_version('Gtk', '4.0')
    gi.require_version('Adw', '1')
    from gi.repository import Gtk, Adw, Gdk, Gio, GLib
except (ImportError, ValueError) as _e:
    sys.stderr.write(
        f"Не удалось загрузить GTK4 / Libadwaita ({_e}).\n"
        "Установите пакеты: sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1\n"
    )
    sys.exit(1)
