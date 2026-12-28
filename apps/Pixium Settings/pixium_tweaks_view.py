"""Tweaks: виджет, встроенный в окно настроек."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
from gi.repository import Adw, GLib, Gio, Gtk
from pixium_i18n import load_lang
from pixium_tweaks_i18n_data import CODES, LANG_EN, _pt_LANGS
from pixium_tweaks_i18n import _pt_set_lang, get_lang, lang_name, tr
from pixium_tweaks_core import _PT_CORE_ERROR, core
from pixium_tweaks_localize import _bind, _pt_save_lang, localize


# Ширина (sp), при которой вкладки уходят из шапки во вторую строку,
# и ширина, при которой «Журнал» и язык сжимаются до значков.
WIDTH_TABS_ROW = 900

WIDTH_COMPACT = 440


# ── Приложение


def _pt_map_lang(code: str) -> str:
    if code == "zh_CN":
        return "zh"
    return code if code in CODES else "en"


class TweaksView(Gtk.Box):
    """Embedded PixelTweak application view running on top of tweaks_core."""

    def __init__(self, win):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, hexpand=True, vexpand=True)
        self.add_css_class("tweaks-view")
        self.win = win
        if core is None:
            lbl = Gtk.Label(label=_PT_CORE_ERROR or "tweaks_core.py not found", wrap=True,
                            margin_top=24, margin_bottom=24, margin_start=24, margin_end=24)
            self.append(lbl)
            return

        _pt_set_lang(_pt_map_lang(load_lang()))

        if win.lookup_action("show-log") is None:
            log_action = Gio.SimpleAction.new("show-log", None)
            log_action.connect("activate", lambda *_a: core.show_log(win))
            win.add_action(log_action)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_vexpand(True)
        self._pages = []

        switcher = Gtk.StackSwitcher()
        switcher.set_stack(self.stack)
        switcher.remove_css_class("linked")
        switcher.add_css_class("tab-switcher")
        self.header_tabs = Gtk.ScrolledWindow()
        self.header_tabs.set_policy(Gtk.PolicyType.EXTERNAL, Gtk.PolicyType.NEVER)
        self.header_tabs.set_propagate_natural_width(True)
        self.header_tabs.set_min_content_width(240)
        self.header_tabs.set_child(switcher)

        switcher2 = Gtk.StackSwitcher()
        switcher2.set_stack(self.stack)
        switcher2.remove_css_class("linked")
        switcher2.add_css_class("tab-switcher")
        switcher2.set_halign(Gtk.Align.CENTER)
        bar_scroll = Gtk.ScrolledWindow()
        bar_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        bar_scroll.set_hexpand(True)
        bar_scroll.set_child(switcher2)
        self.tab_bar = Gtk.Box()
        self.tab_bar.add_css_class("tab-bar")
        self.tab_bar.append(bar_scroll)
        self.tab_bar.set_visible(False)

        header = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        header.set_title_widget(self.header_tabs)

        self.log_btn = Gtk.Button()
        self.log_btn.add_css_class("log-btn")
        log_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.log_icon = Gtk.Label(label="📜")
        self.log_text = Gtk.Label()
        log_box.append(self.log_icon)
        log_box.append(self.log_text)
        self.log_btn.set_child(log_box)
        self.log_btn.connect("clicked", lambda _b: core.show_log(win))
        header.pack_start(self.log_btn)

        core._cancel_btn = Gtk.Button()
        core._cancel_btn.add_css_class("destructive-action")
        core._cancel_btn.set_visible(False)
        _bind(core._cancel_btn, "label", core._cancel_btn.get_label, core._cancel_btn.set_label)
        core._cancel_btn.connect("clicked", core.cancel_current_job)
        header.pack_start(core._cancel_btn)

        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(header)
        toolbar.add_top_bar(self.tab_bar)
        toolbar.set_content(self.stack)

        core._toast_overlay = Adw.ToastOverlay(hexpand=True, vexpand=True)
        core._toast_overlay.set_child(toolbar)
        self.append(core._toast_overlay)

        self.setup_adaptive(win)

        def fix_arrows(*_a):
            GLib.idle_add(lambda: (core.kill_popover_arrows(win), False)[1])

        self.connect("map", fix_arrows)
        self.stack.connect("notify::visible-child", fix_arrows)

        self.refresh_lang_ui()
        self.build_pages()

    def setup_adaptive(self, win):
        try:
            bp1 = Adw.Breakpoint.new(
                Adw.BreakpointCondition.parse("max-width: %dsp" % WIDTH_TABS_ROW))
            bp1.add_setter(self.header_tabs, "visible", False)
            bp1.add_setter(self.tab_bar, "visible", True)
            win.add_breakpoint(bp1)

            bp2 = Adw.Breakpoint.new(
                Adw.BreakpointCondition.parse("max-width: %dsp" % WIDTH_COMPACT))
            bp2.add_setter(self.log_text, "visible", False)
            win.add_breakpoint(bp2)
        except Exception:  # noqa: BLE001
            state = {"w": -1}

            def tick(_widget, _clock):
                w = win.get_width()
                if w != state["w"] and w > 0:
                    state["w"] = w
                    tabs_row = w <= WIDTH_TABS_ROW
                    compact = w <= WIDTH_COMPACT
                    self.header_tabs.set_visible(not tabs_row)
                    self.tab_bar.set_visible(tabs_row)
                    self.log_text.set_visible(not compact)
                return GLib.SOURCE_CONTINUE

            win.add_tick_callback(tick)

    def build_lang_button(self):
        btn = Gtk.MenuButton()
        btn.add_css_class("lang-menu")
        btn.set_valign(Gtk.Align.CENTER)
        self.lang_btn = btn

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        globe = Gtk.Label(label="🌐")
        globe.add_css_class("lang-globe")
        self.lang_label = Gtk.Label()
        self.lang_label.add_css_class("lang-name")
        chevron = Gtk.Image.new_from_icon_name("pan-down-symbolic")
        box.append(globe)
        box.append(self.lang_label)
        box.append(chevron)
        btn.set_child(box)

        self.pop = Gtk.Popover()
        self.pop.add_css_class("lang-pop")
        self.pop.set_has_arrow(False)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

        self.lang_search = Gtk.SearchEntry()
        self.lang_search.add_css_class("lang-search")
        self.lang_search.connect("search-changed", lambda *_a: self.lang_list.invalidate_filter())
        self.lang_search.connect("activate", self.on_search_activate)
        outer.append(self.lang_search)

        self.lang_list = Gtk.ListBox()
        self.lang_list.add_css_class("lang-list")
        self.lang_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.lang_list.set_activate_on_single_click(True)
        self.lang_list.set_filter_func(self._lang_filter)
        self.lang_list.connect("row-activated", lambda _l, row: self.on_pick_language(row.code))

        self.lang_items = {}
        self.lang_checks = {}
        for code, name in _pt_LANGS:
            row = Gtk.ListBoxRow()
            row.code = code
            row.set_activatable(True)
            rbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
            native = Gtk.Label(label=name, xalign=0)
            native.set_hexpand(True)
            english = Gtk.Label(label=LANG_EN.get(code, ""), xalign=1)
            english.add_css_class("lang-sub")
            check = Gtk.Image.new_from_icon_name("object-select-symbolic")
            check.add_css_class("lang-check")
            check.set_opacity(0.0)
            rbox.append(native)
            rbox.append(english)
            rbox.append(check)
            row.set_child(rbox)
            self.lang_list.append(row)
            self.lang_items[code] = row
            self.lang_checks[code] = check

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_width(270)
        scroll.set_max_content_height(380)
        scroll.set_propagate_natural_height(True)
        scroll.set_propagate_natural_width(True)
        scroll.set_child(self.lang_list)
        outer.append(scroll)

        self.pop.set_child(outer)
        self.pop.connect("show", self.on_pop_show)
        btn.set_popover(self.pop)
        return btn

    def _lang_filter(self, row):
        q = self.lang_search.get_text().strip().lower()
        if not q:
            return True
        code = getattr(row, "code", "")
        hay = " ".join((lang_name(code), LANG_EN.get(code, ""), code)).lower()
        return q in hay

    def on_pop_show(self, *_a):
        self.lang_search.set_text("")
        self.lang_list.invalidate_filter()
        GLib.idle_add(lambda: (self.lang_search.grab_focus(), False)[1])

    def on_search_activate(self, *_a):
        for code, _n in _pt_LANGS:
            row = self.lang_items[code]
            if self._lang_filter(row):
                self.on_pick_language(code)
                return

    def on_pick_language(self, code):
        self.pop.popdown()
        if code == get_lang():
            return
        _pt_set_lang(code)
        _pt_save_lang(code)
        self.refresh_lang_ui()
        self.build_pages()

    def refresh_lang_ui(self):
        self.log_text.set_label(tr("Журнал"))
        self.log_btn.set_tooltip_text(tr("Журнал"))
        core._cancel_btn.set_label(tr("Отменить"))

    def build_pages(self):
        keep = self.stack.get_visible_child_name()
        for page in self._pages:
            self.stack.remove(page)
        self._pages = []
        core._ACTION_BUTTONS.clear()
        specs = [
            (core.page_zram,       "zram",     "💾 ZRAM"),
            (core.page_sysctl,     "sysctl",   "⚙️ " + tr("Ядро")),
            (core.page_earlyoom,   "earlyoom", "🛡️ EarlyOOM"),
            (core.page_gamemode,   "gamemode", "🎮 GameMode"),
            (core.page_cpupower,   "cpu",      "🧠 CPU"),
            (core.page_cacheclean, "cache",    "🧹 Cache"),
        ]
        for builder, name, title in specs:
            page = builder()
            localize(page)
            self.stack.add_titled(page, name, title)
            self._pages.append(page)
        if keep:
            self.stack.set_visible_child_name(keep)
        core.set_busy(core._busy)
        GLib.idle_add(lambda: (localize(self.stack), False)[1])
        GLib.idle_add(lambda: (core.kill_popover_arrows(self.win), False)[1])
