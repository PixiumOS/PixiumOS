"""Версии GTK-библиотек и их импорт. Все модули берут Gtk, Adw и т. д. отсюда."""


import gi
 
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Vte", "3.91")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Adw, Gdk, GdkPixbuf, GLib, Gtk, Pango, Vte  # noqa: E402
