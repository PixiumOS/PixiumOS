"""Страница «Горячие клавиши»: анализ системы в фоне, отрисовка секций и поиск."""
import threading

from easyhelper_gi import GLib, Gtk
from easyhelper_i18n import L
from easyhelper_shortcuts_core import analyze_shortcuts, terminal_sections
from easyhelper_shortcuts_utils import pretty_accel
from easyhelper_ui_widgets import keycaps_box, make_section, page_scaffold


class ShortcutsPage(Gtk.Box):
    def __init__(self, on_done=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.on_done = on_done
        self.add_css_class("opaque-bg")
        outer, self.search, self.status, self.content = page_scaffold(
            L("Поиск: действие или клавиша…", "Search: action or key…", "搜索：操作或按键…"))
        outer.set_vexpand(True)
        self.append(outer)
        self.sections = []
        self.search.connect("search-changed", self.on_search)
        self.status.set_text(L("🔍 Анализирую настройки GNOME…", "🔍 Analyzing GNOME settings…",
                               "🔍 正在分析 GNOME 设置…"))
        threading.Thread(target=self._work, daemon=True).start()

    def _work(self):
        """Фоновый поток: читает настройки системы, результат отдаёт в UI-поток."""
        try:
            res = analyze_shortcuts()
        except Exception as e:  # noqa
            res = (terminal_sections()[:1], {"schemas": 0, "count": 0, "gsettings": False})
            print("analyze error:", e)
        GLib.idle_add(self._render, *res)

    def _render(self, sections, stats):
        if stats["gsettings"] and stats["count"]:
            self.status.set_text(L(
                "✔ Найдено комбинаций: {count} · схем GNOME: {schemas}. "
                "Источники: dconf/gsettings, /usr/share/glib-2.0/schemas, gnome-control-center.",
                "✔ Shortcuts found: {count} · GNOME schemas: {schemas}. "
                "Sources: dconf/gsettings, /usr/share/glib-2.0/schemas, gnome-control-center.",
                "✔ 共找到 {count} 个快捷键 · GNOME 方案：{schemas} 个。"
                "来源：dconf/gsettings、/usr/share/glib-2.0/schemas、gnome-control-center。"
            ).format(count=stats["count"], schemas=stats["schemas"]))
            self.status.add_css_class("ok")
        else:
            self.status.set_text(L(
                "⚠ GNOME/gsettings не найден — показаны только универсальные комбинации.",
                "⚠ GNOME/gsettings not found — only universal shortcuts are shown.",
                "⚠ 未找到 GNOME/gsettings —— 仅显示通用快捷键。"))
            self.status.add_css_class("warn")
        for title, items in sections:
            box, lb = make_section(title)
            rows = []
            for desc, sub, accels in items:
                row = Gtk.ListBoxRow(activatable=False)
                h = Gtk.Box(spacing=12)
                left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True, valign=Gtk.Align.CENTER)
                left.append(Gtk.Label(label=desc, xalign=0, wrap=True))
                if sub:
                    left.append(Gtk.Label(label=sub, xalign=0, wrap=True, css_classes=["dim"]))
                right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, valign=Gtk.Align.CENTER,
                                halign=Gtk.Align.END)
                for a in accels:
                    right.append(keycaps_box(a))
                h.append(left)
                h.append(right)
                row.set_child(h)
                lb.append(row)
                text = (desc + " " + sub + " " + " ".join(" ".join(pretty_accel(a)) for a in accels)).lower()
                rows.append((row, text))
            self.content.append(box)
            self.sections.append((box, rows))
        if self.on_done:
            try:
                self.on_done()
            except Exception as e:  # noqa
                print("on_done error:", e)
        return False

    def on_search(self, entry):
        """Фильтрует строки по тексту; пустые секции скрываются целиком."""
        q = entry.get_text().strip().lower()
        for box, rows in self.sections:
            any_vis = False
            for row, text in rows:
                vis = q in text
                row.set_visible(vis)
                any_vis |= vis
            box.set_visible(any_vis)
