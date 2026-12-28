"""Подключение GTK4 / Libadwaita с понятной ошибкой, если пакетов нет.
Все модули берут Gtk, Adw и т. д. только отсюда."""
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
