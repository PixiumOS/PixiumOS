"""Главное окно: вкладки, заголовок, стиль."""
from pixeltweak_cache_page import page_cacheclean
from pixeltweak_config import APP_ID, APP_NAME
from pixeltweak_cpu_page import page_cpupower
from pixeltweak_earlyoom_page import page_earlyoom
from pixeltweak_gamemode_page import page_gamemode
from pixeltweak_gi import Adw, Gdk, Gio, GLib, Gtk
from pixeltweak_jobs_base import cancel_current_job
from pixeltweak_log_dialog import show_log
from pixeltweak_state import state
from pixeltweak_sysctl_page import page_sysctl
from pixeltweak_theme import CSS
from pixeltweak_zram_page import page_zram


def kill_popover_arrows(widget):
    """Убираем стрелку у всех поповеров штатным способом GTK (set_has_arrow)."""
    child = widget.get_first_child()
    while child is not None:
        if isinstance(child, Gtk.Popover):
            child.set_has_arrow(False)
        kill_popover_arrows(child)
        child = child.get_next_sibling()
 
 
class PixelTweakApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.connect("activate", self.on_activate)
 
    def on_activate(self, app):
 
        # повторный запуск — просто показываем уже открытое окно
        win = self.props.active_window
        if win is not None:
            win.present()
            return
 
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )
 
        sm = Adw.StyleManager.get_default()
        sm.set_color_scheme(Adw.ColorScheme.PREFER_DARK)
 
        win = Adw.ApplicationWindow(application=app)
        win.set_title(APP_NAME)
        win.set_default_size(820, 760)
 
        log_action = Gio.SimpleAction.new("show-log", None)
        log_action.connect("activate", lambda *_a: show_log(win))
        win.add_action(log_action)
 
        view_stack = Gtk.Stack()
        view_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
 
        tabs = [
            (page_zram(),       "zram",     "💾 ZRAM"),
            (page_sysctl(),     "sysctl",   "⚙️ Ядро"),
            (page_earlyoom(),   "earlyoom", "🛡️ EarlyOOM"),
            (page_gamemode(),   "gamemode", "🎮 GameMode"),
            (page_cpupower(),   "cpu",      "🧠 CPU"),
            (page_cacheclean(), "cache",    "🧹 Cache"),
        ]
        for page, name, title in tabs:
            view_stack.add_titled(page, name, title)
 
        switcher = Gtk.StackSwitcher()
        switcher.set_stack(view_stack)
 
        # В узком окне вкладки прокручиваются, а не вылезают за экран
        switch_scroll = Gtk.ScrolledWindow()
        switch_scroll.set_policy(Gtk.PolicyType.EXTERNAL, Gtk.PolicyType.NEVER)
        switch_scroll.set_propagate_natural_width(True)
        switch_scroll.set_min_content_width(240)
        switch_scroll.set_child(switcher)
 
        header = Adw.HeaderBar()
        header.set_title_widget(switch_scroll)
        log_btn = Gtk.Button(label="Журнал")
        log_btn.connect("clicked", lambda _b: show_log(win))
        header.pack_start(log_btn)
 
        # Кнопка отмены появляется только пока выполняется root-задача
        state.cancel_btn = Gtk.Button(label="Отменить")
        state.cancel_btn.add_css_class("destructive-action")
        state.cancel_btn.set_visible(False)
        state.cancel_btn.connect("clicked", cancel_current_job)
        header.pack_start(state.cancel_btn)
 
        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(header)
        toolbar.set_content(view_stack)
 
        state.toast_overlay = Adw.ToastOverlay()
        state.toast_overlay.set_child(toolbar)
        win.set_content(state.toast_overlay)
 
        def fix_arrows(*_a):
            GLib.idle_add(lambda: (kill_popover_arrows(win), False)[1])
        win.connect("map", fix_arrows)
        view_stack.connect("notify::visible-child", fix_arrows)
 
        win.present()
