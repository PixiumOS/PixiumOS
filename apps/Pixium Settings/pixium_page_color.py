"""Страница Color (colord)."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import shutil
from pathlib import Path
from gi.repository import GLib, Gtk
from pixium_constants import CD
from pixium_dbus import dbus, prop
from pixium_widgets import button, choice


# ── color management (colord) ────────────────────────────────────────
def p_color():
    cp, out = "/org/freedesktop/ColorManager", []
    for dev in dbus(CD, cp, CD, "GetDevices"):
        have = prop(CD, dev, CD + ".Device", "Profiles")
        every = dbus(CD, cp, CD, "GetProfiles")
        names = [prop(CD, p, CD + ".Profile", "Title") or Path(prop(CD, p, CD + ".Profile", "Filename")).name
                 for p in every]

        def use(p, dev=dev, have=have):
            if p not in have:
                dbus(CD, dev, CD + ".Device", "AddProfile", "(so)", "hard", p)
            dbus(CD, dev, CD + ".Device", "MakeProfileDefault", "(o)", p)

        out.append((prop(CD, dev, CD + ".Device", "Model") or "Device", [choice(
            "Color Profile", every, names, have[0] if have else None, use)]))

    def add(row):
        win = row.get_root()

        def done(dlg, res):
            try:
                src = dlg.open_finish(res).get_path()
            except GLib.Error:
                return
            icc = Path(GLib.get_user_data_dir()) / "icc"  # watched by gnome-settings-daemon
            icc.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, icc)
            GLib.timeout_add_seconds(1, lambda: win.show_panel(None, win.side.get_selected_row()) and False)

        Gtk.FileDialog().open(win, None, done)

    return out + [("Color Management", [button("Import Profile…", add)])]
