"""EasyHelper: страница журнала."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import time
from gi.repository import Adw, Gtk
from pixium_eh_i18n import L
from pixium_eh_widgets import make_card


class JournalPage(Gtk.Box):
    def __init__(self, entries):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_start=0, margin_end=0, margin_top=0)
        self.add_css_class("opaque-bg"); self.add_css_class("easyhelper-view")
        self.entries = entries          # общий список: (время, "sandbox"/"system", команда)
        self.empty = Gtk.Label(
            label=L("Пока пусто. Запущенные команды появятся здесь.",
                    "Nothing here yet. Commands you run will appear here.",
                    "暂无内容。运行过的命令会显示在这里。"),
            css_classes=["dim"], vexpand=True)
        self.lb = make_card()
        self.lb.set_visible(False)
        scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_bottom=16,
                        margin_start=12, margin_end=12)
        inner.append(self.lb)
        scroll.set_child(Adw.Clamp(maximum_size=760, child=inner))
        clear = Gtk.Button(label=L("Очистить журнал", "Clear journal", "清空日志"),
                           css_classes=["ghost-btn"], halign=Gtk.Align.END,
                           margin_start=12, margin_end=12, margin_top=6)
        clear.connect("clicked", self.clear)
        self.append(Adw.Clamp(maximum_size=760, child=clear))
        self.append(self.empty)
        self.append(scroll)
        for e in self.entries:
            self._add_row(*e)
 
    def _add_row(self, ts, kind, cmd):
        self.empty.set_visible(False)
        self.lb.set_visible(True)
        where = (L("песочница", "sandbox", "沙盒") if kind == "sandbox"
                 else L("система", "system", "系统"))
        row = Gtk.ListBoxRow(activatable=False)
        h = Gtk.Box(spacing=10)
        h.append(Gtk.Label(label=ts, css_classes=["dim"]))
        h.append(Gtk.Label(label=where, css_classes=["keycap"]))
        h.append(Gtk.Label(label=cmd, xalign=0, hexpand=True, wrap=True, selectable=True, css_classes=["cmd"]))
        row.set_child(h)
        self.lb.prepend(row)
 
    def add(self, kind, cmd):
        ts = time.strftime("%H:%M:%S")
        self.entries.append((ts, kind, cmd))
        self._add_row(ts, kind, cmd)
 
    def clear(self, *_):
        self.entries.clear()
        while (r := self.lb.get_first_child()):
            self.lb.remove(r)
        self.lb.set_visible(False)
        self.empty.set_visible(True)
