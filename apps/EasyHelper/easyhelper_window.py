"""Главное окно: шапка с логотипом, переключатель страниц, выбор языка, запуск команд."""
from easyhelper_dialogs import RunDialog, SystemRunWindow
from easyhelper_gi import Adw, Gtk
from easyhelper_i18n import L
from easyhelper_page_commands import CommandsPage
from easyhelper_page_journal import JournalPage
from easyhelper_page_sandbox import SandboxPage
from easyhelper_page_shortcuts import ShortcutsPage
from easyhelper_ui_widgets import load_logo, make_lang_button


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app, page=None, size=(900, 800)):
        super().__init__(application=app, title="EasyHelper", default_width=size[0], default_height=size[1])
        self.app = app
        self.journal = JournalPage(app.journal_entries)
        self.sandbox = SandboxPage()
        self.shortcuts = ShortcutsPage(on_done=app.on_ui_ready)
        self.commands = CommandsPage(self.request_run)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, vexpand=True)
        self.stack.add_titled(self.shortcuts, "keys", L("⌨ Горячие клавиши", "⌨ Shortcuts", "⌨ 快捷键"))
        self.stack.add_titled(self.commands, "cmds", L("📦 Команды", "📦 Commands", "📦 命令"))
        self.stack.add_titled(self.sandbox, "sandbox", L("🧪 Песочница", "🧪 Sandbox", "🧪 沙盒"))
        self.stack.add_titled(self.journal, "journal", L("📜 Журнал", "📜 Journal", "📜 日志"))
        self.stack.connect("notify::visible-child-name", self.on_page)

        header = Adw.HeaderBar()
        header.set_title_widget(Gtk.StackSwitcher(stack=self.stack))
        self.lang_btn, self._lang_label = make_lang_button(app.set_language)
        header.pack_end(self.lang_btn)

        # ── заголовок приложения: логотип + название + описание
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
        self.toasts = Adw.ToastOverlay()
        self.toasts.set_child(root)
        self.set_content(self.toasts)
        self.connect("close-request", self.on_close)
        if page and page != "keys":
            self.stack.set_visible_child_name(page)

    def set_busy(self, busy, pct=None):
        """Показывает на кнопке языка индикатор занятости (⏳ и необязательный процент)."""
        suffix = ""
        if busy:
            suffix = f" ⏳ {pct}%" if pct is not None else " ⏳"
        self.lang_btn.set_label(self._lang_label + suffix)

    def toast(self, text):
        self.toasts.add_toast(Adw.Toast.new(text))

    def on_page(self, *_):
        """Песочница запускается лениво — при первом открытии вкладки."""
        if self.stack.get_visible_child_name() == "sandbox":
            self.sandbox.start()

    def on_close(self, *_):
        self.sandbox.shutdown()
        return False

    def request_run(self, cmd, desc, danger):
        RunDialog(self, cmd, desc, danger, self.do_run).present()

    def do_run(self, target, cmd):
        """Выполняет команду в выбранном месте и пишет её в журнал."""
        if target == "sandbox":
            self.journal.add("sandbox", cmd)
            self.stack.set_visible_child_name("sandbox")
            self.sandbox.send(cmd)
        else:
            self.journal.add("system", cmd)
            SystemRunWindow(self, cmd).present()
