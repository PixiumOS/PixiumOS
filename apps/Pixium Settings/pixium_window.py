"""Главное окно: список разделов и переключение страниц."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
from gi.repository import Adw, GLib, Gtk
from pixium_i18n import LANGS, _, load_lang
from pixium_widgets import name_row
from pixium_page_sound import p_sound
from pixium_page_power import p_power
from pixium_page_appearance import p_appearance, p_multitasking
from pixium_page_input import p_keyboard, p_mouse
from pixium_page_privacy import p_access, p_notifications, p_privacy, p_search, p_sharing, p_wellbeing
from pixium_page_apps import p_apps
from pixium_page_system import p_system
from pixium_page_displays import p_displays
from pixium_page_accounts import p_accounts
from pixium_page_extras import extra, later, more
from pixium_page_network import p_network, p_wifi
from pixium_page_bluetooth import p_bluetooth
from pixium_page_printers import p_printers
from pixium_page_color import p_color
from pixium_eh_view import EasyHelperView
from pixium_tweaks_view import TweaksView
from pixium_cacheclean import CacheCleanView


PANELS = [("Wi-Fi", "network-wireless", p_wifi), ("Network", "network-wired", p_network),
          ("Bluetooth", "bluetooth-active", p_bluetooth), ("Displays", "video-display", p_displays),
          ("Sound", "audio-volume-high", p_sound), ("Power", "battery", p_power),
          ("Multitasking", "view-grid", p_multitasking),
          ("Appearance", "preferences-desktop-appearance", p_appearance),
          ("Apps", "view-app-grid", p_apps),
          ("Notifications", "preferences-system-notifications", p_notifications),
          ("Search", "system-search", p_search), ("Accounts", "avatar-default", p_accounts),
          ("Sharing", "folder-publicshare", p_sharing), ("Wellbeing", "preferences-system-time", p_wellbeing),
          ("Mouse & Touchpad", "input-mouse", p_mouse), ("Keyboard", "input-keyboard", p_keyboard),
          ("Color Management", "preferences-color", p_color), ("Printers", "printer", p_printers),
          ("Accessibility", "preferences-desktop-accessibility", p_access),
          ("Privacy & Security", "security-high", p_privacy), ("System", "preferences-system", p_system),
          ("EasyHelp", "/usr/share/ksnip_20261111-174102-removebg-preview.png", None),
          ("Tweaks", "/usr/share/ksnip_20261111-110114-removebg-preview.png", None),
          ("CacheClean", "/usr/share/icons/cacheclean.png", None)]


# Окно настроек: боковая панель разделов и содержимое выбранного.
class Window(Adw.ApplicationWindow):
    def __init__(self, app, current=0):
        super().__init__(application=app, title=_("Settings"), default_width=980, default_height=700)
        self.stack = Gtk.Stack(hexpand=True)
        self.side = Gtk.ListBox()
        for name, icon, _build in PANELS:
            box = Gtk.Box(spacing=12, margin_top=9, margin_bottom=9, margin_start=6)
            if icon.startswith("/"):
                img = Gtk.Image.new_from_file(icon)
                img.set_pixel_size(18)
                img.add_css_class("custom-tab-icon")
                box.append(img)
            else:
                box.append(Gtk.Image(icon_name=icon + "-symbolic"))
            label_text = name if name in ("EasyHelp", "Tweaks", "CacheClean") else _(name)
            box.append(Gtk.Label(label=label_text, xalign=0))
            self.side.append(box)
        search = Gtk.SearchEntry(margin_start=6, margin_end=6, placeholder_text=_("Search"))
        search.connect("search-changed", lambda w: self.side.invalidate_filter())
        self.side.set_filter_func(
            lambda r: search.get_text().lower() in (
                PANELS[r.get_index()][0] if PANELS[r.get_index()][0] in ("EasyHelp", "Tweaks", "CacheClean")
                else _(PANELS[r.get_index()][0])
            ).lower())
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, css_classes=["sidebar-box"])
        codes = list(LANGS)
        lang = Gtk.DropDown.new_from_strings(list(LANGS.values()))
        if load_lang() in codes:
            lang.set_selected(codes.index(load_lang()))
        lang.connect("notify::selected", lambda w, p: GLib.idle_add(app.change, codes[w.get_selected()]))
        head = Adw.HeaderBar(show_end_title_buttons=False,
                             title_widget=Gtk.Label(label=_("Settings")))
        for w in (head, search, Gtk.ScrolledWindow(vexpand=True, child=self.side), lang):
            left.append(w)
        left.set_size_request(260, -1)
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        self.title = Gtk.Label()
        right.append(Adw.HeaderBar(title_widget=self.title))
        right.append(self.stack)
        self.stack.set_vexpand(True)
        root = Gtk.Box()
        root.append(left)
        root.append(right)
        self.set_content(root)
        self._eh_view = None
        self._pt_view = None
        self._cc_view = None
        self.connect("close-request", lambda *_a: (self._shutdown_subapps(), False)[1])
        self.side.connect("row-selected", self.show_panel)
        self.side.select_row(self.side.get_row_at_index(current))

    def _shutdown_subapps(self):
        if getattr(self, "_eh_view", None) is not None:
            self._eh_view.shutdown()

    def show_panel(self, _list, row):
        if not row:
            return
        name, _icon, build = PANELS[row.get_index()]
        if name == "EasyHelp":
            if self._eh_view is None:
                self._eh_view = EasyHelperView()
                self.stack.add_named(self._eh_view, name)
            self.stack.set_visible_child(self._eh_view)
            self.title.set_label("EasyHelp")
            return
        if name == "Tweaks":
            if self._pt_view is None:
                self._pt_view = TweaksView(self)
                self.stack.add_named(self._pt_view, name)
            self.stack.set_visible_child(self._pt_view)
            self.title.set_label("Tweaks")
            return
        if name == "CacheClean":
            if self._cc_view is None:
                self._cc_view = CacheCleanView()
                self.stack.add_named(self._cc_view, name)
            self.stack.set_visible_child(self._cc_view)
            self.title.set_label("CacheClean")
            return
        old = self.stack.get_child_by_name(name)
        if old:
            self.stack.remove(old)
        page = Adw.PreferencesPage()
        try:
            merged = {}
            for title, rows in build() + extra(name) + more(name) + later(name):
                merged.setdefault(title, []).extend(filter(None, rows))
            for title, rows in merged.items():
                if not rows:
                    continue
                group = Adw.PreferencesGroup(title=GLib.markup_escape_text(_(title)))
                for r in rows:
                    group.add(r)
                page.add(group)
        except Exception as e:
            group = Adw.PreferencesGroup()
            group.add(name_row(str(e)))
            page.add(group)
        self.stack.add_named(page, name)
        self.stack.set_visible_child(page)
        self.title.set_label(_(name))
