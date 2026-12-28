"""EasyHelper: диалог запуска команды и окно системного терминала."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import re
from gi.repository import GLib, Gdk, Gtk
from pixium_bootstrap import Vte
from pixium_eh_i18n import L
from pixium_eh_terminal import spawn, style_terminal


# ════════════════════════════════════════════════════════════════════
#  ДИАЛОГ «ВЫПОЛНИТЬ» и СИСТЕМНЫЙ ЗАПУСК
# ════════════════════════════════════════════════════════════════════
class RunDialog(Gtk.Window):
    def __init__(self, parent, cmd, desc, danger, on_choice):
        super().__init__(transient_for=parent, modal=True,
                         title=L("Выполнить команду", "Run command", "执行命令"),
                         default_width=560, resizable=False)
        self.add_css_class("opaque-bg"); self.add_css_class("easyhelper-view")        # диалог — непрозрачный
        self.on_choice = on_choice
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=20, margin_bottom=20,
                      margin_start=22, margin_end=22)
        box.append(Gtk.Label(label=L("Где выполнить команду?", "Where to run the command?", "在哪里执行该命令？"),
                             xalign=0, css_classes=["section-title"]))
        box.append(Gtk.Label(label=desc, xalign=0, wrap=True, css_classes=["dim"]))
        self.entry = Gtk.Entry(text=cmd, css_classes=["cmd-entry"])
        self.entry.connect("activate", lambda *_: self.choose("sandbox"))
        box.append(self.entry)
        self.msg = Gtk.Label(xalign=0, wrap=True)
        if "<" in cmd:
            self.msg.set_text(L("✏ Замените части в <угловых скобках> на своё значение.",
                                "✏ Replace the parts in <angle brackets> with your own value.",
                                "✏ 请将 <尖括号> 中的部分替换为你自己的值。"))
            self.msg.add_css_class("dim")
        box.append(self.msg)
        if danger:
            box.append(Gtk.Label(
                label=L("⚠ Опасная команда! В системе она может безвозвратно удалить данные "
                        "или выключить компьютер. Для проб лучше песочница.",
                        "⚠ Dangerous command! On the real system it can irreversibly delete data "
                        "or shut the computer down. For experiments, use the sandbox.",
                        "⚠ 危险命令！在真实系统中它可能永久删除数据或关闭计算机。试验时建议使用沙盒。"),
                xalign=0, wrap=True, css_classes=["warn"]))
        btns = Gtk.Box(spacing=8, halign=Gtk.Align.END, margin_top=6)
        cancel = Gtk.Button(label=L("Отмена", "Cancel", "取消"), css_classes=["ghost-btn"])
        cancel.connect("clicked", lambda *_: self.close())
        sb = Gtk.Button(label=L("🧪 В песочнице", "🧪 In sandbox", "🧪 在沙盒中"), css_classes=["accent-btn"])
        sb.connect("clicked", lambda *_: self.choose("sandbox"))
        sy = Gtk.Button(label=L("🖥 В системе", "🖥 On system", "🖥 在系统中"),
                        css_classes=["danger-btn" if danger else "ghost-btn"])
        sy.connect("clicked", lambda *_: self.choose("system"))
        for b in (cancel, sy, sb):
            btns.append(b)
        box.append(btns)
        self.set_child(box)
        ctl = Gtk.EventControllerKey()
        ctl.connect("key-pressed", lambda _c, kv, *_: (self.close(), True)[1] if kv == Gdk.KEY_Escape else False)
        self.add_controller(ctl)
 
    def choose(self, target):
        cmd = self.entry.get_text().strip()
        if not cmd:
            return
        if re.search(r"<[^<>]+>", cmd):
            self.msg.set_text(L("⚠ Сначала замените <поля в скобках> на реальные значения.",
                                "⚠ First replace the <bracketed fields> with real values.",
                                "⚠ 请先将 <括号中的字段> 替换为实际值。"))
            self.msg.remove_css_class("dim")
            self.msg.add_css_class("warn")
            return
        self.close()
        self.on_choice(target, cmd)


class SystemRunWindow(Gtk.Window):
    """Окно с обычным терминалом — тоже полупрозрачное."""
 
    def __init__(self, parent, cmd):
        super().__init__(transient_for=parent,
                         title=L("Система — {cmd}", "System — {cmd}", "系统 — {cmd}").format(cmd=cmd),
                         default_width=840, default_height=460)
        self.add_css_class("easyhelper-view")
        t = Vte.Terminal()
        style_terminal(t)
        t.connect("child-exited", lambda *_: self.close())
        sw = Gtk.ScrolledWindow()
        sw.set_child(t)
        self.set_child(sw)
        script = ('eval "$1"; rc=$?; echo; echo "${2}${rc}${3}"; '
                  'read -rsn1 -p "$4"')
        done_a = L("── Завершено (код ", "── Finished (exit code ", "── 已完成（退出码 ")
        done_b = L(") ──", ") ──", "）──")
        press = L("Нажмите любую клавишу, чтобы закрыть…", "Press any key to close…", "按任意键关闭…")
        spawn(t, ["bash", "-c", script, "easyhelper", cmd, done_a, done_b, press], cwd=GLib.get_home_dir())
