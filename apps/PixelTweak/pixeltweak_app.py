#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Главное окно приложения: надстройка над оригинальным PixelTweakApp из ядра.

Добавляет системную светлую/тёмную тему, кнопку выбора языка с поиском,
адаптивную шапку (вкладки уходят во вторую строку в узком окне) и
пересборку страниц ядра при смене языка. Вся рабочая логика остаётся в ядре.
"""
import re

from pixeltweak_bootstrap import core
from gi.repository import Gtk, Adw, Gdk, Gio, GLib  # noqa: E402  (версии уже заданы в core)

import pixeltweak_fonts    # noqa: F401  (регистрирует шрифты при импорте)
import pixeltweak_dialogs  # noqa: F401  (подменяет core.ask / core.toast при импорте)
from pixeltweak_i18n_langs import LANGS, LANG_EN
from pixeltweak_i18n_engine import set_lang, get_lang, lang_name, tr
from pixeltweak_theme import DARK, LIGHT
from pixeltweak_styles import LANG_CSS, PIXEL_CSS
from pixeltweak_config import WIDTH_TABS_ROW, WIDTH_COMPACT
from pixeltweak_lang_store import load_lang, save_lang
from pixeltweak_localize import localize


class App(core.PixelTweakApp):
    def on_activate(self, app):
        """Собирает окно: шапка с вкладками, «Журнал», отмена, язык; затем страницы."""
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
        """Выбирает палитру по системной теме и подставляет её цвета в CSS."""
        palette = DARK if Adw.StyleManager.get_default().get_dark() else LIGHT
        css = re.sub(
            r"@(\w+)",
            lambda m: palette.get(m.group(1)) or DARK[m.group(1)],
            core.CSS_TEMPLATE + LANG_CSS + PIXEL_CSS,
        )
        self.css.load_from_data(css.encode("utf-8"))

    # ── кнопка языка и окно выбора ───────────────────────────────────
    def build_lang_button(self):
        """Кнопка-меню языка: глобус, название, поиск и список (родное + английское имя)."""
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

        # поиск языка
        self.lang_search = Gtk.SearchEntry()
        self.lang_search.add_css_class("lang-search")
        self.lang_search.connect("search-changed", lambda *_a: self.lang_list.invalidate_filter())
        self.lang_search.connect("activate", self.on_search_activate)
        outer.append(self.lang_search)

        # список: родное название слева, английское справа, галочка у текущего
        self.lang_list = Gtk.ListBox()
        self.lang_list.add_css_class("lang-list")
        self.lang_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.lang_list.set_activate_on_single_click(True)
        self.lang_list.set_filter_func(self._lang_filter)
        self.lang_list.connect("row-activated", lambda _l, row: self.on_pick_language(row.code))

        self.lang_items = {}
        self.lang_checks = {}
        for code, name in LANGS:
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
        """Фильтр списка языков по родному и английскому названию и коду."""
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
        """Enter в поиске выбирает первый подходящий язык."""
        for code, _n in LANGS:
            row = self.lang_items[code]
            if self._lang_filter(row):
                self.on_pick_language(code)
                return

    def on_pick_language(self, code):
        """Применяет язык: сохраняет выбор, обновляет шапку и пересобирает страницы."""
        self.pop.popdown()
        if code == get_lang():
            return
        set_lang(code)
        save_lang(code)
        self.refresh_lang_ui()
        self.build_pages()

    def refresh_lang_ui(self):
        """Обновляет подписи шапки и отметку текущего языка в списке."""
        current = get_lang()
        self.lang_label.set_label(lang_name(current))
        self.lang_btn.set_tooltip_text(lang_name(current))
        for code, row in self.lang_items.items():
            if code == current:
                row.add_css_class("active")
                self.lang_checks[code].set_opacity(1.0)
            else:
                row.remove_css_class("active")
                self.lang_checks[code].set_opacity(0.0)
        self.lang_search.set_placeholder_text(tr("Поиск языка…"))
        self.log_text.set_label(tr("Журнал"))
        self.log_btn.set_tooltip_text(tr("Журнал"))
        core._cancel_btn.set_label(tr("Отменить"))

    # ── страницы (пересобираются при смене языка) ────────────────────
    def build_pages(self):
        """Создаёт страницы ядра заново и переводит их виджеты; сохраняет открытую вкладку."""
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
