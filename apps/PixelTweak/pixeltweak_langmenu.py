# -*- coding: utf-8 -*-
"""Кнопка выбора языка и всплывающее окно с поиском (примесь к App).
"""
from pixeltweak_bootstrap import core
from gi.repository import Gtk, GLib
from pixeltweak_i18n import tr, get_lang, set_lang, lang_name
from pixeltweak_langs import LANGS, LANG_EN
from pixeltweak_settings import save_lang


class LangMenuMixin:
    """Требует от App: build_pages(), log_btn и log_text."""

    # ── кнопка языка и окно выбора ───────────────────────────────────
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
        for code, _n in LANGS:
            row = self.lang_items[code]
            if self._lang_filter(row):
                self.on_pick_language(code)
                return

    def on_pick_language(self, code):
        self.pop.popdown()
        if code == get_lang():
            return
        set_lang(code)
        save_lang(code)
        self.refresh_lang_ui()
        self.build_pages()

    def refresh_lang_ui(self):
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
