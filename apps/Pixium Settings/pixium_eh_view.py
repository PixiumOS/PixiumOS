"""EasyHelper: главный виджет, встроенный в окно настроек."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
from gi.repository import Adw, Gtk
from pixium_i18n import load_lang
from pixium_eh_config import LANG_INDEX
from pixium_eh_i18n import L, _eh_CUR, _eh_save_lang, _eh_set_lang
from pixium_eh_widgets import load_logo
from pixium_eh_page_shortcuts import ShortcutsPage
from pixium_eh_page_commands import CommandsPage
from pixium_eh_page_journal import JournalPage
from pixium_eh_page_sandbox import SandboxPage
from pixium_eh_dialogs import RunDialog, SystemRunWindow


# <<OFFLINE-DATA-END>>
 
 


class EasyHelperView(Gtk.Box):
    """Embedded EasyHelper application view for Pixium Settings."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, hexpand=True, vexpand=True)
        self.add_css_class("easyhelper-view")
        self.add_css_class("opaque-bg")
        self.journal_entries = []
        self._current_page = "keys"
        self.toasts = Adw.ToastOverlay(hexpand=True, vexpand=True)
        self.append(self.toasts)
        self._build_ui("keys")

    def _build_ui(self, page="keys"):
        _eh_set_lang(load_lang())
        self.journal = JournalPage(self.journal_entries)
        self.sandbox = SandboxPage()
        self.shortcuts = ShortcutsPage(on_done=lambda: None)
        self.commands = CommandsPage(self.request_run)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, vexpand=True)
        self.stack.add_titled(self.shortcuts, "keys", L("⌨ Горячие клавиши", "⌨ Shortcuts", "⌨ 快捷键"))
        self.stack.add_titled(self.commands, "cmds", L("📦 Команды", "📦 Commands", "📦 命令"))
        self.stack.add_titled(self.sandbox, "sandbox", L("🧪 Песочница", "🧪 Sandbox", "🧪 沙盒"))
        self.stack.add_titled(self.journal, "journal", L("📜 Журнал", "📜 Journal", "📜 日志"))
        self.stack.connect("notify::visible-child-name", self.on_page)

        header = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        header.set_title_widget(Gtk.StackSwitcher(stack=self.stack))

        title_row = Gtk.Box(spacing=14)
        logo = load_logo(64)
        if logo:
            title_row.append(logo)
        title_row.append(Gtk.Label(label="EasyHelper", xalign=0, valign=Gtk.Align.CENTER,
                                   css_classes=["app-title"]))

        head = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=14, margin_bottom=10,
                       margin_start=20, margin_end=20)
        head.append(title_row)
        head.append(Gtk.Label(
            xalign=0, wrap=True, css_classes=["app-sub"],
            label=L("Помощник для новичков в PixiumOS. Показывает полезные горячие клавиши вашей системы, "
                    "объясняет популярные команды простыми словами и даёт безопасную песочницу-терминал, "
                    "где можно пробовать что угодно.",
                    "A helper for newcomers to PixiumOS. Shows useful keyboard shortcuts of your system, "
                    "explains popular commands in plain words, and provides a safe sandbox terminal "
                    "where you can try anything.",
                    "PixiumOS 新手助手。展示你系统中实用的键盘快捷键，用通俗易懂的语言讲解常用命令，"
                    "并提供一个安全的沙盒终端，你可以在里面随意尝试。")))

        head_wrap = Gtk.Box(css_classes=["opaque-bg"])
        head_wrap.append(Adw.Clamp(maximum_size=760, child=head, hexpand=True))

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        root.append(header)
        root.append(head_wrap)
        root.append(self.stack)
        self.toasts.set_child(root)
        if page and page != "keys":
            self.stack.set_visible_child_name(page)

    def set_language(self, code):
        if code not in LANG_INDEX or code == _eh_CUR:
            return
        _eh_set_lang(code)
        _eh_save_lang(code)
        page = self.stack.get_visible_child_name()
        if page == "sandbox":
            page = "keys"
        self.sandbox.shutdown()
        self._build_ui(page)

    def set_busy(self, busy, pct=None):
        pass

    def toast(self, text):
        self.toasts.add_toast(Adw.Toast.new(text))

    def on_page(self, *_):
        if self.stack.get_visible_child_name() == "sandbox":
            self.sandbox.start()

    def shutdown(self):
        if getattr(self, "sandbox", None) is not None:
            self.sandbox.shutdown()

    def request_run(self, cmd, desc, danger):
        RunDialog(self.get_root(), cmd, desc, danger, self.do_run).present()

    def do_run(self, target, cmd):
        if target == "sandbox":
            self.journal.add("sandbox", cmd)
            self.stack.set_visible_child_name("sandbox")
            self.sandbox.send(cmd)
        else:
            self.journal.add("system", cmd)
            SystemRunWindow(self.get_root(), cmd).present()


# Связка после разбиения: _eh_CUR переприсваивается в pixium_eh_i18n,
# поэтому перед сменой языка берём его актуальное значение.
import pixium_eh_i18n  # noqa: E402
_set_language = EasyHelperView.set_language


def _set_language_synced(self, code):
    global _eh_CUR
    _eh_CUR = pixium_eh_i18n._eh_CUR
    _set_language(self, code)


EasyHelperView.set_language = _set_language_synced
