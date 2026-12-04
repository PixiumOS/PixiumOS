"""Инициализация GObject Introspection.

Фиксирует версии GTK-библиотек ДО их импорта и реэкспортирует нужные классы.
Все остальные модули берут Gtk/Adw/GLib/... только отсюда, чтобы порядок
require_version всегда был правильным.
"""
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Vte", "3.91")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Adw, Gdk, GdkPixbuf, GLib, Gtk, Pango, Vte  # noqa: E402,F401
