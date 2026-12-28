"""Страница Power и статистика экранного времени."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import datetime
import json
import re
import time
from pathlib import Path
from gi.repository import Adw, GLib, Gtk
from pixium_utils import read
from pixium_constants import D, PW
from pixium_backend import boot_spans, run
from pixium_widgets import choice, combo, switch


def p_power():
    groups = []
    cur = run("powerprofilesctl", "get")
    if cur:
        v = re.findall(r"^[* ] ([\w-]+):", run("powerprofilesctl", "list"), re.M)
        names = {"performance": "Performance", "balanced": "Balanced", "power-saver": "Power Saver"}
        groups.append(("Power Mode", [choice("Power Mode", v, [names.get(x, x) for x in v], cur,
                                             lambda x: run("powerprofilesctl", "set", x))]))
    return groups + [("Power Saving", [
        switch("Dim Screen", PW, "idle-dim"),
        combo("Screen Blank", D + "session", "idle-delay",
              {60: "1 minute", 300: "5 minutes", 600: "10 minutes", 900: "15 minutes", 0: "Never"}),
        combo("Automatic Suspend", PW, "sleep-inactive-ac-type", {"suspend": "On", "nothing": "Off"}),
        combo("Power Button Behavior", PW, "power-button-action",
              {"suspend": "Suspend", "interactive": "Power Off", "nothing": "Nothing"}),
        switch("Show Battery Percentage", D + "interface", "show-battery-percentage")])]


# ── screen time chart ────────────────────────────────────────────────
def screen_time():
    """Seconds per day: GNOME's own history (48+), otherwise boot sessions from the journal."""
    spans, start = [], None
    try:
        for e in json.loads(read(Path(GLib.get_user_data_dir()) / "gnome-shell/session-active-history.json")):
            if e["newState"] == 1:
                start = e["wallTimeSecs"]
            elif start:
                spans.append((start, e["wallTimeSecs"]))
                start = None
        if start:
            spans.append((start, time.time()))
    except ValueError:
        spans = boot_spans()
    today = datetime.date.today()
    out = []
    for back in range(6, -1, -1):
        day = today - datetime.timedelta(days=back)
        lo = time.mktime(day.timetuple())
        out.append((day, sum(max(0, min(b, lo + 86400) - max(a, lo)) for a, b in spans)))
    return out


def chart_row():
    box = Gtk.Box(spacing=10, homogeneous=True, margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
    data = screen_time()
    top = max([s for _d, s in data] + [3600])
    for day, secs in data:
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, valign=Gtk.Align.END)
        bar = Gtk.Box(css_classes=["acc"], halign=Gtk.Align.CENTER)
        bar.set_size_request(28, max(2, int(130 * secs / top)))
        for w in (Gtk.Label(label=f"{int(secs // 3600)}:{int(secs % 3600 // 60):02d}", css_classes=["caption"]),
                  bar, Gtk.Label(label=GLib.DateTime.new_local(day.year, day.month, day.day, 0, 0, 0).format("%a"))):
            col.append(w)
        box.append(col)
    return Adw.PreferencesRow(child=box, activatable=False)
