"""Класс приложения: запуск, тема и смена языка."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import json
import os
from gi.repository import Adw, Gdk, Gio, Gtk
from pixium_i18n import CONF, load_lang, set_lang
from pixium_eh_config import _eh_register_local_fonts
from pixium_eh_i18n import _eh_set_lang
from pixium_tweaks_i18n import _pt_set_lang
from pixium_tweaks_styles import _pt_register_local_fonts
from pixium_tweaks_view import _pt_map_lang
from pixium_subapp_css import _build_subapp_css
from pixium_theme import CSS, install_icons, palette
from pixium_window import Window


# Единое приложение: общий CSS, отслеживание темы и перезапуск окна при смене языка.
class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id="org.pixium.Settings")

    def do_activate(self):
        cur = load_lang()
        set_lang(cur)
        _eh_set_lang(cur)
        _pt_set_lang(_pt_map_lang(cur))
        if not getattr(self, "css", None):
            _eh_register_local_fonts()
            _pt_register_local_fonts()
            self.css = Gtk.CssProvider()
            self.sub_css = Gtk.CssProvider()
            self.watch_theme()
            # above USER priority, so ~/.config/gtk-4.0/gtk.css cannot keep the app light
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), self.css,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), self.sub_css,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_USER + 2)
        (self.props.active_window or Window(self)).present()

    def sync_gtk_theme(self, iface, _key):
        # older GTK3 apps follow gtk-theme, not color-scheme
        if iface.get_string("gtk-theme") in ("Adwaita", "Adwaita-dark"):
            dark = iface.get_string("color-scheme") == "prefer-dark"
            iface.set_string("gtk-theme", "Adwaita-dark" if dark else "Adwaita")

    def watch_theme(self):
        sm = Adw.StyleManager.get_default()
        source = Gio.SettingsSchemaSource.get_default()
        schema = source and source.lookup("org.gnome.desktop.interface", True)
        self.iface = Gio.Settings.new("org.gnome.desktop.interface") if schema else None
        busy = []

        def load(*_a):
            if busy:
                return
            busy.append(True)
            dark = True  # default when the system setting cannot be read
            if self.iface and os.geteuid() != 0 and schema.has_key("color-scheme"):
                dark = self.iface.get_string("color-scheme") == "prefer-dark"
            sm.set_color_scheme(Adw.ColorScheme.FORCE_DARK if dark else Adw.ColorScheme.FORCE_LIGHT)
            install_icons(dark)
            self.css.load_from_data((palette(dark) + CSS).encode())
            self.sub_css.load_from_data(_build_subapp_css(dark).encode())
            busy.clear()

        if self.iface:
            self.iface.connect("changed::color-scheme", load)
            self.iface.connect("changed::color-scheme", self.sync_gtk_theme)
        sm.connect("notify::dark", load)
        load()

    def change(self, code):
        old = self.props.active_window
        current = old.side.get_selected_row().get_index()
        CONF.write_text(json.dumps({"lang": code}))
        set_lang(code)
        _eh_set_lang(code)
        _pt_set_lang(_pt_map_lang(code))
        old._shutdown_subapps()
        Window(self, current).present()
        old.destroy()
        return False
