#!/usr/bin/env python3
"""
PixelTweak — слой интерфейса: системная светлая/тёмная тема + кнопка выбора языка.

Оригинальный pixeltweak.py НЕ изменяется: этот файл импортирует его и подменяет
только оформление (CSS по теме системы), тосты/диалоги (перевод) и окно-оболочку.
Вся логика (helper, polkit, бэкапы, откаты, журнал) работает ровно как раньше.

Запуск:  python3 pixeltweak_ui.py
Нужно, чтобы рядом лежали pixeltweak.py (оригинал) и pixeltweak_i18n.py (переводы).
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import pixeltweak_i18n as i18n
except ImportError as _e:
    sys.stderr.write(f"Не найден pixeltweak_i18n.py рядом с этим файлом ({_e}).\n")
    sys.exit(1)

try:
    import pixeltweak as core  # оригинальное приложение, без изменений
except ImportError as _e:
    sys.stderr.write(
        f"Не найден оригинальный pixeltweak.py рядом с этим файлом ({_e}).\n"
        "Сохраните оригинал под именем pixeltweak.py в этой же папке.\n"
    )
    sys.exit(1)

from gi.repository import Gtk, Adw, Gdk, Gio, GLib  # noqa: E402  (версии уже заданы в core)

# ══════════════════════════════════════════════════════════════════════
#  Палитры. Тёмная — ровно как в оригинале; светлая — под системную светлую тему.
# ══════════════════════════════════════════════════════════════════════
DARK = dict(core.COLORS)
DARK.update(lang_bg="#0f1a3d", lang_fg="#ffffff", lang_hover="#1a2a68", lang_pop="#141f45")

LIGHT = {
    "window_bg":     "#f3eefa",
    "panel_bg":      "#ffffff",
    "panel_bg2":     "#ece6f6",
    "border_color":  "#c8bbdc",
    "accent_purple": "#8a45f5",
    "accent_orange": "#e07000",
    "text_neutral":  "#241c34",
    "text_muted":    "#5d5070",
    "lang_bg":       "#e3eaff",
    "lang_fg":       "#14204a",
    "lang_hover":    "#d0dcff",
    "lang_pop":      "#ffffff",
}

# Кнопка языка по фото: синий глобус, жирное название, шеврон, тёмно-синий скруглённый фон
LANG_CSS = """
.lang-menu > button {
    background-color: @lang_bg;
    color: @lang_fg;
    border: none;
    border-radius: 10px;
    padding: 3px 12px;
    min-height: 28px;
    box-shadow: none;
}
.lang-menu > button:hover {
    background-color: @lang_hover;
    color: @lang_fg;
}
.lang-menu .lang-name {
    font-weight: 700;
    color: @lang_fg;
}
.lang-menu .lang-globe {
    font-size: 15px;
}
.lang-menu image {
    color: @lang_fg;
}
popover.lang-pop,
popover.lang-pop > contents {
    background-color: @lang_pop;
    border-radius: 10px;
}
.lang-item {
    background-color: transparent;
    border: none;
    border-radius: 6px;
    padding: 5px 12px;
    color: @text_neutral;
    font-weight: 600;
}
.lang-item:hover {
    background-color: @accent_purple;
    color: #ffffff;
}
.lang-item.active {
    background-color: @lang_bg;
    color: @lang_fg;
}
.lang-item.active:hover {
    background-color: @accent_purple;
    color: #ffffff;
}
"""

# ══════════════════════════════════════════════════════════════════════
#  Сохранение выбранного языка
# ══════════════════════════════════════════════════════════════════════
LANG_FILE = os.path.join(
    os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
    "pixeltweak", "lang",
)


def load_lang() -> str:
    code = core.read_file(LANG_FILE).strip()
    return code if code in i18n.CODES else "ru"


def save_lang(code: str):
    try:
        os.makedirs(os.path.dirname(LANG_FILE), exist_ok=True)
        with open(LANG_FILE, "w", encoding="utf-8") as f:
            f.write(code + "\n")
    except OSError:
        pass


# ══════════════════════════════════════════════════════════════════════
#  Перевод всплывающих сообщений и диалогов (подмена функций оригинала)
# ══════════════════════════════════════════════════════════════════════
_orig_ask = core.ask


def ask(parent, heading, body, options, on_choice, extra=None, cancel_label="Отмена"):
    opts = [(rid, i18n.tr(label), destructive) for rid, label, destructive in options]
    _orig_ask(parent, i18n.tr(heading), i18n.tr(body), opts, on_choice, extra, i18n.tr(cancel_label))


def toast(text: str, details: bool = False):
    overlay = core._toast_overlay
    if overlay is None:
        return
    t = Adw.Toast.new(i18n.tr(text)[:200])
    if hasattr(t, "set_use_markup"):
        t.set_use_markup(False)
    if details:
        t.set_button_label(i18n.tr("Подробности"))
        t.set_action_name("win.show-log")
        t.set_timeout(10)
    overlay.add_toast(t)


core.ask = ask
core.toast = toast


# ══════════════════════════════════════════════════════════════════════
#  Перевод виджетов страниц (заголовки, подписи, кнопки, списки)
# ══════════════════════════════════════════════════════════════════════
def _bind(obj, prop, getter, setter):
    """Переводит текущее значение и все последующие (асинхронные обновления статусов)."""
    key = "_pt_last_" + prop

    def apply(*_a):
        try:
            cur = getter()
        except Exception:  # noqa: BLE001
            return
        if not cur or cur == getattr(obj, key, None):
            return
        new = i18n.tr(cur)
        setattr(obj, key, new)
        if new != cur:
            setter(new)

    apply()
    obj.connect("notify::" + prop, apply)


def _translate_combo(row):
    model = row.get_model()
    if not isinstance(model, Gtk.StringList):
        return
    items = [model.get_string(i) for i in range(model.get_n_items())]
    new = [i18n.tr(t) for t in items]
    if new != items:
        selected = row.get_selected()
        row.set_model(Gtk.StringList.new(new))
        row.set_selected(selected)


def localize(root):
    def visit(w):
        if isinstance(w, Adw.PreferencesGroup):
            _bind(w, "title", w.get_title, w.set_title)
            _bind(w, "description", w.get_description, w.set_description)
        elif isinstance(w, Adw.PreferencesRow):
            _bind(w, "title", w.get_title, w.set_title)
            if isinstance(w, Adw.ActionRow):
                _bind(w, "subtitle", w.get_subtitle, w.set_subtitle)
            if isinstance(w, Adw.ComboRow):
                _translate_combo(w)
        elif isinstance(w, Gtk.Button):
            if w.get_label():
                _bind(w, "label", w.get_label, w.set_label)
        child = w.get_first_child()
        while child is not None:
            visit(child)
            child = child.get_next_sibling()

    visit(root)


# ══════════════════════════════════════════════════════════════════════
#  Приложение
# ══════════════════════════════════════════════════════════════════════
class App(core.PixelTweakApp):
    def on_activate(self, app):
        win = self.props.active_window
        if win is not None:
            win.present()
            return

        i18n.set_lang(load_lang())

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
        win.set_default_size(820, 760)
        self.win = win

        log_action = Gio.SimpleAction.new("show-log", None)
        log_action.connect("activate", lambda *_a: core.show_log(win))
        win.add_action(log_action)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self._pages = []

        switcher = Gtk.StackSwitcher()
        switcher.set_stack(self.stack)
        switch_scroll = Gtk.ScrolledWindow()
        switch_scroll.set_policy(Gtk.PolicyType.EXTERNAL, Gtk.PolicyType.NEVER)
        switch_scroll.set_propagate_natural_width(True)
        switch_scroll.set_min_content_width(240)
        switch_scroll.set_child(switcher)

        header = Adw.HeaderBar()
        header.set_title_widget(switch_scroll)

        self.log_btn = Gtk.Button()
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
        toolbar.set_content(self.stack)

        core._toast_overlay = Adw.ToastOverlay()
        core._toast_overlay.set_child(toolbar)
        win.set_content(core._toast_overlay)

        def fix_arrows(*_a):
            GLib.idle_add(lambda: (core.kill_popover_arrows(win), False)[1])
        win.connect("map", fix_arrows)
        self.stack.connect("notify::visible-child", fix_arrows)

        self.refresh_lang_ui()
        self.build_pages()
        win.present()

    # ── тема ─────────────────────────────────────────────────────────
    def apply_css(self):
        palette = DARK if Adw.StyleManager.get_default().get_dark() else LIGHT
        css = re.sub(r"@(\w+)", lambda m: palette[m.group(1)], core.CSS_TEMPLATE + LANG_CSS)
        self.css.load_from_data(css.encode("utf-8"))

    # ── кнопка языка (по фото) ───────────────────────────────────────
    def build_lang_button(self):
        btn = Gtk.MenuButton()
        btn.add_css_class("lang-menu")
        btn.set_valign(Gtk.Align.CENTER)

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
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

        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.lang_items = {}
        for code, name in i18n.LANGS:
            item = Gtk.Button()
            label = Gtk.Label(label=name, xalign=0)
            label.set_hexpand(True)
            item.set_child(label)
            item.add_css_class("lang-item")
            item.connect("clicked", lambda _b, c=code: self.on_pick_language(c))
            inner.append(item)
            self.lang_items[code] = item

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_max_content_height(420)
        scroll.set_propagate_natural_height(True)
        scroll.set_propagate_natural_width(True)
        scroll.set_child(inner)
        self.pop.set_child(scroll)
        btn.set_popover(self.pop)
        return btn

    def on_pick_language(self, code):
        self.pop.popdown()
        if code == i18n.get_lang():
            return
        i18n.set_lang(code)
        save_lang(code)
        self.refresh_lang_ui()
        self.build_pages()

    def refresh_lang_ui(self):
        current = i18n.get_lang()
        self.lang_label.set_label(i18n.lang_name(current))
        for code, item in self.lang_items.items():
            if code == current:
                item.add_css_class("active")
            else:
                item.remove_css_class("active")
        self.log_btn.set_label(i18n.tr("Журнал"))
        core._cancel_btn.set_label(i18n.tr("Отменить"))

    # ── страницы (пересобираются при смене языка) ────────────────────
    def build_pages(self):
        keep = self.stack.get_visible_child_name()
        for page in self._pages:
            self.stack.remove(page)
        self._pages = []
        core._ACTION_BUTTONS.clear()

        specs = [
            (core.page_zram,       "zram",     "💾 ZRAM"),
            (core.page_sysctl,     "sysctl",   "⚙️ " + i18n.tr("Ядро")),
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
        GLib.idle_add(lambda: (core.kill_popover_arrows(self.win), False)[1])


if __name__ == "__main__":
    if "--uninstall-helper" in sys.argv:
        if os.path.exists(core.HELPER_PATH):
            res = core.run_root([{"op": "uninstall_helper"}])
            ok, msg = core.summarize(res)
            print("Помощник удалён." if ok else f"Ошибка: {msg}")
            sys.exit(0 if ok else 1)
        print("Помощник не установлен.")
        sys.exit(0)
    sys.exit(App().run(sys.argv))
