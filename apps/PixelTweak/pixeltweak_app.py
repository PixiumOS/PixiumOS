# -*- coding: utf-8 -*-
"""Главный класс приложения: окно, адаптивная вёрстка, тема и страницы.
"""
from pixeltweak_bootstrap import core, SHOW_COPY_WARNING as _SHOW_COPY_WARNING
from gi.repository import Gtk, Adw, Gdk, Gio, GLib

from pixeltweak_config import WIDTH_TABS_ROW, WIDTH_COMPACT
from pixeltweak_css import build_css
from pixeltweak_dialogs import toast  # заодно подменяет core.ask и core.toast
from pixeltweak_fonts import register_local_fonts
from pixeltweak_i18n import tr, set_lang
from pixeltweak_langmenu import LangMenuMixin
from pixeltweak_settings import load_lang
from pixeltweak_theme import DARK, LIGHT
from pixeltweak_widgets import localize, _bind


# Шрифты нужно подключить до создания окна.
register_local_fonts()


class App(LangMenuMixin, core.PixelTweakApp):
    """Окно-оболочка вокруг страниц ядра: тема, вкладки, перевод."""

    def on_activate(self, app):
        win = self.props.active_window
        if win is not None:
            win.present()
            return

        set_lang(load_lang())

        # CSS подгружается заново при смене системной темы (светлая ↔ тёмная)
        self.css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), self.css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        sm = Adw.StyleManager.get_default()
        sm.set_color_scheme(Adw.ColorScheme.DEFAULT)  # следуем системной теме
        sm.connect("notify::dark", lambda *_a: self.apply_css())
        self.apply_css()

        win = Adw.ApplicationWindow(application=app)
        win.set_title(core.APP_NAME)
        win.set_default_size(940, 760)
        win.set_size_request(320, 360)  # окно можно сильно сузить
        self.win = win

        log_action = Gio.SimpleAction.new("show-log", None)
        log_action.connect("activate", lambda *_a: core.show_log(win))
        win.add_action(log_action)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self._pages = []

        # вкладки в шапке (широкое окно)
        switcher = Gtk.StackSwitcher()
        switcher.set_stack(self.stack)
        switcher.remove_css_class("linked")
        switcher.add_css_class("tab-switcher")
        self.header_tabs = Gtk.ScrolledWindow()
        self.header_tabs.set_policy(Gtk.PolicyType.EXTERNAL, Gtk.PolicyType.NEVER)
        self.header_tabs.set_propagate_natural_width(True)
        self.header_tabs.set_min_content_width(240)
        self.header_tabs.set_child(switcher)

        # те же вкладки отдельной строкой (узкое окно)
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

        header = Adw.HeaderBar()
        header.set_title_widget(self.header_tabs)

        # кнопка «Журнал» с иконкой-свитком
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
        # ядро может менять текст кнопки по-русски во время задач — переводим и его
        _bind(core._cancel_btn, "label", core._cancel_btn.get_label, core._cancel_btn.set_label)
        core._cancel_btn.connect("clicked", core.cancel_current_job)
        header.pack_start(core._cancel_btn)

        header.pack_end(self.build_lang_button())

        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(header)
        toolbar.add_top_bar(self.tab_bar)
        toolbar.set_content(self.stack)

        core._toast_overlay = Adw.ToastOverlay()
        core._toast_overlay.set_child(toolbar)
        win.set_content(core._toast_overlay)

        self.setup_adaptive(win)

        def fix_arrows(*_a):
            GLib.idle_add(lambda: (core.kill_popover_arrows(win), False)[1])

        win.connect("map", fix_arrows)
        self.stack.connect("notify::visible-child", fix_arrows)

        self.refresh_lang_ui()
        self.build_pages()
        win.present()
        if _SHOW_COPY_WARNING:
            GLib.timeout_add(800, lambda: (toast(
                "Рядом найдены другие копии pixeltweak*.py или .bak — "
                "убедитесь, что запущен нужный файл (см. терминал)"), False)[1])

    # ── адаптация под маленькое окно ─────────────────────────────────
    def setup_adaptive(self, win):
        """Вкладки уходят во вторую строку, а «Журнал»/язык сжимаются до значков."""
        try:
            bp1 = Adw.Breakpoint.new(
                Adw.BreakpointCondition.parse("max-width: %dsp" % WIDTH_TABS_ROW))
            bp1.add_setter(self.header_tabs, "visible", False)
            bp1.add_setter(self.tab_bar, "visible", True)
            win.add_breakpoint(bp1)

            bp2 = Adw.Breakpoint.new(
                Adw.BreakpointCondition.parse("max-width: %dsp" % WIDTH_COMPACT))
            bp2.add_setter(self.lang_label, "visible", False)
            bp2.add_setter(self.log_text, "visible", False)
            win.add_breakpoint(bp2)
        except Exception:  # noqa: BLE001  (libadwaita < 1.4 — запасной вариант)
            state = {"w": -1}

            def tick(_widget, _clock):
                w = win.get_width()
                if w != state["w"] and w > 0:
                    state["w"] = w
                    tabs_row = w <= WIDTH_TABS_ROW
                    compact = w <= WIDTH_COMPACT
                    self.header_tabs.set_visible(not tabs_row)
                    self.tab_bar.set_visible(tabs_row)
                    self.lang_label.set_visible(not compact)
                    self.log_text.set_visible(not compact)
                return GLib.SOURCE_CONTINUE

            win.add_tick_callback(tick)

    # ── тема ─────────────────────────────────────────────────────────
    def apply_css(self):
        """Выбирает палитру по системной теме и загружает CSS."""
        palette = DARK if Adw.StyleManager.get_default().get_dark() else LIGHT
        self.css.load_from_data(build_css(palette).encode("utf-8"))

    # ── страницы (пересобираются при смене языка) ────────────────────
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
        # повторный проход подхватывает виджеты, созданные после сборки страниц;
        # localize идемпотентен (обработчики и модели комбо не дублируются)
        GLib.idle_add(lambda: (localize(self.stack), False)[1])
        GLib.idle_add(lambda: (core.kill_popover_arrows(self.win), False)[1])
