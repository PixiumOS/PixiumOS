"""EasyHelper: страница справочника команд."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
from gi.repository import Gtk
from pixium_eh_i18n import L, T, tr_cmd, tr_desc
from pixium_eh_data import COMMANDS
from pixium_eh_widgets import make_section, page_scaffold
from pixium_eh_commands_data import IMPORTANT_CMDS, IMPORTANT_DETAILS, IMPORTANT_TITLE, PIXIUM_DESC


# Справочник команд с поиском и запуском.
class CommandsPage(Gtk.Box):
    def __init__(self, on_run):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.add_css_class("opaque-bg"); self.add_css_class("easyhelper-view")
        outer, self.search, status, self.content = page_scaffold(
            L("Поиск команды или описания…", "Search command or description…", "搜索命令或描述…"))
        status.set_text(L(
            "Нажмите «Выполнить» — вы сможете отредактировать команду и выбрать: система или песочница.",
            "Press “Run” — you can edit the command and choose: system or sandbox.",
            "点击“执行”——你可以先编辑命令，再选择在系统还是沙盒中运行。"))
        outer.set_vexpand(True)
        self.append(outer)
        self.sections = []
        known = {c[1]: (c[2], c[3]) for c in COMMANDS}
        known["pixium upgrader"] = (PIXIUM_DESC, False)
        cats = {IMPORTANT_TITLE: [(c, *known[c]) for c in IMPORTANT_CMDS]}
        for cat, cmd, desc, danger in COMMANDS:
            if cmd not in IMPORTANT_CMDS:
                cats.setdefault(cat, []).append((cmd, desc, danger))
        for cat, items in cats.items():
            box, lb = make_section(L("САМЫЕ ВАЖНЫЕ КОМАНДЫ", "MOST IMPORTANT COMMANDS", "最重要的命令")
                                   if cat == IMPORTANT_TITLE else T(cat))
            important = cat == IMPORTANT_TITLE
            if important:
                box.add_css_class("important")
                box.get_first_child().add_css_class("important-title")
            rows = []
            for cmd, desc, danger in items:
                tcmd = tr_cmd(cmd)
                tdesc = tr_desc(cmd, desc)
                row = Gtk.ListBoxRow(activatable=False)
                h = Gtk.Box(spacing=12)
                left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3, hexpand=True)
                left.append(Gtk.Label(label=tcmd, xalign=0, wrap=True, selectable=True, css_classes=["cmd"]))
                left.append(Gtk.Label(label=tdesc, xalign=0, wrap=True, css_classes=["dim"]))
                detail = L(*IMPORTANT_DETAILS[cmd]) if important else ""
                if detail:
                    left.append(Gtk.Label(label=detail, xalign=0, wrap=True, css_classes=["important-detail"]))
                btn = Gtk.Button(label=L("▶ Выполнить", "▶ Run", "▶ 执行"), valign=Gtk.Align.CENTER,
                                 css_classes=["accent-btn"])
                btn.connect("clicked", lambda _b, c=tcmd, d=tdesc, dg=danger: on_run(c, d, dg))
                h.append(left)
                h.append(btn)
                row.set_child(h)
                lb.append(row)
                rows.append((row, (tcmd + " " + tdesc + " " + detail).lower()))
            self.content.append(box)
            self.sections.append((box, rows))
        self.search.connect("search-changed", self.on_search)
 
    def on_search(self, entry):
        q = entry.get_text().strip().lower()
        for box, rows in self.sections:
            any_vis = False
            for row, text in rows:
                vis = q in text
                row.set_visible(vis)
                any_vis |= vis
            box.set_visible(any_vis)
