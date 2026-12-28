#!/usr/bin/env python3
"""Pixium Settings: a lightweight GTK4 settings app for PixiumOSGNOME."""
import grp, signal, zoneinfo, ctypes, datetime, html, http.server, io, math, secrets, socket, sys, time, urllib.parse
import cairo, getpass, gettext, json, locale, os, platform, pwd, re, shutil, subprocess, threading
from pathlib import Path
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
import os
os.environ.pop("GTK_THEME", None)  # a forced theme would block dark mode


def leave_root():
    """Under sudo, desktop settings are unreachable: continue as the user who ran sudo."""
    import pwd
    from pathlib import Path
    uid = int(os.environ.get("SUDO_UID") or os.environ.get("PKEXEC_UID") or 0)
    if os.geteuid() != 0 or not uid:
        return
    u, run_dir = pwd.getpwuid(uid), f"/run/user/{uid}"
    # earlier sudo runs may have left root-owned files in the user's home
    for name in (".cache/pixium-settings", ".cache/dconf", ".config/dconf", ".config/pixium-settings.json"):
        top = Path(u.pw_dir) / name
        if top.exists() and top.resolve() == top:
            for item in (top, *top.rglob("*")):
                os.lchown(item, uid, u.pw_gid)
    os.initgroups(u.pw_name, u.pw_gid)
    os.setgid(u.pw_gid)
    os.setuid(uid)
    os.environ.update(HOME=u.pw_dir, USER=u.pw_name, LOGNAME=u.pw_name, XDG_RUNTIME_DIR=run_dir,
                      DBUS_SESSION_BUS_ADDRESS=f"unix:path={run_dir}/bus")
    for key in ("XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
        os.environ.pop(key, None)
    os.environ.setdefault("XDG_CURRENT_DESKTOP", "GNOME")
    if os.path.exists(run_dir + "/wayland-0"):
        os.environ.setdefault("WAYLAND_DISPLAY", "wayland-0")


leave_root()
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, Adw, Gdk, Gio, GLib, Gtk


import ast, glob, hashlib
import xml.etree.ElementTree as ET
from string import Template
try:
    gi.require_version("Vte", "3.91")
    from gi.repository import Pango, Vte
except (ValueError, ImportError):
    from gi.repository import Pango
    Vte = None
try:
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import PangoCairo
except (ValueError, ImportError):
    PangoCairo = None

CONF = Path(GLib.get_user_config_dir()) / "pixium-settings.json"
LANGS = {"ru": "Русский", "uk": "Українська", "en": "English", "fr": "Français", "es": "Español",
         "pt": "Português", "de": "Deutsch", "fi": "Suomi", "id": "Bahasa Indonesia", "zh_CN": "简体中文",
         "hi": "हिन्दी", "ko": "한국어", "tr": "Türkçe", "ja": "日本語"}
CATALOG = {}
CUR = "en"


def load_lang():
    try:
        return json.loads(CONF.read_text())["lang"]
    except Exception:
        env = os.environ.get("LANG", "en").split(".")[0]
        return env if env in LANGS else env.split("_")[0]


def set_lang(code):
    """Use GNOME's own translation catalogs, ignoring mnemonic underscores."""
    global CUR
    CUR = code
    os.environ["LANGUAGE"] = code
    CATALOG.clear()
    if code == "en":
        return
    for dom in ("gtk40", "gnome-shell", "gsettings-desktop-schemas", "gnome-control-center-2.0"):
        for base in ("/usr/share/locale", "/usr/share/locale-langpack"):
            try:
                cat = gettext.translation(dom, base, [code])._catalog
            except OSError:
                continue
            for k, v in cat.items():
                if isinstance(k, str) and v:
                    CATALOG[k.split("\x04")[-1].replace("_", "")] = v.replace("_", "")


def _(text):
    return OFFLINE.get(CUR, {}).get(text) or CATALOG.get(text, text)


def run(*cmd):
    """Command-style requests, answered by libraries and system services."""
    try:
        return pulse(cmd[1:]) if cmd[0] == "pactl" else native(cmd)
    except Exception:
        return ""


def read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ""


def settings(schema, key):
    s = Gio.SettingsSchemaSource.get_default().lookup(schema, True)
    return Gio.Settings.new(schema) if s and s.has_key(key) else None


# ── rows ─────────────────────────────────────────────────────────────
def info(title, value):
    r = Adw.ActionRow(title=_(title), use_markup=False)
    r.add_suffix(Gtk.Label(label=str(value or _("Unknown")), wrap=True, selectable=True,
                           xalign=1, max_width_chars=34))
    return r


def name_row(title, subtitle=""):
    return Adw.ActionRow(title=title, subtitle=subtitle, use_markup=False)


def switch(title, schema, key, invert=False):
    s = settings(schema, key)
    if not s:
        return None
    r = Adw.SwitchRow(title=_(title), active=s.get_boolean(key) != invert)
    r.connect("notify::active", lambda w, p: s.set_boolean(key, w.get_active() != invert))
    return r


def choice(title, values, labels, current, apply):
    values, labels = list(values), list(labels)
    if current not in values and current not in (None, ""):
        values, labels = [current] + values, [str(current)] + labels
    r = Adw.ComboRow(title=_(title), model=Gtk.StringList.new([_(x) for x in labels]))
    if current in values:
        r.set_selected(values.index(current))
    r.connect("notify::selected", lambda w, p: apply(values[w.get_selected()]))
    return r


def combo(title, schema, key, options):
    s = settings(schema, key)
    if not s:
        return None
    var = s.get_value(key)
    values, labels = list(options), list(options.values())
    if var.unpack() not in values:
        values.append(var.unpack())
        labels.append(str(var.unpack()))
    return choice(title, values, labels, var.unpack(),
                  lambda v: s.set_value(key, GLib.Variant(var.get_type_string(), v)))


def scale_row(title, value, lo, hi, apply):
    r = Adw.ActionRow(title=_(title))
    w = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, (hi - lo) / 100)
    w.set_value(value)
    w.set_size_request(220, -1)
    w.connect("value-changed", lambda x: apply(x.get_value()))
    r.add_suffix(w)
    return r


def scale(title, schema, key, lo, hi):
    s = settings(schema, key)
    return s and scale_row(title, s.get_double(key), lo, hi, lambda v: s.set_double(key, v))




# ── panels: each returns [(group title, [rows])] ─────────────────────
D = "org.gnome.desktop."
PW = "org.gnome.settings-daemon.plugins.power"








def p_sound():
    groups = []
    for title, kind, key in (("Output", "sink", "SINK"), ("Input", "source", "SOURCE")):
        vol = re.search(r"(\d+)%", run("pactl", f"get-{kind}-volume", f"@DEFAULT_{key}@"))
        if not vol:
            continue
        devs = [x.split("\t")[1] for x in run("pactl", "list", "short", kind + "s").splitlines()]
        groups.append((title, [
            choice(title + " Device", devs, devs, run("pactl", f"get-default-{kind}"),
                   lambda v, k=kind: run("pactl", f"set-default-{k}", v)),
            scale_row(title + " Volume", int(vol[1]), 0, 100,
                      lambda v, k=kind, n=key: set_volume(k, n, v))]))
    if groups:
        groups[0][1].extend([button("Test Left Speaker", lambda r: speaker(1)),
                             button("Test Right Speaker", lambda r: speaker(2))])
    s = D + "sound"
    return groups + [("Sounds", [switch("System Sounds", s, "event-sounds"),
                                 switch("Over-Amplification", s, "allow-volume-above-100-percent")])]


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


def p_multitasking():
    m = "org.gnome.mutter"
    return [("General", [switch("Hot Corner", D + "interface", "enable-hot-corners"),
                         switch("Active Screen Edges", m, "edge-tiling")]),
            ("Workspaces", [art_row(m, "dynamic-workspaces", [(True, "Dynamic workspaces", DYNAMIC),
                                                              (False, "Fixed number of workspaces", FIXED)]),
                            combo("Number of Workspaces", D + "wm.preferences", "num-workspaces",
                                  {n: str(n) for n in range(1, 11)}),
                            switch("Workspaces on primary display only", m, "workspaces-only-on-primary")]),
            ("App Switching", [switch("Include apps from the current workspace only",
                                      "org.gnome.shell.app-switcher", "current-workspace-only")])]


def p_appearance():
    i, b = D + "interface", D + "background"
    rows = [art_row(i, "color-scheme", [("default", "Default", window_art("light")),
                                       ("prefer-dark", "Dark", window_art("dark"))]),
            accent_row()]
    s = settings(b, "picture-uri")
    if s:
        rows.append(button("Add Picture…", add_picture))
    return [("Appearance", rows)]


def installed_apps():
    rows = []
    for a in sorted(Gio.AppInfo.get_all(), key=lambda a: a.get_display_name().lower()):
        if a.should_show():
            r = name_row(a.get_display_name(), a.get_description() or "")
            r.add_prefix(Gtk.Image(gicon=a.get_icon(), pixel_size=32))
            r.set_activatable(True)
            r.connect("activated", lambda w, a=a: app_page(w, a))
            rows.append(r)
    find = Gtk.SearchEntry(placeholder_text=_("Search"))
    apps = list(rows)
    find.connect("search-changed", lambda w: [r.set_visible(w.get_text().lower() in r.get_title().lower())
                                              for r in apps])
    return [("Apps", [Adw.PreferencesRow(child=find, activatable=False)] + rows)]


def base_notifications():
    n = D + "notifications"
    return [("Notifications", [switch("Do Not Disturb", n, "show-banners", True),
                               switch("Lock Screen Notifications", n, "show-in-lock-screen")])]


def p_search():
    s = D + "search-providers"
    return [("Search", [switch("App Search", s, "disable-external", True)])]




def p_sharing():
    return [("Sharing", [info("Device Name", platform.node())])]


def p_wellbeing():
    s = "org.gnome.desktop.screen-time-limits"
    return [("Screen Limits", [switch("Screen Time Limit", s, "daily-limit-enabled")]),
            ("Break Reminders", [info("Uptime", "%d:%02d" % divmod(int(float(read("/proc/uptime").split()[0])) // 60, 60))])]


def p_mouse():
    m, t = D + "peripherals.mouse", D + "peripherals.touchpad"
    return [("Mouse", [art_row(m, "left-handed", [(False, "Left", LEFT_BUTTON), (True, "Right", RIGHT_BUTTON)]),
                       scale("Pointer Speed", m, "speed", -1, 1),
                       art_row(m, "natural-scroll", [(False, "Traditional", SCROLL_UP), (True, "Natural", SCROLL_DOWN)])]),
            ("Touchpad", [switch("Tap to Click", t, "tap-to-click"),
                          switch("Natural Scrolling", t, "natural-scroll"),
                          scale("Pointer Speed", t, "speed", -1, 1)])]


def p_keyboard():
    s = settings(D + "input-sources", "sources")
    src = [source_row(s, kind, code) for kind, code in s.get_value("sources").unpack()] if s else []
    k = D + "peripherals.keyboard"
    return [("Input Sources", src + [button("Add Input Source…", add_source)]),
            ("Typing", [switch("Repeat Keys", k, "repeat"),
                        switch("Per-Window Input Sources", D + "input-sources", "per-window")])]




def p_access():
    i, a = D + "interface", D + "a11y."
    ap = D + "a11y.applications"
    return [("Seeing", [switch("High Contrast", a + "interface", "high-contrast"),
                        combo("Large Text", i, "text-scaling-factor", {1.0: "Off", 1.25: "On"}),
                        switch("Enable Animations", i, "enable-animations"),
                        switch("Screen Reader", ap, "screen-reader-enabled")]),
            ("Typing", [switch("Screen Keyboard", ap, "screen-keyboard-enabled"),
                        switch("Sticky Keys", a + "keyboard", "stickykeys-enable"),
                        switch("Slow Keys", a + "keyboard", "slowkeys-enable")]),
            ("Zoom", [switch("Zoom", ap, "screen-magnifier-enabled")])]


def p_privacy():
    p = D + "privacy"
    return [("Screen Lock", [switch("Automatic Screen Lock", D + "screensaver", "lock-enabled")]),
            ("Location", [switch("Location Services", "org.gnome.system.location", "enabled")]),
            ("File History & Trash", [switch("File History", p, "remember-recent-files"),
                                      switch("Automatically Empty Trash", p, "remove-old-trash-files"),
                                      switch("Automatically Delete Temporary Files", p, "remove-old-temp-files")]),
            ("Devices", [switch("Camera", p, "disable-camera", True),
                         switch("Microphone", p, "disable-microphone", True)])]


def about_rows():
    os_info = dict(re.findall(r'^(\w+)="?(.*?)"?$', read("/etc/os-release"), re.M))
    cpu = re.search(r"model name\s*:\s*(.+)", read("/proc/cpuinfo"))
    mem = re.search(r"MemTotal:\s*(\d+)", read("/proc/meminfo"))
    disks = sum(int(read(b / "size") or 0) * 512 for b in Path("/sys/block").iterdir()
                if (b / "device").exists() and read(b / "removable") != "1")
    gpu = gpus()
    dmi = "/sys/class/dmi/id/"
    return [button("Device Name", rename_device, platform.node()),
            info("Operating System", os_info.get("PRETTY_NAME")),
            info("Hardware Model", f"{read(dmi + 'sys_vendor')} {read(dmi + 'product_name')}".strip()),
            info("Processor", cpu and cpu[1]),
            info("Memory", mem and f"{int(mem[1]) / 1048576:.1f} GiB"),
            info("Graphics", ", ".join(gpu)),
            info("Disk Capacity", disks and f"{disks / 1e9:.1f} GB"),
            info("OS Type", platform.architecture()[0]),
            info("GNOME Version", run("gnome-shell", "--version").replace("GNOME Shell ", "")),
            info("Windowing System", os.environ.get("XDG_SESSION_TYPE", "").title()),
            info("Kernel Version", f"{platform.system()} {platform.release()}")]


def p_system():
    tz = timezone()
    i = D + "interface"
    return [("Region & Language", region_rows()),
            ("Date & Time", [
                             combo("Time Format", i, "clock-format", {"24h": "24-hour", "12h": "AM / PM"}),
                             switch("Week Day", i, "clock-show-weekday"),
                             switch("Seconds", i, "clock-show-seconds")]),
            ("Remote Desktop", remote_rows()),
            ("Secure Shell", [ssh_row()]),
            ("About", about_rows())]


# ── built-in offline translations (same reg_rows tables as EasyHelper) ─
LANG_ORDER = ("ru", "uk", "fr", "es", "pt", "de", "fi", "id", "zh_CN", "hi", "ko", "tr", "ja")
OFFLINE = {c: {} for c in LANG_ORDER}


def reg_rows(rows):
    for line in rows.strip().splitlines():
        r = line.split("|")
        if len(r) != 1 + len(LANG_ORDER):
            print("offline row skipped:", r[0])
            continue
        for code, tr in zip(LANG_ORDER, r[1:]):
            OFFLINE[code][r[0]] = tr


# ── dialogs and background jobs ──────────────────────────────────────
def message(win, text):
    d = Adw.MessageDialog(transient_for=win, body=text)
    d.add_response("ok", _("OK"))
    d.present()


def button(title, click, subtitle=""):
    r = Adw.ActionRow(title=_(title), subtitle=subtitle, activatable=True, use_markup=False)
    r.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
    r.connect("activated", click)
    return r


def form(win, title, fields, done, remove=None):
    d = Adw.MessageDialog(transient_for=win, heading=_(title))
    box = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
    rows = []
    for label, value in fields:
        if isinstance(value, bool):
            r = Adw.SwitchRow(title=_(label), active=value)
        else:
            r = (Adw.PasswordEntryRow if label == "Password" else Adw.EntryRow)(title=_(label))
            r.set_text(value)
        box.append(r)
        rows.append(r)
    if rows:
        d.set_extra_child(box)
    if remove:
        d.add_response("rm", _("Remove"))
        d.set_response_appearance("rm", Adw.ResponseAppearance.DESTRUCTIVE)
    d.add_response("no", _("Cancel"))
    d.add_response("ok", _("OK"))
    d.connect("response", lambda w, res: res == "rm" and remove() or res == "ok" and done(
        *[r.get_active() if isinstance(r, Adw.SwitchRow) else r.get_text() for r in rows]))
    d.present()




# ── Wi-Fi ────────────────────────────────────────────────────────────




# ── Displays (Mutter DBus, the interface GNOME Settings uses) ────────
def mutter(method, args=None):
    name = "org.gnome.Mutter.DisplayConfig"
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    return bus.call_sync(name, "/org/gnome/Mutter/DisplayConfig", name, method, args, None, 0, 10000, None)


def apply_display(connector, mode_id=None, scale=None):
    serial, mons, logical, props = mutter("GetCurrentState").unpack()
    modes = {m[0][0]: m[1] for m in mons}
    chosen = {c: next((x for x in ms if x[6].get("is-current")), ms[0]) for c, ms in modes.items()}
    if mode_id:
        chosen[connector] = next(x for x in modes[connector] if x[0] == mode_id)
    out, x = [], 0
    for _lx, _ly, s, transform, primary, members, _p in sorted(logical, key=lambda v: (v[0], v[1])):
        names = [m[0] for m in members]
        mode = chosen[names[0]]
        if connector in names:
            mode = chosen[connector]
            s = min(mode[5], key=lambda v: abs(v - (scale or s)))
        out.append((x, 0, s, transform, primary, [(n, chosen[n][0], {}) for n in names]))
        width = mode[2] if transform % 2 else mode[1]
        x += width if props.get("layout-mode") == 2 else round(width / s)
    # method 2 = persistent: GNOME Shell asks to keep the change and reverts on timeout
    mutter("ApplyMonitorsConfig", GLib.Variant("(uua(iiduba(ssa{sv}))a{sv})", (serial, 2, out, {})))


def p_displays():
    _serial, mons, logical, _props = mutter("GetCurrentState").unpack()
    groups = []
    for ident, modes, _p in mons:
        conn = ident[0]
        cur = next((m for m in modes if m[6].get("is-current")), None)
        if not cur:
            continue
        now = next(v[2] for v in logical if any(m[0] == conn for m in v[5]))
        groups.append((conn, [
            choice("Resolution", [m[0] for m in modes], [f"{m[1]} × {m[2]}, {m[3]:.2f} Hz" for m in modes],
                   cur[0], lambda v, c=conn: apply_display(c, mode_id=v)),
            choice("Scale", cur[5], [f"{round(v * 100)} %" for v in cur[5]], now,
                   lambda v, c=conn: apply_display(c, scale=v))]))
    night = switch("Night Light", "org.gnome.settings-daemon.plugins.color", "night-light-enabled")
    return groups + [("Night Light", [night])]


# ── accounts, users, printers, input sources ─────────────────────────
def user_path(uid):
    return dbus(ACC, AP, ACC, "FindUserById", "(x)", uid)


def user_prop(path, key, default=None):
    try:
        return prop(ACC, path, ACC + ".User", key)
    except GLib.Error:
        return default


def avatar_widget(icon_file, size=48):
    if icon_file and os.path.isfile(icon_file):
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file(icon_file).apply_embedded_orientation()
            iw, ih = pb.get_width(), pb.get_height()
            s = size / min(iw, ih)
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
            cr = cairo.Context(surf)
            cr.arc(size / 2, size / 2, size / 2, 0, 2 * math.pi)
            cr.clip()
            cr.translate((size - iw * s) / 2, (size - ih * s) / 2)
            cr.scale(s, s)
            Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
            cr.paint()
            surf.flush()
            tex = Gdk.MemoryTexture.new(size, size, Gdk.MemoryFormat.B8G8R8A8_PREMULTIPLIED,
                                        GLib.Bytes.new(bytes(surf.get_data())), surf.get_stride())
            img = Gtk.Image.new_from_paintable(tex)
            img.set_pixel_size(size)
            return img
        except GLib.Error:
            pass
    return Gtk.Image(icon_name="avatar-default-symbolic", pixel_size=size)


def crop_avatar_dialog(win, src, path):
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file(src).apply_embedded_orientation()
    except GLib.Error as e:
        return message(win, e.message)
    iw, ih = pb.get_width(), pb.get_height()
    VIEW, R = 280, 116
    cx = cy = VIEW / 2
    base = (2 * R) / min(iw, ih)
    st = {"zoom": 1.0, "ox": 0.0, "oy": 0.0, "dx": 0.0, "dy": 0.0}

    def clamp():
        s = base * st["zoom"]
        mx, my = iw * s / 2, ih * s / 2
        st["ox"] = max(-mx, min(mx, st["ox"]))
        st["oy"] = max(-my, min(my, st["oy"]))

    def draw(_a, cr, w, h):
        clamp()
        s = base * st["zoom"]
        cr.set_source_rgb(0.08, 0.06, 0.12)
        cr.paint()
        cr.save()
        cr.translate(cx + st["ox"] - iw * s / 2, cy + st["oy"] - ih * s / 2)
        cr.scale(s, s)
        Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
        cr.paint()
        cr.restore()
        cr.set_source_rgba(0, 0, 0, 0.58)
        cr.rectangle(0, 0, w, h)
        cr.arc(cx, cy, R, 0, 2 * math.pi)
        cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        cr.fill()
        cr.set_source_rgba(1, 1, 1, 0.9)
        cr.set_line_width(2)
        cr.arc(cx, cy, R, 0, 2 * math.pi)
        cr.stroke()

    area = Gtk.DrawingArea(content_width=VIEW, content_height=VIEW, halign=Gtk.Align.CENTER)
    area.set_draw_func(draw)
    drag = Gtk.GestureDrag()
    drag.connect("drag-begin", lambda _g, _x, _y: st.update(dx=st["ox"], dy=st["oy"]))
    drag.connect("drag-update", lambda _g, x, y: (st.update(ox=st["dx"] + x, oy=st["dy"] + y), area.queue_draw()))
    area.add_controller(drag)

    def nudge(dx, dy):
        st["ox"] += dx
        st["oy"] += dy
        area.queue_draw()

    pan_row = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER)
    for label, dx, dy in (("←", 12, 0), ("↑", 0, 12), ("↓", 0, -12), ("→", -12, 0)):
        b = Gtk.Button(label=label)
        b.connect("clicked", lambda _b, x=dx, y=dy: nudge(x, y))
        pan_row.append(b)
    reset_b = Gtk.Button(label="⌖")
    reset_b.connect("clicked", lambda _b: (st.update(ox=0.0, oy=0.0), area.queue_draw()))
    pan_row.append(reset_b)

    slider = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1.0, 4.0, 0.05)
    slider.set_value(1.0)
    slider.set_draw_value(False)
    slider.connect("value-changed", lambda w: (st.update(zoom=w.get_value()), area.queue_draw()))

    scroll = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.VERTICAL)
    scroll.connect("scroll", lambda _c, _dx, dy: slider.set_value(slider.get_value() - dy * 0.15) or True)
    area.add_controller(scroll)

    zoom_row = Gtk.Box(spacing=8)
    zoom_row.append(Gtk.Label(label=_("Zoom")))
    slider.set_hexpand(True)
    zoom_row.append(slider)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    box.append(area)
    box.append(pan_row)
    box.append(zoom_row)

    def save():
        clamp()
        s = base * st["zoom"]
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 512, 512)
        cr = cairo.Context(surf)
        cr.scale(512 / (2 * R), 512 / (2 * R))
        cr.translate(-(cx - R), -(cy - R))
        cr.translate(cx + st["ox"] - iw * s / 2, cy + st["oy"] - ih * s / 2)
        cr.scale(s, s)
        Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
        cr.paint()
        cache = Path(GLib.get_user_cache_dir()) / "pixium-settings"
        cache.mkdir(parents=True, exist_ok=True)
        out = cache / "avatar-upload.png"
        surf.write_to_png(str(out))
        task(win, lambda: dbus(ACC, path, ACC + ".User", "SetIconFile", "(s)", str(out)) and None)

    d = Adw.MessageDialog(transient_for=win, heading=_("Crop Avatar"))
    keys = Gtk.EventControllerKey()
    arrows = {Gdk.KEY_Left: (12, 0), Gdk.KEY_Right: (-12, 0), Gdk.KEY_Up: (0, 12), Gdk.KEY_Down: (0, -12)}
    keys.connect("key-pressed", lambda _c, kv, _kc, _s: kv in arrows and (nudge(*arrows[kv]) or True))
    d.add_controller(keys)
    d.set_extra_child(box)
    d.add_response("no", _("Cancel"))
    d.add_response("ok", _("OK"))
    d.connect("response", lambda _w, res: res == "ok" and save())
    d.present()


def pick_avatar(win, path):
    dlg = Gtk.FileDialog()
    flt = Gtk.FileFilter()
    flt.set_name(_("Images"))
    flt.add_mime_type("image/*")
    dlg.set_default_filter(flt)

    def done(d, res):
        try:
            src = d.open_finish(res).get_path()
        except GLib.Error:
            return
        if src:
            crop_avatar_dialog(win, src, path)

    dlg.open(win, None, done)


def change_fullname(win, path, current):
    form(win, "Full Name", [("Full Name", current)],
         lambda full: task(win, lambda: dbus(ACC, path, ACC + ".User", "SetRealName", "(s)", full) and None))


def change_username(win, path, current):
    def done(name):
        if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", name):
            return message(win, _("Username") + ": a-z 0-9 _ -")
        if name != current:
            task(win, lambda: dbus(ACC, path, ACC + ".User", "SetUserName", "(s)", name) and None)

    form(win, "Username", [("Username", current)], done)


def change_password(win, path):
    form(win, "Set Password…", [("Password", "")],
         lambda pw: pw and task(win, lambda: dbus(ACC, path, ACC + ".User", "SetPassword", "(ss)", hashed(pw), "") and None))


def p_accounts():
    uid = os.getuid()
    u = pwd.getpwuid(uid)
    path = user_path(uid)
    full = user_prop(path, "RealName", "") or u.pw_gecos.split(",")[0] or u.pw_name
    uname = user_prop(path, "UserName", u.pw_name)
    icon_file = user_prop(path, "IconFile", "")
    is_admin = bool(user_prop(path, "AccountType", 0))
    auto_login = bool(user_prop(path, "AutomaticLogin", False))

    role = _("Administrator") if is_admin else _("Standard")
    profile = Adw.ActionRow(title=full, subtitle=f"{uname} · {role}", use_markup=False)
    profile.add_prefix(avatar_widget(icon_file, 48))
    ava_btn = Gtk.Button(label=_("Change Avatar…"), valign=Gtk.Align.CENTER)
    ava_btn.connect("clicked", lambda b: pick_avatar(b.get_root(), path))
    profile.add_suffix(ava_btn)
    if icon_file and os.path.isfile(icon_file):
        rm_btn = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER,
                            tooltip_text=_("Remove Avatar"))
        rm_btn.connect("clicked", lambda b: task(
            b.get_root(), lambda: dbus(ACC, path, ACC + ".User", "SetIconFile", "(s)", "") and None))
        profile.add_suffix(rm_btn)

    my_rows = [
        profile,
        button("Full Name", lambda r: change_fullname(r.get_root(), path, full), full),
        button("Username", lambda r: change_username(r.get_root(), path, uname), uname),
        button("Password", lambda r: change_password(r.get_root(), path), "•••••"),
        dswitch("Administrator", is_admin,
                lambda on: dbus(ACC, path, ACC + ".User", "SetAccountType", "(i)", int(on)) and None),
        dswitch("Automatic Login", auto_login,
                lambda on: dbus(ACC, path, ACC + ".User", "SetAutomaticLogin", "(b)", bool(on)) and None),
    ]

    text = read(Path(GLib.get_user_config_dir()) / "goa-1.0/accounts.conf")
    goa_rows = [account_row(*x) for x in re.findall(r"^\[Account (\w+)\](?:\n(?!\[).*)*?\nPresentationIdentity=(.*)$", text, re.M)]
    goa_add = button("Add Account…", lambda r: subprocess.Popen(["gnome-control-center", "online-accounts"]))

    return [("My Account", my_rows),
            ("Other Users", users_rows(exclude_uid=uid)),
            ("Online Accounts", goa_rows + [goa_add])]






def add_source(row):
    win = row.get_root()

    def done(code):
        s = settings("org.gnome.desktop.input-sources", "sources")
        if s and re.fullmatch(r"[\w+-]+", code):
            s.set_value("sources", GLib.Variant("a(ss)", s.get_value("sources").unpack() + [("xkb", code)]))
            win.show_panel(None, win.side.get_selected_row())

    form(win, "Keyboard", [("Name", "us")], done)






def users_rows(exclude_uid=None):
    rows = []
    for u in pwd.getpwall():
        if not (1000 <= u.pw_uid < 60000) or u.pw_uid == exclude_uid:
            continue
        r = button(u.pw_gecos.split(",")[0] or u.pw_name, lambda row, u=u: edit_user(row, u), u.pw_name)
        try:
            r.add_prefix(avatar_widget(user_prop(user_path(u.pw_uid), "IconFile", ""), 32))
        except GLib.Error:
            pass
        rows.append(r)
    return rows + [button("Add User…", add_user)]








def p_notifications():
    rows = []
    for a in sorted(Gio.AppInfo.get_all(), key=lambda a: a.get_display_name().lower()):
        if not (a.get_id() and hasattr(a, "get_boolean") and a.get_boolean("X-GNOME-UsesNotifications")):
            continue
        key = re.sub(r"[^a-z0-9]", "-", a.get_id().removesuffix(".desktop").lower())
        s = Gio.Settings.new_with_path("org.gnome.desktop.notifications.application",
                                       f"/org/gnome/desktop/notifications/application/{key}/")
        r = Adw.ExpanderRow(title=a.get_display_name(), use_markup=False)
        for title, k in (("Notifications", "enable"), ("Sound Alerts", "enable-sound-alerts"),
                         ("Notification Popups", "show-banners"),
                         ("Lock Screen Notifications", "show-in-lock-screen"),
                         ("Show Content", "force-expanded"), ("Lock Screen Content", "details-in-lock-screen")):
            w = Adw.SwitchRow(title=_(title))
            s.bind(k, w, "active", Gio.SettingsBindFlags.DEFAULT)
            r.add_row(w)
        rows.append(r)
    return base_notifications() + [("App Notifications", rows)]


def p_apps():
    rows = []
    for title, mime in (("Web", "x-scheme-handler/http"), ("Mail", "x-scheme-handler/mailto"),
                        ("Calendar", "text/calendar"), ("Music", "audio/mpeg"),
                        ("Video", "video/mp4"), ("Photos", "image/jpeg")):
        apps = {a.get_id(): a for a in Gio.AppInfo.get_all_for_type(mime) if a.get_id()}
        if not apps:
            continue
        cur = Gio.AppInfo.get_default_for_type(mime, False)

        def pick(i, apps=apps, mime=mime):
            extra = ["x-scheme-handler/https", "text/html"] if mime.endswith("/http") else []
            for m in [mime] + extra:
                apps[i].set_as_default_for_type(m)

        rows.append(choice(title, list(apps), [a.get_display_name() for a in apps.values()],
                           cur and cur.get_id(), pick))
    return [("Default Apps", rows)] + installed_apps()


def list_switch(title, schema, key, item):
    s = settings(schema, key)
    if not s:
        return None
    r = Adw.SwitchRow(title=_(title), active=item in s.get_strv(key))
    r.connect("notify::active", lambda w, p: s.set_strv(
        key, [x for x in s.get_strv(key) if x != item] + ([item] if w.get_active() else [])))
    return r


def xkb(title, prefix, options):
    s = settings(D + "input-sources", "xkb-options")
    if not s:
        return None
    opts = s.get_strv("xkb-options")
    cur = next((o for o in opts if o.startswith(prefix)), "")
    return choice(title, [""] + [prefix + k for k in options], ["Default"] + list(options.values()), cur,
                  lambda v: s.set_strv("xkb-options", [o for o in s.get_strv("xkb-options")
                                                       if not o.startswith(prefix)] + ([v] if v else [])))


def proxy_form(row):
    s = settings("org.gnome.system.proxy.http", "host")
    if s:
        form(row.get_root(), "HTTP Proxy", [("Address", s.get_string("host")), ("Port", str(s.get_int("port")))],
             lambda h, p: (s.set_string("host", h), s.set_int("port", int(p) if p.isdigit() else 0)))


def extra(panel):
    a, i, m, t = D + "a11y.", D + "interface", D + "peripherals.mouse", D + "peripherals.touchpad"
    c, br = "org.gnome.settings-daemon.plugins.color", D + "break-reminders"
    if panel == "Accessibility":
        return [("Hearing", [switch("Visual Alerts", D + "wm.preferences", "visual-bell")]),
                ("Pointing & Clicking", [
                    switch("Mouse Keys", a + "keyboard", "mousekeys-enable"),
                    switch("Locate Pointer", i, "locate-pointer"),
                    switch("Simulated Secondary Click", a + "mouse", "secondary-click-enabled"),
                    switch("Hover Click", a + "mouse", "dwell-click-enabled"),
                    combo("Cursor Size", i, "cursor-size", {24: "Default", 32: "Medium", 48: "Large"}),
                    switch("Cursor Blinking", i, "cursor-blink")])]
    if panel == "Mouse & Touchpad":
        return [("General", [combo("Mouse Acceleration", m, "accel-profile", {"default": "Default", "flat": "Off"}),
                             switch("Two-finger Scrolling", t, "two-finger-scrolling-enabled"),
                             switch("Disable While Typing", t, "disable-while-typing")])]
    if panel == "Displays":
        return [("Night Light", [
            switch("Automatic Schedule", c, "night-light-schedule-automatic"),
            combo("Color Temperature", c, "night-light-temperature",
                  {1700: "More Warm", 2700: "Default", 4700: "Less Warm"})])]
    if panel == "Keyboard":
        return [("Special Character Entry", [
            xkb("Compose Key", "compose:", {"ralt": "Right Alt", "rctrl": "Right Ctrl", "menu": "Menu Key"}),
            xkb("Alternate Characters Key", "lv3:", {"ralt_switch": "Right Alt", "lalt_switch": "Left Alt"})])]
    if panel == "Wellbeing":
        return [("Break Reminders", [list_switch("Eyesight Reminders", br, "selected-breaks", "eyesight"),
                                     list_switch("Movement Reminders", br, "selected-breaks", "movement")])]
    if panel == "Privacy & Security":
        return [("Diagnostics", [switch("Automatic Problem Reporting", D + "privacy",
                                        "report-technical-problems")])]
    if panel == "Network":
        return [("Proxy", [button("HTTP Proxy", proxy_form)])]
    if panel == "System":
        zones = sorted(zoneinfo.available_timezones())
        return [("Date & Time", [
            dswitch("Automatic Date & Time", ntp_on(),
                        lambda on: dbus(*TD, "SetNTP", "(bb)", on, True) and None),
                choice("Time Zone", zones, zones, timezone(),
                   lambda v: dbus(*TD, "SetTimezone", "(sb)", v, True))])]
    return []


SCHEMA_IDS = ("org.gnome.desktop.wm.keybindings", "org.gnome.shell.keybindings",
              "org.gnome.mutter.keybindings", "org.gnome.settings-daemon.plugins.media-keys")
CUSTOM = "org.gnome.settings-daemon.plugins.media-keys"


def capture(win, apply):
    d = Adw.MessageDialog(transient_for=win, heading=_("Press the new shortcut"), body="Esc / ⌫")
    d.add_response("no", _("Cancel"))
    d.add_response("reset", _("Reset"))
    d.connect("response", lambda w, r: r == "reset" and apply(None))
    keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)

    def pressed(_c, val, _code, state):
        if (Gdk.keyval_name(val) or "").endswith(("_L", "_R", "_Shift")):
            return True
        mods = state & Gtk.accelerator_get_default_mod_mask()
        if val != Gdk.KEY_Escape:
            apply("" if val == Gdk.KEY_BackSpace and not mods else Gtk.accelerator_name(val, mods))
        d.close()
        return True

    keys.connect("key-pressed", pressed)
    d.add_controller(keys)
    d.present()
    d.get_surface().inhibit_system_shortcuts(None)


def shortcut_row(title, s, key):
    def show():
        v = s.get_value(key).unpack()
        out = []
        for a in ([v] if isinstance(v, str) else v):
            ok, val, mods = Gtk.accelerator_parse(a)
            if ok and val:
                out.append(Gtk.accelerator_get_label(val, mods))
        return ", ".join(out) or _("Disabled")

    def apply(a):
        if a is None:
            s.reset(key)
        elif s.get_value(key).get_type_string() == "s":
            s.set_string(key, a)
        else:
            s.set_strv(key, [a] if a else [])
        label.set_label(show())

    r = Adw.ActionRow(title=title, activatable=True, use_markup=False)
    label = Gtk.Label(label=show())
    r.add_suffix(label)
    r.connect("activated", lambda w: capture(w.get_root(), apply))
    return r


def custom_rows(group):
    base = settings(CUSTOM, "custom-keybindings")
    if not base:
        return
    for path in base.get_strv("custom-keybindings"):
        s = Gio.Settings.new_with_path(CUSTOM + ".custom-keybinding", path)
        group.add(shortcut_row(s.get_string("name"), s, "binding"))

    def add(row):
        def done(name, command):
            paths = base.get_strv("custom-keybindings")
            n = 0
            while (path := f"/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom{n}/") in paths:
                n += 1
            s = Gio.Settings.new_with_path(CUSTOM + ".custom-keybinding", path)
            s.set_string("name", name)
            s.set_string("command", command)
            base.set_strv("custom-keybindings", paths + [path])
            capture(win, lambda a: s.set_string("binding", a or ""))

        win = row.get_root()
        form(win, "Add Custom Shortcut…", [("Name", ""), ("Command", "")], done)

    group.add(button("Add Custom Shortcut…", add))


def shortcuts_window(row):
    w = Adw.PreferencesWindow(transient_for=row.get_root(), title=_("Keyboard Shortcuts"), modal=True,
                              search_enabled=True)
    page = Adw.PreferencesPage()
    seen = set()
    for title, entries in KEYBINDINGS:
        group = Adw.PreferencesGroup(title=GLib.markup_escape_text(_(title)))
        for schema, key, label in entries:
            x = schema and settings(schema, key)
            if x and (schema, key) not in seen:
                seen.add((schema, key))
                group.add(shortcut_row(_(label), x, key))
        page.add(group)
    group = Adw.PreferencesGroup(title=_("Custom Shortcuts"))
    custom_rows(group)
    page.add(group)
    w.add(page)
    w.present()


def search_rows():
    rows = []
    for f in sorted(Path("/usr/share/gnome-shell/search-providers").glob("*.ini")):
        text = read(f)
        found = re.search(r"^DesktopId=(.+)$", text, re.M)
        app = found and next((a for a in Gio.AppInfo.get_all() if a.get_id() == found[1]), None)
        s = settings("org.gnome.desktop.search-providers", "disabled")
        if not (app and s):
            continue
        off = "DefaultDisabled=true" in text
        key, i = ("enabled" if off else "disabled"), found[1]
        r = Adw.SwitchRow(title=app.get_display_name(), use_markup=False, active=(i in s.get_strv(key)) == off)

        def toggle(w, _p, s=s, key=key, i=i, off=off):
            rest = [x for x in s.get_strv(key) if x != i]
            s.set_strv(key, rest + ([i] if w.get_active() == off else []))

        r.connect("notify::active", toggle)
        rows.append(r)
    return rows




def alert_row():
    s = settings(D + "sound", "theme-name")
    files = {p.stem.title(): p for p in Path("/usr/share/sounds/gnome/default/alerts").glob("*.ogg")}
    if not (s and files):
        return None
    custom = Path(GLib.get_user_data_dir()) / "sounds/__custom"
    link = custom / "bell-terminal.ogg"
    cur = Path(os.readlink(link)).stem.title() if link.is_symlink() and s.get_string("theme-name") == "__custom" else ""

    def apply(name):
        if not name:
            return s.reset("theme-name")
        custom.mkdir(parents=True, exist_ok=True)
        for n in ("bell-terminal.ogg", "bell-window-system.ogg"):
            (custom / n).unlink(missing_ok=True)
            (custom / n).symlink_to(files[name])
        (custom / "index.theme").write_text("[Sound Theme]\nName=__custom\nInherits=freedesktop\nDirectories=.\n")
        s.set_string("theme-name", "")
        s.set_string("theme-name", "__custom")
        global PLAYER
        PLAYER = Gtk.MediaFile.new_for_filename(str(files[name]))
        PLAYER.play()

    return choice("Alert Sound", [""] + sorted(files), ["Default"] + sorted(files), cur, apply)


def balance_row():
    v = [int(x) for x in re.findall(r"(\d+)%", run("pactl", "get-sink-volume", "@DEFAULT_SINK@"))]
    if len(v) != 2 or not max(v):
        return None
    top = max(v)
    return scale_row("Balance", (v[1] - v[0]) / top, -1, 1, lambda b: run("pactl", "set-sink-volume", "@DEFAULT_SINK@",
         f"{round(top * min(1, 1 - b))}%", f"{round(top * min(1, 1 + b))}%"))


def more(panel):
    if panel == "Wellbeing":
        return [("Screen Time", [chart_row()])]
    if panel == "Mouse & Touchpad":
        return [("Test Settings", [button("Test Settings", mouse_test)])]
    if panel == "System" and shutil.which("update-manager"):
        return [("Software Updates", [button("Software Updates", lambda r: subprocess.Popen(["update-manager"]))])]
    if panel == "Keyboard":
        return [("Keyboard Shortcuts", [button("View and Customize Shortcuts", shortcuts_window)])]
    if panel == "Search":
        return [("Search Results", search_rows())]
    if panel == "Sharing":
        return [("Media Sharing", sharing_rows())]
    if panel == "Sound":
        return [("Configuration", profile_rows()), ("Sounds", [alert_row(), balance_row()])]
    return []


KEYBINDINGS = [('Sound and Media', [('org.gnome.settings-daemon.plugins.media-keys', 'volume-mute', 'Volume mute/unmute'), ('org.gnome.settings-daemon.plugins.media-keys', 'volume-down', 'Volume down'), ('org.gnome.settings-daemon.plugins.media-keys', 'volume-up', 'Volume up'), ('org.gnome.settings-daemon.plugins.media-keys', 'mic-mute', 'Microphone mute/unmute'), ('org.gnome.settings-daemon.plugins.media-keys', 'media', 'Launch media player'), ('org.gnome.settings-daemon.plugins.media-keys', 'play', 'Play (or play/pause)'), ('org.gnome.settings-daemon.plugins.media-keys', 'pause', 'Pause playback'), ('org.gnome.settings-daemon.plugins.media-keys', 'stop', 'Stop playback'), ('org.gnome.settings-daemon.plugins.media-keys', 'previous', 'Previous track'), ('org.gnome.settings-daemon.plugins.media-keys', 'next', 'Next track'), ('org.gnome.settings-daemon.plugins.media-keys', 'eject', 'Eject')]), ('Typing', [('org.gnome.desktop.wm.keybindings', 'switch-input-source', 'Switch to next input source'), ('org.gnome.desktop.wm.keybindings', 'switch-input-source-backward', 'Switch to previous input source')]), ('Launchers', [('org.gnome.settings-daemon.plugins.media-keys', 'help', 'Launch help browser'), ('org.gnome.settings-daemon.plugins.media-keys', 'control-center', 'Settings'), ('org.gnome.settings-daemon.plugins.media-keys', 'calculator', 'Launch calculator'), ('org.gnome.settings-daemon.plugins.media-keys', 'email', 'Launch email client'), ('org.gnome.settings-daemon.plugins.media-keys', 'www', 'Launch web browser'), ('org.gnome.settings-daemon.plugins.media-keys', 'home', 'Home folder'), ('org.gnome.settings-daemon.plugins.media-keys', 'search', 'Search')]), ('System', [('org.gnome.settings-daemon.plugins.media-keys', 'logout', 'Log out'), ('org.gnome.settings-daemon.plugins.media-keys', 'screensaver', 'Lock screen')]), ('Accessibility', [('org.gnome.settings-daemon.plugins.media-keys', 'magnifier', 'Turn zoom on or off'), ('org.gnome.settings-daemon.plugins.media-keys', 'magnifier-zoom-in', 'Zoom in'), ('org.gnome.settings-daemon.plugins.media-keys', 'magnifier-zoom-out', 'Zoom out'), ('org.gnome.settings-daemon.plugins.media-keys', 'screenreader', 'Turn screen reader on or off'), ('org.gnome.settings-daemon.plugins.media-keys', 'on-screen-keyboard', 'Turn on-screen keyboard on or off'), ('org.gnome.settings-daemon.plugins.media-keys', 'increase-text-size', 'Increase text size'), ('org.gnome.settings-daemon.plugins.media-keys', 'decrease-text-size', 'Decrease text size'), ('org.gnome.settings-daemon.plugins.media-keys', 'toggle-contrast', 'High contrast on or off')])]


def set_volume(kind, key, value):
    """Change the level and keep the left/right balance."""
    cur = [int(x) for x in re.findall(r"(\d+)%", run("pactl", f"get-{kind}-volume", f"@DEFAULT_{key}@"))]
    top = max(cur, default=0)
    levels = [f"{round(x * value / top)}%" for x in cur] if top and len(cur) > 1 else [f"{int(value)}%"]
    run("pactl", f"set-{kind}-volume", f"@DEFAULT_{key}@", *levels)


def profile_rows():
    try:
        cards = json.loads(run("pactl", "-f", "json", "list", "cards"))
    except ValueError:
        return []
    rows = []
    for c in cards:
        names = [k for k, v in c["profiles"].items() if v.get("available", True)]
        rows.append(choice("Configuration", names, [c["profiles"][n]["description"] for n in names],
                           c["active_profile"], lambda v, n=c["name"]: run("pactl", "set-card-profile", n, v)))
    return rows


# ── illustrated choices (plain widgets and CSS, no image files) ──────
def window_art(tone):
    return [(15, 10, 120, 70, tone), (15, 10, 120, 14, "bar"), (25, 34, 45, 36, "acc"), (78, 34, 47, 8, "bar")]


SCROLL_UP = [(20, 8, 70, 74, "light"), (30, 14, 50, 26, "acc"), (108, 20, 14, 50, "bar"), (108, 20, 14, 16, "acc")]
SCROLL_DOWN = SCROLL_UP[:3] + [(108, 54, 14, 16, "acc")]
LEFT_BUTTON = [(50, 8, 50, 74, "bar"), (50, 8, 24, 30, "acc")]
RIGHT_BUTTON = [(50, 8, 50, 74, "bar"), (76, 8, 24, 30, "acc")]
DYNAMIC = [(10, 25, 55, 40, "acc"), (72, 25, 55, 40, "bar"), (134, 40, 10, 10, "bar")]
FIXED = [(8, 25, 40, 40, "acc"), (54, 25, 40, 40, "bar"), (100, 25, 40, 40, "bar")]


def art_row(schema, key, options):
    s = settings(schema, key)
    if not s:
        return None
    var = s.get_value(key)
    box = Gtk.Box(spacing=12, homogeneous=True, margin_top=10, margin_bottom=10, margin_start=10, margin_end=10)
    first = None
    for value, label, parts in options:
        art = Gtk.Fixed(halign=Gtk.Align.CENTER)
        art.set_size_request(150, 90)
        for x, y, w, h, css in parts:
            piece = Gtk.Box(css_classes=[css])
            piece.set_size_request(w, h)
            art.put(piece, x, y)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        col.append(art)
        col.append(Gtk.Label(label=_(label), wrap=True))
        b = Gtk.ToggleButton(child=col, active=value == var.unpack())
        if first:
            b.set_group(first)
        first = first or b
        b.connect("toggled", lambda w, v=value: w.get_active() and s.set_value(
            key, GLib.Variant(var.get_type_string(), v)))
        box.append(b)
    return Adw.PreferencesRow(child=box, activatable=False)


def mouse_test(row):
    win = Adw.Window(transient_for=row.get_root(), modal=True, default_width=460, default_height=520,
                     title=_("Test Settings"))
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    out = Gtk.Label(label="—", css_classes=["title-2"])
    pad = Gtk.Button(label=_("Click here"), height_request=150, margin_start=12, margin_end=12)
    click = Gtk.GestureClick(button=0, propagation_phase=Gtk.PropagationPhase.CAPTURE)
    click.connect("pressed", lambda g, n, x, y: out.set_label(
        _({1: "Left", 2: "Middle", 3: "Right"}.get(g.get_current_button(), "Other")) + f" × {n}"))
    pad.add_controller(click)
    lines = Gtk.Label(label="\n".join(f"▒▒▒▒ {i} ▒▒▒▒" for i in range(1, 80)))
    for w in (Adw.HeaderBar(), pad, out, Gtk.ScrolledWindow(vexpand=True, child=lines)):
        box.append(w)
    win.set_content(box)
    win.present()






def account_row(uid, name):
    def drop(row):
        def done():
            try:
                Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(
                    "org.gnome.OnlineAccounts", f"/org/gnome/OnlineAccounts/Accounts/{uid}",
                    "org.gnome.OnlineAccounts.Account", "Remove", None, None, 0, 10000, None)
            except GLib.Error as e:
                message(row.get_root(), e.message)

        form(row.get_root(), f"{_('Remove')}: {name}", [], done)

    return button(name, drop)


def rename_device(row):
    win = row.get_root()
    form(win, "Device Name", [("Name", platform.node())],
         lambda name: name and task(win, lambda: dbus("org.freedesktop.hostname1", "/org/freedesktop/hostname1",
                                           "org.freedesktop.hostname1", "SetStaticHostname", "(sb)", name, True) and None))


# ── D-Bus services, the same ones GNOME Settings talks to ────────────
NM, NMP = "org.freedesktop.NetworkManager", "/org/freedesktop/NetworkManager"
BZ, CD, PK = "org.bluez", "org.freedesktop.ColorManager", "org.opensuse.CupsPkHelper.Mechanism"


def dbus(name, path, iface, method, sig=None, *args):
    r = Gio.bus_get_sync(Gio.BusType.SYSTEM).call_sync(
        name, path, iface, method, GLib.Variant(sig, args) if sig else None, None,
        Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, 60000, None)
    v = r.unpack()
    return v[0] if len(v) == 1 else v


def prop(name, path, iface, key):
    return dbus(name, path, "org.freedesktop.DBus.Properties", "Get", "(ss)", iface, key)


def set_prop(name, path, iface, key, value):
    dbus(name, path, "org.freedesktop.DBus.Properties", "Set", "(ssv)", iface, key, value)


def task(win, fn):
    def finish(err):
        win.show_panel(None, win.side.get_selected_row())
        if err:
            message(win, err)

    def work():
        try:
            err = fn()
        except Exception as e:
            err = str(e)
        GLib.idle_add(finish, err if isinstance(err, str) else "")

    threading.Thread(target=work, daemon=True).start()


def dswitch(title, active, fn):
    r = Adw.SwitchRow(title=_(title), active=active, use_markup=False)
    r.connect("notify::active", lambda w, p: task(w.get_root(), lambda: fn(w.get_active())))
    return r


# ── network (NetworkManager) ─────────────────────────────────────────
def devices(kind):
    return [d for d in dbus(NM, NMP, NM, "GetDevices") if prop(NM, d, NM + ".Device", "DeviceType") == kind]


def saved():
    for c in dbus(NM, NMP + "/Settings", NM + ".Settings", "ListConnections"):
        yield c, dbus(NM, c, NM + ".Settings.Connection", "GetSettings")


def join(row, dev, ap, ssid, sae=False):
    win = row.get_root()
    known = next((c for c, v in saved() if v["connection"]["id"] == ssid), None)
    if known:
        return task(win, lambda: dbus(NM, NMP, NM, "ActivateConnection", "(ooo)", known, dev, ap) and None)

    def done(name, password):
        conf = {}
        if ap == "/":
            conf["802-11-wireless"] = {"ssid": GLib.Variant("ay", name.encode()),
                                       "hidden": GLib.Variant("b", True)}
            conf["connection"] = {"id": GLib.Variant("s", name)}
        if password:
            conf["802-11-wireless-security"] = {"key-mgmt": GLib.Variant("s", "sae" if sae else "wpa-psk"),
                                                "psk": GLib.Variant("s", password)}
        task(win, lambda: dbus(NM, NMP, NM, "AddAndActivateConnection", "(a{sa{sv}}oo)", conf, dev, ap) and None)

    form(win, "Connect", [("Name", ssid), ("Password", "")], done)


def p_wifi():
    rows = [dswitch("Wi-Fi", prop(NM, NMP, NM, "WirelessEnabled"),
                    lambda on: set_prop(NM, NMP, NM, "WirelessEnabled", GLib.Variant("b", on)))]
    for dev in devices(2):
        seen = set()
        try:
            dbus(NM, dev, NM + ".Device.Wireless", "RequestScan", "(a{sv})", {})
        except GLib.Error:
            pass
        for ap in dbus(NM, dev, NM + ".Device.Wireless", "GetAllAccessPoints"):
            i = NM + ".AccessPoint"
            ssid = bytes(prop(NM, ap, i, "Ssid")).decode(errors="replace")
            if ssid and ssid not in seen:
                seen.add(ssid)
                rsn = prop(NM, ap, i, "RsnFlags")
                rows.append(button(ssid, lambda r, a=(dev, ap, ssid, bool(rsn & 0x400 and not rsn & 0x100)):
                                   join(r, *a), f"{prop(NM, ap, i, 'Strength')} %"))
        rows.append(button("Hidden Network", lambda r, d=dev: join(r, d, "/", "")))
    return [("Wi-Fi", rows)]


def p_network():
    wired = []
    for d in devices(1):
        wired.append(dswitch(prop(NM, d, NM + ".Device", "Interface"), prop(NM, d, NM + ".Device", "State") == 100,
                             lambda on, d=d: (dbus(NM, NMP, NM, "ActivateConnection", "(ooo)", "/", d, "/")
                                              if on else dbus(NM, d, NM + ".Device", "Disconnect")) and None))
    known = [button(v["connection"]["id"], lambda r, c=c: edit_connection(r, c)) for c, v in saved()
             if v["connection"]["type"] != "loopback"]
    proxy = combo("Network Proxy", "org.gnome.system.proxy", "mode",
                  {"none": "Disabled", "manual": "Manual", "auto": "Automatic"})
    return [("Wired", wired + [button("Add Connection…", add_wired)]), ("VPN", vpn_rows()), ("Proxy", [proxy]), ("Saved Networks", known)]


def edit_connection(row, path):
    win, iface = row.get_root(), NM + ".Settings.Connection"
    raw = Gio.bus_get_sync(Gio.BusType.SYSTEM).call_sync(
        NM, path, iface, "GetSettings", None, None, 0, 10000, None).get_child_value(0)
    conf = {}
    for i in range(raw.n_children()):
        entry = raw.get_child_value(i)
        inner = entry.get_child_value(1)
        conf[entry.get_child_value(0).get_string()] = {
            inner.get_child_value(j).get_child_value(0).get_string():
            inner.get_child_value(j).get_child_value(1).get_variant() for j in range(inner.n_children())}
    old = dbus(NM, path, iface, "GetSettings")
    name, ip4 = old["connection"]["id"], old.get("ipv4", {})
    addr = " ".join(f"{a['address']}/{a['prefix']}" for a in ip4.get("address-data", []))

    def done(new, auto, ip, gw, dns):
        def apply():
            v4 = conf.setdefault("ipv4", {})
            conf["connection"].update(id=GLib.Variant("s", new), autoconnect=GLib.Variant("b", auto))
            for key in ("addresses", "address-data", "gateway", "dns", "dns-data"):
                v4.pop(key, None)
            if ip:
                pairs = [x.partition("/") for x in ip.split()]
                v4["address-data"] = GLib.Variant("aa{sv}", [
                    {"address": GLib.Variant("s", a), "prefix": GLib.Variant("u", int(p or 24))}
                    for a, _sep, p in pairs])
                if gw:
                    v4["gateway"] = GLib.Variant("s", gw)
            if ip or ip4.get("method") == "manual":
                v4["method"] = GLib.Variant("s", "manual" if ip else "auto")
            v4["dns-data"] = GLib.Variant("as", dns.replace(",", " ").split())
            for sec in ("802-11-wireless-security", "802-1x", "wireguard", "vpn"):
                if sec in conf:  # Update() would otherwise drop the stored keys
                    conf[sec].update(nm_dicts(path, "GetSecrets", "(s)", sec).get(sec, {}))
            dbus(NM, path, iface, "Update", "(a{sa{sv}})", conf)

        task(win, apply)

    form(win, name, [("Name", name), ("Connect Automatically", bool(old["connection"].get("autoconnect", True))),
                     ("IP Address", addr), ("Gateway", ip4.get("gateway", "")),
                     ("DNS", " ".join(ip4.get("dns-data", [])))], done,
         lambda: form(win, f"{_('Remove')}: {name}", [], lambda: task(win, lambda: dbus(NM, path, iface, "Delete") and None)))


# ── Bluetooth (BlueZ) ────────────────────────────────────────────────
def p_bluetooth():
    objs = dbus(BZ, "/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects")
    head, rows = [], []
    for path, ifaces in objs.items():
        a, d = ifaces.get(BZ + ".Adapter1"), ifaces.get(BZ + ".Device1")
        if a:
            head.append(dswitch("Bluetooth", a["Powered"], lambda on, p=path: set_prop(
                BZ, p, BZ + ".Adapter1", "Powered", GLib.Variant("b", on))))

            def scan(p=path):
                dbus(BZ, p, BZ + ".Adapter1", "StartDiscovery")
                time.sleep(8)
                dbus(BZ, p, BZ + ".Adapter1", "StopDiscovery")

            head.append(button("Search", lambda r, f=scan: task(r.get_root(), f)))
        if d:
            def toggle(p=path, d=d):
                if not d["Paired"]:
                    dbus(BZ, p, BZ + ".Device1", "Pair")
                    set_prop(BZ, p, BZ + ".Device1", "Trusted", GLib.Variant("b", True))
                dbus(BZ, p, BZ + ".Device1", "Disconnect" if d["Connected"] else "Connect")

            rows.append(button(d.get("Alias", path), lambda r, f=toggle: task(r.get_root(), f),
                               _("Disconnect" if d["Connected"] else "Connect")))
    return [("Bluetooth", head), ("Devices", rows)]


# ── printers (libcups to list, cups-pk-helper to change) ─────────────
def printers():
    class Opt(ctypes.Structure):
        _fields_ = [("name", ctypes.c_char_p), ("value", ctypes.c_char_p)]

    class Dest(ctypes.Structure):
        _fields_ = [("name", ctypes.c_char_p), ("instance", ctypes.c_char_p), ("default", ctypes.c_int),
                    ("n", ctypes.c_int), ("options", ctypes.POINTER(Opt))]

    cups = ctypes.CDLL("libcups.so.2")
    ptr = ctypes.POINTER(Dest)()
    count = cups.cupsGetDests(ctypes.byref(ptr))
    found = [(ptr[i].name.decode(), {ptr[i].options[j].name: ptr[i].options[j].value.decode()
              for j in range(ptr[i].n)}.get(b"device-uri", "")) for i in range(count)]
    cups.cupsFreeDests(count, ptr)
    return found


def pk(method, sig, *args):
    r = dbus(PK, "/", PK, method, sig, *args)
    err = r if isinstance(r, str) else r[0]
    if err:
        raise RuntimeError(err)
    return r


def add_printer(row, uri="ipp://"):
    win = row.get_root()

    def done(name, address):
        def apply():
            n = re.sub(r"[^\w-]", "_", name) or "Printer"
            pk("PrinterAdd", "(sssss)", n, address, "everywhere", name, "")
            pk("PrinterSetEnabled", "(sb)", n, True)
            pk("PrinterSetAcceptJobs", "(sb)", n, True)

        task(win, apply)

    form(win, "Add Printer…", [("Name", "Printer"), ("Address", uri)], done)


def edit_printer(row, name, address):
    win = row.get_root()

    def done(new, default):
        def apply():
            if new != address:
                pk("PrinterSetUri", "(ss)", name, new)
            if default:
                pk("PrinterSetDefault", "(s)", name)

        task(win, apply)

    form(win, name, [("Address", address), ("Default", False)], done,
         lambda: form(win, f"{_('Remove')}: {name}", [], lambda: task(win, lambda: pk("PrinterDelete", "(s)", name) and None)))


def p_printers():
    rows = [button(n, lambda r, n=n, a=a: edit_printer(r, n, a), a) for n, a in printers()]
    rows += [button(u, lambda r, a=u: add_printer(r, a)) for u in FOUND]
    return [("Printers", rows + [button("Search", find_printers), button("Add Printer…", add_printer)])]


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


# ── media sharing (built in, no rygel) ───────────────────────────────
SHARE = Path(GLib.get_user_config_dir()) / "pixium-share.json"
AUTOSTART = Path(GLib.get_user_config_dir()) / "autostart/pixium-share.desktop"


def share_conf():
    try:
        return json.loads(SHARE.read_text())
    except Exception:
        dirs = (GLib.UserDirectory.DIRECTORY_MUSIC, GLib.UserDirectory.DIRECTORY_VIDEOS,
                GLib.UserDirectory.DIRECTORY_PICTURES)
        return {"on": False, "token": secrets.token_urlsafe(9),
                "folders": [f for f in map(GLib.get_user_special_dir, dirs) if f]}


def serve():
    """Read-only web share of the chosen folders, behind a secret address."""
    class H(http.server.SimpleHTTPRequestHandler):
        def send_head(self):
            c = share_conf()
            parts = urllib.parse.unquote(self.path.split("?")[0]).strip("/").split("/")
            roots = {Path(f).name: os.path.realpath(f) for f in c["folders"]}
            if not c["on"] or parts[0] != c["token"]:
                return self.send_error(404)
            allowed, ip = c.get("networks"), self.request.getsockname()[0]
            if allowed is not None and ip != "127.0.0.1" and not any(
                    ip in ips for uid, _n, ips in networks() if uid in allowed):
                return self.send_error(404)
            if len(parts) == 1:
                links = "".join(f'<p><a href="/{c["token"]}/{urllib.parse.quote(n)}/">{html.escape(n)}</a>'
                                for n in roots)
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                return io.BytesIO(links.encode())
            root = roots.get(parts[1])
            target = root and os.path.realpath(os.path.join(root, *parts[2:]))
            if not root or os.path.commonpath([root, target]) != root:
                return self.send_error(404)
            self.translate_path = lambda _p: target
            return super().send_head()

    http.server.ThreadingHTTPServer(("", 8765), H).serve_forever()


def sharing_rows():
    c = share_conf()

    def save(**change):
        c.update(change)
        SHARE.write_text(json.dumps(c))

    def toggle(on):
        save(on=on)
        cmd = [sys.executable, os.path.abspath(__file__), "--share"]
        if on:
            AUTOSTART.parent.mkdir(parents=True, exist_ok=True)
            AUTOSTART.write_text("[Desktop Entry]\nType=Application\nName=Pixium Media Sharing\nExec="
                                 f'"{cmd[0]}" "{cmd[1]}" --share\n')
            subprocess.Popen(cmd, start_new_session=True)
        else:
            AUTOSTART.unlink(missing_ok=True)
            for proc in Path("/proc").glob("[0-9]*"):
                args = read(proc / "cmdline").split("\0")
                if cmd[1] in args and "--share" in args:
                    os.kill(int(proc.name), signal.SIGTERM)

    def refresh(win):
        win.show_panel(None, win.side.get_selected_row())

    rows = [dswitch("Media Sharing", c["on"], toggle)]
    if c["on"]:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.connect(("10.255.255.255", 1))
            ip = sock.getsockname()[0]
        except OSError:
            ip = "127.0.0.1"
        rows.append(info("Address", f"http://{ip}:8765/{c['token']}/"))
    rows += network_rows(c, save)
    for f in c["folders"]:
        rows.append(button(Path(f).name, lambda r, f=f: form(
            r.get_root(), f"{_('Remove')}: {Path(f).name}", [],
            lambda w=r.get_root(): (save(folders=[x for x in c["folders"] if x != f]), refresh(w))), f))

    def add(row):
        win = row.get_root()

        def done(dlg, res):
            try:
                save(folders=c["folders"] + [dlg.select_folder_finish(res).get_path()])
            except GLib.Error:
                return
            refresh(win)

        Gtk.FileDialog().select_folder(win, None, done)

    return rows + [button("Add Folder…", add)]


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


# ── remaining panels from GNOME Settings ─────────────────────────────


def volume_levels():
    try:
        streams = json.loads(run("pactl", "-f", "json", "list", "sink-inputs"))
    except ValueError:
        return []
    return [scale_row(a["properties"].get("application.name", "?"),
                      int(next(iter(a["volume"].values()))["value_percent"].strip(" %")), 0, 100,
                      lambda v, i=a["index"]: run("pactl", "set-sink-input-volume", str(i), f"{int(v)}%")) for a in streams]




def reset_shortcuts(row):
    def done():
        for _title, entries in KEYBINDINGS:
            for schema, key, _label in entries:
                s = schema and settings(schema, key)
                if s:
                    s.reset(key)

    form(row.get_root(), "Reset All…", [], done)


def overview_row():
    s = settings("org.gnome.mutter", "overlay-key")
    if not s:
        return None
    r = Adw.SwitchRow(title=_("Overview Shortcut"), active=bool(s.get_string("overlay-key")))
    r.connect("notify::active", lambda w, p: s.set_string("overlay-key", "Super_L" if w.get_active() else ""))
    return r








def region_rows():
    codes = [c.replace("utf8", "UTF-8") for c in run("locale", "-a").split() if "utf" in c.lower()]
    acc = "org.freedesktop.Accounts"
    rows = []
    try:
        user = dbus(acc, "/org/freedesktop/Accounts", acc, "FindUserById", "(x)", os.getuid())
        rows.append(choice("Language", codes, codes, prop(acc, user, acc + ".User", "Language"),
                           lambda v: dbus(acc, user, acc + ".User", "SetLanguage", "(s)", v)))
    except GLib.Error:
        pass
    s = settings("org.gnome.system.locale", "region")
    if s:
        rows.append(choice("Formats", codes, codes, s.get_string("region"), lambda v: s.set_string("region", v)))
    return rows


def later(panel):
    w, st = D + "screen-time-limits", "org.gnome.desktop.break-reminders.movement"
    if panel == "Appearance":
        return [("Background", [wallpaper_row()])]
    if panel == "Sound":
        return [("Volume Levels", volume_levels())]
    if panel == "Keyboard":
        return [("Keyboard Shortcuts", [overview_row(), button("Reset All…", reset_shortcuts)])]
    if panel == "Accessibility":
        return [("General", [switch("Always Show Accessibility Menu", D + "a11y",
                                    "always-show-universal-access-status")])]
    if panel == "Wellbeing":
        return [("Screen Limits", [combo("Daily Limit", w, "daily-limit-seconds",
                                         {3600: "1 hour", 7200: "2 hours", 14400: "4 hours", 28800: "8 hours"}),
                                   switch("Grayscale", w, "grayscale")]),
                ("Break Reminders", [switch("Sounds", st, "play-sound")])]
    if panel == "Privacy & Security":
        rows = [combo("Automatic Screen Lock Delay", D + "screensaver", "lock-delay",
                      {0: "Screen Turns Off", 30: "30 seconds", 60: "1 minute", 300: "5 minutes"})]
        try:
            rows.append(dswitch("Connectivity Checking", prop(NM, NMP, NM, "ConnectivityCheckEnabled"),
                                lambda on: set_prop(NM, NMP, NM, "ConnectivityCheckEnabled", GLib.Variant("b", on))))
        except GLib.Error:
            pass
        return [("Screen Lock", rows)]
    return []


# ── VPN, new connections, accent colours ─────────────────────────────
def nm_dicts(path, method, sig=None, *args):
    """Settings or secrets of a connection, keeping the D-Bus types."""
    raw = Gio.bus_get_sync(Gio.BusType.SYSTEM).call_sync(
        NM, path, NM + ".Settings.Connection", method, GLib.Variant(sig, args) if sig else None,
        None, 0, 10000, None).get_child_value(0)
    out = {}
    for i in range(raw.n_children()):
        entry = raw.get_child_value(i)
        inner = entry.get_child_value(1)
        out[entry.get_child_value(0).get_string()] = {
            inner.get_child_value(j).get_child_value(0).get_string():
            inner.get_child_value(j).get_child_value(1).get_variant() for j in range(inner.n_children())}
    return out


def ip_data(text):
    pairs = [x.partition("/") for x in text.split()]
    return GLib.Variant("aa{sv}", [{"address": GLib.Variant("s", a), "prefix": GLib.Variant("u", int(p or 24))}
                                   for a, _sep, p in pairs])


def add_wired(row):
    win = row.get_root()

    def done(name, mac, auto, everyone, metered, ip, gw, dns):
        def apply():
            text = lambda v: GLib.Variant("s", v)
            con = {"id": text(name or "Ethernet"), "type": text("802-3-ethernet"),
                   "autoconnect": GLib.Variant("b", auto), "metered": GLib.Variant("i", int(metered))}
            if not everyone:
                con["permissions"] = GLib.Variant("as", [f"user:{getpass.getuser()}:"])
            v4 = {"method": text("manual" if ip else "auto"),
                  "dns-data": GLib.Variant("as", dns.replace(",", " ").split())}
            if ip:
                v4["address-data"] = ip_data(ip)
                if gw:
                    v4["gateway"] = text(gw)
            eth = {"assigned-mac-address": text(mac)} if mac else {}
            dbus(NM, NMP + "/Settings", NM + ".Settings", "AddConnection", "(a{sa{sv}})",
                 {"connection": con, "802-3-ethernet": eth, "ipv4": v4, "ipv6": {"method": text("auto")}})

        task(win, apply)

    form(win, "Add Connection…", [("Name", "Ethernet"), ("MAC Address", ""), ("Connect Automatically", True),
                                  ("Available to All Users", True), ("Metered Connection", False),
                                  ("IP Address", ""), ("Gateway", ""), ("DNS", "")], done)


def add_vpn(path):
    """Import with libnm and the installed VPN plugins, as GNOME Settings does."""
    gi.require_version("NM", "1.0")
    from gi.repository import NM as libnm
    conn = None
    if path.endswith(".conf"):
        try:
            conn = libnm.conn_wireguard_import(path)
        except GLib.Error:
            pass
    for plugin in libnm.VpnPluginInfo.list_load():
        if conn:
            break
        try:
            conn = plugin.load_editor_plugin().import_(path)
        except GLib.Error:
            pass
    if not conn:
        return _("Cannot import this file")
    conn.normalize(None)
    Gio.bus_get_sync(Gio.BusType.SYSTEM).call_sync(
        NM, NMP + "/Settings", NM + ".Settings", "AddConnection",
        GLib.Variant.new_tuple(conn.to_dbus(libnm.ConnectionSerializationFlags.ALL)), None, 0, 10000, None)


def import_vpn(row):
    win = row.get_root()

    def done(dlg, res):
        try:
            path = dlg.open_finish(res).get_path()
        except GLib.Error:
            return
        task(win, lambda: add_vpn(path))

    Gtk.FileDialog().open(win, None, done)


def vpn_rows():
    active = {prop(NM, a, NM + ".Connection.Active", "Connection"): a
              for a in prop(NM, NMP, NM, "ActiveConnections")}
    rows = []
    for c, v in saved():
        if v["connection"]["type"] in ("vpn", "wireguard"):
            def toggle(on, c=c, a=active.get(c)):
                if on:
                    dbus(NM, NMP, NM, "ActivateConnection", "(ooo)", c, "/", "/")
                elif a:
                    dbus(NM, NMP, NM, "DeactivateConnection", "(o)", a)

            rows.append(dswitch(v["connection"]["id"], c in active, toggle))
    return rows + [button("Add VPN…", import_vpn)]


ACCENTS = {"blue": "#3584e4", "teal": "#2190a4", "green": "#3a944a", "yellow": "#c88800", "orange": "#ed5b00",
           "red": "#e62d42", "pink": "#d56199", "purple": "#9141ac", "slate": "#6f8396"}


def accent_row():
    s = settings(D + "interface", "accent-color")
    if not s:
        return None
    box = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER, margin_top=14, margin_bottom=14)
    first = None
    for name in ACCENTS:
        b = Gtk.ToggleButton(css_classes=["swatch", name], tooltip_text=_(name.title()),
                             active=s.get_string("accent-color") == name, valign=Gtk.Align.CENTER)
        if first:
            b.set_group(first)
        first = first or b
        b.connect("toggled", lambda w, n=name: w.get_active() and s.set_string("accent-color", n))
        box.append(b)
    return Adw.PreferencesRow(child=box, activatable=False)


# ── sound through libpulse itself, no command-line tool ──────────────
def pulse(args):
    """Answer the pactl-style requests used above by calling libpulse."""
    ct = ctypes
    P, S, U, I, B = ct.c_void_p, ct.c_char_p, ct.c_uint32, ct.c_int, ct.c_uint8

    def struct(*fields):
        return type("T", (ct.Structure,), {"_fields_": list(fields)})

    spec = struct(("f", I), ("r", U), ("c", B))
    cmap, vol = struct(("c", B), ("m", I * 32)), struct(("c", B), ("v", U * 32))
    dev = struct(("name", S), ("index", U), ("desc", S), ("spec", spec), ("map", cmap), ("mod", U), ("vol", vol))
    inp = struct(("index", U), ("name", S), ("mod", U), ("client", U), ("sink", U), ("spec", spec),
                 ("map", cmap), ("vol", vol), ("bu", ct.c_uint64), ("su", ct.c_uint64), ("rm", S),
                 ("drv", S), ("mute", I), ("props", P))
    prof = struct(("name", S), ("desc", S), ("sinks", U), ("sources", U), ("prio", U), ("avail", I))
    card = struct(("index", U), ("name", S), ("mod", U), ("drv", S), ("n", U), ("p1", P), ("a1", P),
                  ("props", P), ("np", U), ("ports", P), ("profiles", ct.POINTER(ct.POINTER(prof))),
                  ("active", ct.POINTER(prof)))
    server = struct(("u", S), ("h", S), ("v", S), ("n", S), ("spec", spec), ("sink", S), ("source", S))
    lib = ct.CDLL("libpulse.so.0")

    def c(name, *a, res=I):
        f = getattr(lib, name)
        f.restype = res
        out = f(*a)
        return P(out) if res is P else out

    loop = c("pa_mainloop_new", res=P)
    ctx = c("pa_context_new", c("pa_mainloop_get_api", loop, res=P), b"Pixium Settings", res=P)
    try:
        c("pa_context_connect", ctx, None, 0, None)
        while (state := c("pa_context_get_state", ctx)) != 4:
            if state > 4:
                raise OSError("no sound server")
            c("pa_mainloop_iterate", loop, 1, None)

        def wait(op):
            while c("pa_operation_get_state", op) == 0:
                c("pa_mainloop_iterate", loop, 1, None)
            c("pa_operation_unref", op, res=None)

        def listing(func, kind, take, single=False):
            out = []
            if single:
                cb = ct.CFUNCTYPE(None, P, ct.POINTER(kind), P)(lambda _c, i, _d: out.append(take(i.contents)))
            else:
                cb = ct.CFUNCTYPE(None, P, ct.POINTER(kind), I, P)(
                    lambda _c, i, end, _d: None if end else out.append(take(i.contents)))
            wait(c(func, ctx, cb, None, res=P))
            return out

        def devs(k):
            return listing(f"pa_context_get_{k}_info_list", dev,
                           lambda i: (i.index, i.name.decode(), list(i.vol.v[:i.vol.c])))

        def default(k):
            return listing("pa_context_get_server_info", server, lambda i: getattr(i, k), True)[0].decode()

        def percent(v):
            return f"{round(v / 655.36)}%"

        a = list(args[2:] if args[0] == "-f" else args)
        cmd = a[0]
        if cmd.startswith("get-default-"):
            return default(cmd.rsplit("-", 1)[1])
        if cmd.startswith("get-"):
            k = cmd.split("-")[1]
            name = default(k)
            return " ".join(percent(v) for d in devs(k) if d[1] == name for v in d[2])
        if a[:2] == ["list", "short"]:
            return "\n".join(f"{i}\t{n}" for i, n, _v in devs(a[2][:-1]))
        if a == ["list", "cards"]:
            def take(i):
                profiles = [i.profiles[n].contents for n in range(i.n)]
                return {"name": i.name.decode(), "active_profile": i.active.contents.name.decode(),
                        "profiles": {p.name.decode(): {"description": p.desc.decode(), "available": bool(p.avail)}
                                     for p in profiles}}
            return json.dumps(listing("pa_context_get_card_info_list", card, take))
        if a == ["list", "sink-inputs"]:
            def take(i):
                label = c("pa_proplist_gets", P(i.props), b"application.name", res=S) or i.name
                return {"index": i.index, "properties": {"application.name": label.decode()},
                        "volume": {"0": {"value_percent": percent(max(i.vol.v[:i.vol.c]))}}}
            return json.dumps(listing("pa_context_get_sink_input_info_list", inp, take))
        if cmd.startswith("set-default-"):
            wait(c("pa_context_" + cmd.replace("-", "_"), ctx, a[1].encode(), None, None, res=P))
        elif cmd == "set-card-profile":
            wait(c("pa_context_set_card_profile_by_name", ctx, a[1].encode(), a[2].encode(), None, None, res=P))
        elif cmd.endswith("-volume"):
            levels = [int(float(x.rstrip("%")) * 655.36) for x in a[2:]]
            stream = cmd == "set-sink-input-volume"
            if stream:
                channels = listing("pa_context_get_sink_input_info_list", inp,
                                   lambda i: (i.index, i.vol.c))
                count = dict(channels)[int(a[1])]
            else:
                k = cmd.split("-")[1]
                name = default(k) if a[1].startswith("@") else a[1]
                count = next(len(d[2]) for d in devs(k) if d[1] == name)
            value = vol()
            value.c = count
            for n in range(count):
                value.v[n] = levels[n % len(levels)]
            if stream:
                wait(c("pa_context_set_sink_input_volume", ctx, U(int(a[1])), ct.byref(value), None, None, res=P))
            else:
                wait(c(f"pa_context_set_{k}_volume_by_name", ctx, name.encode(), ct.byref(value), None, None, res=P))
        return ""
    finally:
        c("pa_context_disconnect", ctx, res=None)
        c("pa_context_unref", ctx, res=None)
        c("pa_mainloop_free", loop, res=None)


# ── app details, shared networks, printer search ─────────────────────


def settings_at(schema, path):
    if Gio.SettingsSchemaSource.get_default().lookup(schema, True):
        return Gio.Settings.new_with_path(schema, path)


def networks():
    out, active = [], NM + ".Connection.Active"
    for a in prop(NM, NMP, NM, "ActiveConnections"):
        if prop(NM, a, active, "Type") in ("802-3-ethernet", "802-11-wireless"):
            cfg = prop(NM, a, active, "Ip4Config")
            ips = [x["address"] for x in prop(NM, cfg, NM + ".IP4Config", "AddressData")] if cfg != "/" else []
            out.append((prop(NM, a, active, "Uuid"), prop(NM, a, active, "Id"), ips))
    return out


def network_rows(conf, save):
    rows = []
    try:
        found = networks()
    except GLib.Error:
        return rows
    for uid, name, _ips in found:
        allowed = conf.get("networks")
        r = Adw.SwitchRow(title=name, use_markup=False, active=allowed is None or uid in allowed)

        def toggle(w, _p, uid=uid):
            cur = conf.get("networks")
            cur = [n[0] for n in found] if cur is None else cur
            save(networks=[x for x in cur if x != uid] + ([uid] if w.get_active() else []))

        r.connect("notify::active", toggle)
        rows.append(r)
    return rows


FOUND = []


def find_printers(row):
    def search():
        reply = pk("DevicesGet", "(iiasas)", 8, 0, [], [])
        FOUND[:] = sorted({v for k, v in reply[1].items() if k.startswith("device-uri") and "://" in v})

    task(row.get_root(), search)


# ── system services and files instead of command-line tools ──────────
ACC, AP = "org.freedesktop.Accounts", "/org/freedesktop/Accounts"
SD, SDP = "org.freedesktop.systemd1", "/org/freedesktop/systemd1"
PP = "org.freedesktop.UPower.PowerProfiles"
TD = ("org.freedesktop.timedate1", "/org/freedesktop/timedate1", "org.freedesktop.timedate1")


def sbus(name, path, iface, method, sig=None, *args):
    r = Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(
        name, path, iface, method, GLib.Variant(sig, args) if sig else None, None, 0, 30000, None).unpack()
    return r[0] if len(r) == 1 else r


def native(cmd):
    """Answer the remaining command-style requests without running programs."""
    path = "/" + PP.replace(".", "/")
    if cmd[0] == "powerprofilesctl":
        if cmd[1] == "get":
            return prop(PP, path, PP, "ActiveProfile")
        if cmd[1] == "list":
            return "\n".join(f"  {p['Profile']}:" for p in prop(PP, path, PP, "Profiles"))
        set_prop(PP, path, PP, "ActiveProfile", GLib.Variant("s", cmd[2]))
    elif cmd[0] == "locale":
        return "\n".join(x.split()[0] for x in read("/usr/share/i18n/SUPPORTED").splitlines() if x.endswith("UTF-8"))
    elif cmd[0] == "gnome-shell":
        v = dict(re.findall(r"<(platform|minor)>(\d+)<", read("/usr/share/gnome/gnome-version.xml")))
        return f"{v.get('platform', '')}.{v.get('minor', '')}".strip(".")
    return ""


def ntp_on():
    try:
        return prop(*TD, "NTP")
    except GLib.Error:
        return False


def timezone():
    return os.path.realpath("/etc/localtime").split("zoneinfo/")[-1]


def gpus():
    ids, out = read("/usr/share/misc/pci.ids"), []
    for d in Path("/sys/bus/pci/devices").glob("*"):
        if read(d / "class").startswith("0x03"):
            v, p = read(d / "vendor")[2:], read(d / "device")[2:]
            m = re.search(rf"^{v}  (.+)\n((?:[\t#].*\n)*)", ids, re.M)
            dev = m and re.search(rf"^\t{p}  (.+)$", m[2], re.M)
            out.append(f"{m[1]} {dev[1]}" if dev else f"{v}:{p}")
    return out


def boot_spans():
    """Start and end of each boot, read from the login records."""
    try:
        data = Path("/var/log/wtmp").read_bytes()
    except OSError:
        data = b""
    spans, start = [], None
    for i in range(0, len(data) - 383, 384):
        kind = int.from_bytes(data[i:i + 2], sys.byteorder)
        when = int.from_bytes(data[i + 340:i + 344], sys.byteorder)
        if kind == 2:
            start = when
        elif start and kind == 1 and data[i + 44:i + 52] == b"shutdown":
            spans.append((start, when))
            start = None
    up = float((read("/proc/uptime") or "0").split()[0])
    return spans + [(time.time() - up, time.time())]


def hashed(password):
    lib = ctypes.CDLL("libcrypt.so.1")
    lib.crypt.restype = ctypes.c_char_p
    return lib.crypt(password.encode(), f"$6${secrets.token_hex(8)}".encode()).decode()


def add_user(row):
    win = row.get_root()

    def done(full, user, password, admin):
        if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", user) or not password:
            return message(win, _("Username") + ": a-z 0-9 _ -  /  " + _("Password"))

        def apply():
            path = dbus(ACC, AP, ACC, "CreateUser", "(ssi)", user, full, int(admin))
            dbus(ACC, path, ACC + ".User", "SetPassword", "(ss)", hashed(password), "")

        task(win, apply)

    form(win, "Add User…", [("Full Name", ""), ("Username", ""), ("Password", ""),
                            ("Administrator", False)], done)


def edit_user(row, u):
    win, me = row.get_root(), u.pw_uid == os.getuid()
    try:
        is_admin = u.pw_name in grp.getgrnam("sudo").gr_mem
    except KeyError:
        is_admin = False

    def done(full, user, password, admin=None):
        if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", user):
            return message(win, _("Username") + ": a-z 0-9 _ -")

        def apply():
            path = dbus(ACC, AP, ACC, "FindUserById", "(x)", u.pw_uid)
            dbus(ACC, path, ACC + ".User", "SetRealName", "(s)", full)
            if user != u.pw_name:
                dbus(ACC, path, ACC + ".User", "SetUserName", "(s)", user)
            if admin is not None and admin != is_admin:
                dbus(ACC, path, ACC + ".User", "SetAccountType", "(i)", int(admin))
            if password:
                dbus(ACC, path, ACC + ".User", "SetPassword", "(ss)", hashed(password), "")

        task(win, apply)

    def remove():
        form(win, f"{_('Remove')}: {u.pw_name}", [("Delete Files", False)], lambda files: task(
            win, lambda: dbus(ACC, AP, ACC, "DeleteUser", "(xb)", u.pw_uid, files) and None))

    fields = [("Full Name", u.pw_gecos.split(",")[0]), ("Username", u.pw_name), ("Password", "")]
    if not me:
        fields.append(("Administrator", is_admin))
    form(win, u.pw_name, fields, done, None if me else remove)


def unit_active(call, name):
    try:
        path = call(SD, SDP, SD + ".Manager", "GetUnit", "(s)", name)
        return call(SD, path, "org.freedesktop.DBus.Properties", "Get", "(ss)", SD + ".Unit",
                    "ActiveState") == "active"
    except GLib.Error:
        return False


def set_unit(call, name, on):
    def manager(method, sig=None, *args):
        call(SD, SDP, SD + ".Manager", method, sig, *args)

    if on:
        manager("EnableUnitFiles", "(asbb)", [name], False, True)
        manager("Reload")
        manager("StartUnit", "(ss)", name, "replace")
    else:
        manager("StopUnit", "(ss)", name, "replace")
        manager("DisableUnitFiles", "(asb)", [name], False)
        manager("Reload")


def ssh_row():
    return dswitch("Secure Shell", unit_active(dbus, "ssh.service"),
                   lambda on: set_unit(dbus, "ssh.service", on))


def make_cert(crt, key):
    """Self-signed certificate for Remote Desktop, made with the system crypto library."""
    lib, ct = ctypes.CDLL("libcrypto.so.3"), ctypes

    def c(name, *a, ptr=False):
        f = getattr(lib, name)
        f.restype = ct.c_void_p if ptr else ct.c_int
        r = f(*a)
        return ct.c_void_p(r) if ptr else r

    pkey = c("EVP_PKEY_Q_keygen", None, None, b"RSA", ct.c_size_t(2048), ptr=True)
    x = c("X509_new", ptr=True)
    c("X509_set_version", x, ct.c_long(2))
    c("ASN1_INTEGER_set", c("X509_get_serialNumber", x, ptr=True), ct.c_long(int(time.time())))
    c("X509_gmtime_adj", c("X509_getm_notBefore", x, ptr=True), ct.c_long(0), ptr=True)
    c("X509_gmtime_adj", c("X509_getm_notAfter", x, ptr=True), ct.c_long(63072000), ptr=True)
    c("X509_set_pubkey", x, pkey)
    name = c("X509_get_subject_name", x, ptr=True)
    c("X509_NAME_add_entry_by_txt", name, b"CN", 0x1001, b"pixium", -1, -1, 0)
    c("X509_set_issuer_name", x, name)
    c("X509_sign", x, pkey, c("EVP_sha256", ptr=True))
    for path, func, args in ((key, "PEM_write_bio_PrivateKey", (pkey, None, None, 0, None, None)),
                             (crt, "PEM_write_bio_X509", (x,))):
        bio = c("BIO_new_file", path.encode(), b"w", ptr=True)
        c(func, bio, *args)
        c("BIO_free", bio)
    os.chmod(key, 0o600)


def save_rdp_login(user, password):
    """Store the login in the keyring, where gnome-remote-desktop looks for it."""
    bus, root = "org.freedesktop.secrets", "/org/freedesktop/secrets"
    session = sbus(bus, root, "org.freedesktop.Secret.Service", "OpenSession", "(sv)",
                   "plain", GLib.Variant("s", ""))[1]
    value = GLib.Variant("a{sv}", {"username": GLib.Variant("s", user),
                                   "password": GLib.Variant("s", password)}).print_(False)
    item = "org.freedesktop.Secret.Item."
    attrs = {"xdg:schema": "org.gnome.RemoteDesktop.RdpCredentials"}
    sbus(bus, root + "/aliases/default", "org.freedesktop.Secret.Collection", "CreateItem",
         "(a{sv}(oayays)b)", {item + "Label": GLib.Variant("s", "GNOME Remote Desktop RDP credentials"),
                              item + "Attributes": GLib.Variant("a{ss}", attrs)},
         (session, b"", value.encode(), "text/plain"), True)


def remote_rows():
    s = settings(D + "remote-desktop.rdp", "enable")
    if not s:
        return []

    def toggle(on):
        if on:
            d = Path(GLib.get_user_data_dir()) / "gnome-remote-desktop"
            d.mkdir(parents=True, exist_ok=True)
            crt, key = str(d / "rdp-tls.crt"), str(d / "rdp-tls.key")
            if not os.path.exists(crt):
                make_cert(crt, key)
            s.set_string("tls-cert", crt)
            s.set_string("tls-key", key)
            s.set_boolean("view-only", False)
        s.set_boolean("enable", on)
        if on:
            set_unit(sbus, "gnome-remote-desktop.service", True)

    def login(row):
        win = row.get_root()
        form(win, "Remote Desktop", [("Username", getpass.getuser()), ("Password", "")],
             lambda u, p: task(win, lambda: save_rdp_login(u, p)))

    return [dswitch("Remote Desktop", s.get_boolean("enable"), toggle), button("Password", login)]


# ── input source order, wallpapers, app permissions and storage ──────
def source_row(s, kind, code):
    r = Adw.ActionRow(title=code, subtitle=kind, use_markup=False)

    def change(b, step):
        items, win = s.get_value("sources").unpack(), b.get_root()
        i = items.index((kind, code))
        if step:
            j = max(0, min(len(items) - 1, i + step))
            items[i], items[j] = items[j], items[i]
        else:
            del items[i]
        s.set_value("sources", GLib.Variant("a(ss)", items))
        win.show_panel(None, win.side.get_selected_row())

    for icon, tip, step in (("go-up", "Move Up", -1), ("go-down", "Move Down", 1), ("user-trash", "Remove", 0)):
        b = Gtk.Button(icon_name=icon + "-symbolic", tooltip_text=_(tip), valign=Gtk.Align.CENTER)
        b.connect("clicked", change, step)
        r.add_suffix(b)
    return r


WALLPAPERS = Path("/home/pixiumuser/wallpapers")


def set_wallpaper(uri):
    s = Gio.Settings.new(D + "background")
    for key in ("picture-uri", "picture-uri-dark"):
        if settings(D + "background", key):
            s.set_string(key, uri)
    if s.get_string("picture-options") == "none":
        s.set_string("picture-options", "zoom")
    Gio.Settings.sync()


def wallpaper_row():
    s = settings(D + "background", "picture-uri")
    if not s:
        return None
    grid = Gtk.Grid(column_homogeneous=True, row_spacing=10, column_spacing=10,
                    margin_top=10, margin_bottom=10, margin_start=10, margin_end=10)
    mine, count = WALLPAPERS / "added", 0
    for p in sorted(WALLPAPERS.rglob("*")):
        if p.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp", ".jxl", ".svg"):
            continue
        try:  # scaled to fit, never cropped
            thumb = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(p), 230, 160, True)
        except GLib.Error:
            continue
        fmt = Gdk.MemoryFormat.R8G8B8A8 if thumb.get_has_alpha() else Gdk.MemoryFormat.R8G8B8
        pic = Gtk.Picture.new_for_paintable(Gdk.MemoryTexture.new(
            thumb.get_width(), thumb.get_height(), fmt, thumb.read_pixel_bytes(), thumb.get_rowstride()))
        pic.set_size_request(thumb.get_width(), thumb.get_height())
        pic.set_halign(Gtk.Align.CENTER)
        pic.set_valign(Gtk.Align.CENTER)
        b = Gtk.Button(child=pic, tooltip_text=p.name)
        b.connect("clicked", lambda w, u=p.as_uri(): set_wallpaper(u))
        cell = Gtk.Overlay(child=b)
        if mine in p.parents:  # only pictures added here can be removed
            x = Gtk.Button(icon_name="image-remove-symbolic", tooltip_text=_("Remove"),
                           halign=Gtk.Align.END, valign=Gtk.Align.START)

            def drop(w, p=p):
                win = w.get_root()
                if s.get_string("picture-uri") == p.as_uri():
                    s.reset("picture-uri")
                    s.reset("picture-uri-dark")
                p.unlink(missing_ok=True)
                win.show_panel(None, win.side.get_selected_row())

            x.connect("clicked", drop)
            cell.add_overlay(x)
        grid.attach(cell, count % 2, count // 2, 1, 1)
        count += 1
    child = grid if count else Gtk.Label(label=str(WALLPAPERS), margin_top=12, margin_bottom=12)
    return Adw.PreferencesRow(child=child, activatable=False)


def add_picture(row):
    win = row.get_root()

    def done(dlg, res):
        try:
            src = Path(dlg.open_finish(res).get_path())
            mine = WALLPAPERS / "added"
            mine.mkdir(parents=True, exist_ok=True)
            set_wallpaper(Path(shutil.copy(src, mine / src.name)).as_uri())
        except (GLib.Error, OSError) as e:
            print(e)
            return
        win.show_panel(None, win.side.get_selected_row())

    Gtk.FileDialog().open(win, None, done)


def tree_size(path):
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
    return total


def storage_paths(app_id):
    """(program size, data folder, cache folder) for Flatpak, Snap and .deb apps."""
    home = Path.home()
    flat = home / ".var/app" / app_id
    for base in (Path("/var/lib/flatpak/app"), home / ".local/share/flatpak/app"):
        if (base / app_id).exists():
            return tree_size(base / app_id), flat / "data", flat / "cache"
    size, desktop = 0, f"/{app_id}.desktop\n"
    for listing in Path("/var/lib/dpkg/info").glob("*.list"):
        if desktop in read(listing) + "\n":
            pkg = listing.stem.split(":")[0]
            m = re.search(rf"^Package: {re.escape(pkg)}\n(?:.+\n)*?Installed-Size: (\d+)",
                          read("/var/lib/dpkg/status"), re.M)
            size = int(m[1]) * 1024 if m else 0
            break
    return size, Path(GLib.get_user_data_dir()) / app_id, Path(GLib.get_user_cache_dir()) / app_id


PERMS = (("Camera", "devices", "camera", ["yes"], ["no"]),
         ("Microphone", "devices", "microphone", ["yes"], ["no"]),
         ("Location Services", "location", "location", ["EXACT", "0"], ["NONE", "0"]),
         ("Run in Background", "background", "background", ["yes"], ["no"]),
         ("Screenshots", "screenshot", "screenshot", ["yes"], ["no"]))


def permission_rows(app_id):
    store = ("org.freedesktop.impl.portal.PermissionStore", "/org/freedesktop/impl/portal/PermissionStore",
             "org.freedesktop.impl.portal.PermissionStore")
    rows = []
    for title, table, key, yes, no in PERMS:
        try:
            have = sbus(*store, "Lookup", "(ss)", table, key)[0].get(app_id)
        except GLib.Error:
            have = None
        if have is None:
            continue  # GNOME lists only what the app has asked for
        r = Adw.SwitchRow(title=_(title), active=have[0] not in ("no", "NONE"))
        r.connect("notify::active", lambda w, p, t=table, k=key, y=yes, n=no: sbus(
            *store, "SetPermission", "(sbssas)", t, True, k, app_id, y if w.get_active() else n))
        rows.append(r)
    meta = next((read(b / app_id / "current/active/metadata") for b in (
        Path("/var/lib/flatpak/app"), Path.home() / ".local/share/flatpak/app") if (b / app_id).exists()), "")
    for key, title in (("shared", "Network"), ("sockets", "Devices"), ("filesystems", "Files")):
        m = re.search(rf"^{key}=(.+)$", meta, re.M)
        if m:
            rows.append(info(title, m[1].strip(";").replace(";", ", ")))
    return rows


def app_page(row, app):
    app_id = (app.get_id() or "").removesuffix(".desktop")
    win = Adw.PreferencesWindow(transient_for=row.get_root(), modal=True, title=app.get_display_name())
    page = Adw.PreferencesPage()
    top = Adw.PreferencesGroup(description=GLib.markup_escape_text(app.get_description() or ""))
    top.add(button("Open", lambda r: app.launch([], None)))
    notes = []
    key = re.sub(r"[^a-z0-9]", "-", app_id.lower())
    s = key and settings_at("org.gnome.desktop.notifications.application",
                            f"/org/gnome/desktop/notifications/application/{key}/")
    if s:
        for title, k in (("Notifications", "enable"), ("Sound Alerts", "enable-sound-alerts"),
                         ("Notification Popups", "show-banners"),
                         ("Lock Screen Notifications", "show-in-lock-screen"),
                         ("Show Content", "force-expanded"), ("Lock Screen Content", "details-in-lock-screen")):
            w = Adw.SwitchRow(title=_(title))
            s.bind(k, w, "active", Gio.SettingsBindFlags.DEFAULT)
            notes.append(w)
    size, data, cache = storage_paths(app_id)
    fmt = GLib.format_size
    cached = info("Cache", fmt(tree_size(cache)))

    def clear(r):
        def done():
            for p in cache.glob("*"):
                shutil.rmtree(p) if p.is_dir() and not p.is_symlink() else p.unlink()
            r.set_sensitive(False)

        form(win, "Clear Cache…", [], done)

    storage = [info("App", fmt(size)), info("Data", fmt(tree_size(data))), cached]
    if app_id and cache.is_dir():
        storage.append(button("Clear Cache…", clear))
    types = []
    for mime in (app.get_supported_types() or [])[:40]:
        cur = Gio.AppInfo.get_default_for_type(mime, False)
        r = Adw.SwitchRow(title=Gio.content_type_get_description(mime), subtitle=mime, use_markup=False,
                          active=bool(cur and cur.get_id() == app.get_id()))
        r.connect("notify::active", lambda w, p, m=mime: app.set_as_default_for_type(m)
                  if w.get_active() else Gio.AppInfo.reset_type_associations(m))
        types.append(r)
    page.add(top)
    for title, rows in (("Permissions", permission_rows(app_id)), ("Notifications", notes),
                        ("Storage", storage), ("Default Apps", types)):
        if rows:
            group = Adw.PreferencesGroup(title=_(title))
            for r in rows:
                group.add(r)
            page.add(group)
    win.add(page)
    win.present()


# GNOME translations (GNOME project .po files, their licenses apply) plus app strings
reg_rows(r"""
1|||||||||||||
1 hour|1 час|1 година|1 heure|1 hora|1 hora|1 Stunde|1 tunti|1 jam|1 小时|1 घंटा|1시간|1 saat|1 時間
1 minute|1 минута|1 хвилина|1 minute|1 minuto|1 minuto|1 Minute|1 minuutti|1 menit|1 分钟|1 मिनट|1분|1 dakika|1 分
1.0|||||||||||||
10 minutes|10 минут|10 хвилин|10 minutes|10 minutos|10 minutos|10 Minuten|10 minuuttia|10 menit|10 分钟|10 मिनट|10분|10 dakika|10 分
10.255.255.255|||||||||||||
127.0.0.1|||||||||||||
15 minutes|15 минут|15 хвилин|15 minutes|15 minutos|15 minutos|15 Minuten|15 minuuttia|15 menit|15 分钟|15 मिनट|15분|15 dakika|15 分
2||||2|2||2||2||||
2 hours|2 часа|2 години|2 heures|2 horas|2 horas|2 Stunden|2 tuntia|2 jam|2 小时|2 घंटे|2시간|2 saat|2 時間
24-hour|24-часовой|24 години|24 heures|24 horas|24 horas|24-Stunden|24 tuntia|24 jam|24 小时|24-घंटे|24시간|24 saat|24時制
30 seconds|30 секунд|30 секунд|30 secondes|30 segundos|30 segundos|30 Sekunden|30 sekuntia|30 detik|30 秒|30 सेकेंड|30초|30 saniye|30 秒
4 hours|4 часа|4 години|4 heures|4 horas|4 horas|4 Stunden|4 tuntia|4 jam|4 小时|4 घंटे|4시간|4 saat|4時間
5 minutes|5 минут|5 хвилин|5 minutes|5 minutos|5 minutos|5 Minuten|5 minuuttia|5 menit|5 分钟|5 मिनट|5분|5 dakika|5 分
720|||||||||||||
8||||8|||||||||
8 hours|8 часов|8 годин|8 heures|8 horas|8 horas|8 Stunden|8 tuntia|8 jam|8 小时|8 घंटे|8시간|8 saat|8時間
802-3-ethernet|||||||||||||
AM / PM|12-часовой|До / після полудня |AM / PM|AM / PM|AM / PM|AM / PM|AM / PM|AM / PM|上午/下午(P)|AM / PM|오전/오후(P)|ÖÖ / ÖS|午前/午後
About|О приложении|Про програму|À propos|Acerca de|Sobre|Info|Tietoja|Tentang|关于(A)|परिचय|정보|Hakkında|このアプリケーションについて(A)
Accent Color|Цвет акцента|Колір акценту|Couleur d’accentuation|Color de énfasis|Cor de destaque|Akzentfarbe|Korostusväri|Warna Aksen|强调色|एक्सेंट रंग|강조 색|Vurgu Rengi|アクセントカラー
Accessibility|Специальные возможности|Доступність|Accessibilité|Accesibilidad|Acessibilidade|Barrierefreiheit|Esteettömyys|Aksesibilitas|无障碍|सुलभता|접근성|Erişilebilirlik|アクセシビリティ
ActivateConnection|||||||||||||
Active Screen Edges|Активные границы экрана|Активні краї екрана|Bords de l’écran actifs|Activar bordes de la pantalla|Bordas de tela ativas|Aktive Bildschirmkanten|Aktiiviset näytön reunat|Tepi Layar Aktif|激活屏幕边缘(A)|सक्रिय स्क्रीन किनारे (A)|화면 가장자리로 끌기(A)|Etkin Ekran Köşeleri|スクリーンエッジを有効にする(A)
ActiveConnections|||||||||||||
Add Account…|Добавить учётную запись…|Додати обліковий запис…|Ajouter un compte…|Añadir cuenta…|Adicionar conta…|Konto hinzufügen…|Lisää tili…|Tambah Akun…|添加账户…|खाता जोड़ें…|계정 추가…|Hesap Ekle…|アカウントを追加…
Add Connection…|Добавить соединение…|Додати з’єднання…|Ajouter une connexion…|Añadir conexión…|Adicionar conexão…|Verbindung hinzufügen…|Lisää yhteys…|Tambah Koneksi…|添加连接…|कनेक्शन जोड़ें…|연결 추가…|Bağlantı Ekle…|接続を追加…
Add Custom Shortcut…|Добавить своё сочетание…|Додати власне скорочення…|Ajouter un raccourci…|Añadir atajo personalizado…|Adicionar atalho personalizado…|Eigenes Tastenkürzel hinzufügen…|Lisää oma pikanäppäin…|Tambah Pintasan Khusus…|添加自定义快捷键…|कस्टम शॉर्टकट जोड़ें…|사용자 단축키 추가…|Özel Kısayol Ekle…|独自のショートカットを追加…
Add Folder…|Добавить папку…|Додати теку…|Ajouter un dossier…|Añadir carpeta…|Adicionar pasta…|Ordner hinzufügen…|Lisää kansio…|Tambah Folder…|添加文件夹…|फ़ोल्डर जोड़ें…|폴더 추가…|Klasör Ekle…|フォルダーを追加…
Add Input Source…|Добавить источник ввода…|Додати джерело введення…|Ajouter une source de saisie…|Añadir una fuente de entrada…|Adicionar uma fonte de entrada…|Eingabequelle hinzufügen …|Lisää syötelähde…|Tambah Sumber Masukan…|添加输入源(A)…|इनपुट स्रोत जोड़ें (A)…|입력 소스 추가(A)…|Girdi Kaynağı Ekle…|入力ソースを追加…
Add Picture…|Добавить изображение…|Додати зображення…|Ajouter une image…|Añadir imagen…|Adicionar imagem…|Bild hinzufügen …|Lisää kuva…|Tambah Gambar…|添加图片(A)…|चित्र जोड़ें (A)…|사진 추가(A)…|Resim Ekle…|画像を追加…
Add Printer…|Добавить принтер…|Додати принтер…|Ajouter une imprimante…|Añadir impresora…|Adicionar impressora…|Drucker hinzufügen…|Lisää tulostin…|Tambah Pencetak…|添加打印机…|प्रिंटर जोड़ें…|프린터 추가…|Yazıcı Ekle…|プリンターを追加…
Add User…|Добавить пользователя…|Додати користувача…|Ajouter un utilisateur…|Añadir usuario…|Adicionar usuário…|Benutzer hinzufügen…|Lisää käyttäjä…|Tambah Pengguna…|添加用户…|उपयोगकर्ता जोड़ें…|사용자 추가…|Kullanıcı Ekle…|ユーザーを追加…
Add VPN…|Добавить VPN…|Додати VPN…|Ajouter un VPN…|Añadir VPN…|Adicionar VPN…|VPN hinzufügen…|Lisää VPN…|Tambah VPN…|添加 VPN…|VPN जोड़ें…|VPN 추가…|VPN Ekle…|VPN を追加…
AddConnection|||||||||||||
AddProfile|||||||||||||
Address|Адрес|Адреса|Adresse|Dirección|Endereço|Adresse|Osoite|Alamat|地址|पता|주소|Adres|アドレス
Administrator|Администратор|Адміністратор|Administrateur|Administrador|Administrador|Administrator|Ylläpitäjä|Administrator|管理员|प्रशासक|관리자|Yönetici|管理者
Alert Sound|Звук уведомления|Звук попередження|Son d’alerte|Sonido de alerta|Som de alerta|Warnton|Hälytysääni|Suara Waspada|警报声(A)|चेतावनी ध्वनि (A)|경보음(A)|Uyarı Sesi|警告音
Alias|||||||||||||
Alternate Characters Key|Клавиша альтернативных символов|Клавіша альтернативних символів|Touche de caractères alternatifs|Tecla de caracteres alternativos|Tecla de caracteres alternativos|Taste für alternative Zeichen|Vaihtoehtoinen merkkinäppäin|Tombol Karakter Alternatif|备用字符键(L)|वैकल्पिक वर्ण कुंजी (l)|대체 문자 키(L)|Karakterler Tuşunu Değiştir|代替文字キー
Always Show Accessibility Menu|Всегда показывать меню специальных возможностей|Завжди показувати меню доступності|Toujours afficher le menu Accès universel|Mostrar siempre el menú de accesibilidad|Ver sempre o menu de acessibilidade|Immer das Menü zur Barrierefreiheit anzeigen|Näytä esteettömyysvalikko aina|Selalu Tampilkan Menu Aksesibilitas|始终显示辅助功能菜单(A)|हमेशा अभिगम्यता मेनू दिखाएं (A)|항상 접근성 메뉴 표시(A)|Erişilebilirlik Menüsünü Hep Göster|常にアクセシビリティメニューを表示する(A)
App|Приложение|Програма|Application|Aplicación|Aplicação|Anwendung|Sovellus|Aplikasi|应用|ऐप|앱|Uygulama|アプリ
App Notifications|Уведомления приложений|Сповіщення програм|Notifications des applications|Notificaciones de aplicaciones|Notificações de aplicativos|App-Benachrichtigungen|Sovellusilmoitukset|Notifikasi Aplikasi|应用通知|ऐप सूचनाएँ|앱 알림|Uygulama Bildirimleri|アプリの通知
App Search|Поиск по приложениям|Пошук програм|Rechercher dans les applications|Buscar aplicación|Pesquisa de aplicativo|Anwendungssuche|Sovellusten haku|Pencarian Aplikasi|应用搜索(A)|ऐप खोज (A)|앱 검색(A)|Uygulama Arama|アプリの検索
App Switching|Переключение между приложениями|Перемикання програм|Bascule entre les applications|Cambio de aplicaciones|Alternador de aplicativos|Anwendungen wechseln|Sovellusten välillä vaihtaminen|Pengalihan Aplikasi|应用切换|ऐप बदलना|앱 전환|Uygulama Geçişi|アプリの切り替え
Appearance|Внешний вид|Вигляд|Apparence|Apariencia|Aparência|Erscheinungsbild|Ulkoasu|Tampilan|外观|रूप-रंग|모양새|Görünüm|外観
Apps|Приложения|Програми|Applications|Aplicaciones|Aplicativos|Anwendungen|Sovellukset|Aplikasi|应用|ऐप्स|앱|Uygulamalar|アプリ
Automatic|Автоматический|Автоматично|Automatique|Automático|Automático|Automatisch|Automaattinen|Otomatis|自动|स्वचालित (A)|자동(A)|Kendiliğinden|自動(A)
Automatic Date & Time|Автоматические дата и время|Автоматичні дата й час|Date et heure automatiques|Fecha y hora automáticas|Data e hora automáticas|Datum und Zeit automatisch|Automaattinen päivä ja aika|Tanggal & Waktu Otomatis|自动日期和时间|स्वचालित तारीख और समय|자동 날짜 및 시간|Otomatik Tarih ve Saat|日付と時刻の自動設定
Automatic Problem Reporting|Автоматическое сообщение об ошибках|Автоматичне звітування про проблеми|Signalement automatique de problèmes|Informar de un problema automáticamente|Relatório automático de problemas|Automatischer Problembericht|Automaattiset vikailmoitukset|Pelaporan Masalah Otomatis|自动问题报告(A)|स्वत: समस्या रिपोर्टिंग (A)|문제점 보고서 자동(A)|Kendiliğinden Sorun Bildirimi|問題のレポートを自動で送信する(A)
Automatic Schedule|Автоматическое расписание|Автоматичний розклад|Programmation automatique|Horario automático|Agendamento automático|Automatischer Zeitplan|Automaattinen aikataulu|Jadwal Otomatis|自动计划|स्वचालित समय-सारणी|자동 일정|Otomatik Zamanlama|自動スケジュール
Automatic Screen Lock|Автоматическая блокировка экрана|Автоматично блокувати екран|Verrouillage automatique de l’écran|Bloque de pantalla automático|Bloqueio de tela automático|Automatische Bildschirmsperre|Automaattinen näytön lukitus|Kuncian Layar Otomatis|自动锁屏(L)|स्वचालित स्क्रीन लॉक (L)|자동 화면 잠금(L)|Kendiliğinden Ekran Kilidi|自動画面ロック(L)
Automatic Screen Lock Delay|Задержка автоматической блокировки экрана|Затримка автоматичного блокування екрана|Délai du verrouillage automatique de l’écran|Retardo para bloquear la pantalla automáticamente|Compasso de espera para bloquear automaticamente o ecrã|Verzögerung bis zur automatischen Bildschirmsperre|Automaattisen näytön lukituksen viive|Kuncian Layar Otomatis|自动锁屏延迟(S)|स्वचालित स्क्रीन लॉक विलंब (S)|자동 화면 잠금 지연 시간(S)|Kendiliğinden Ekran Kilidi Gecikmesi|自動画面ロックの遅延(S)
Automatic Suspend|Автоматический режим ожидания|Автоматично призупиняти|Mise en veille automatique|Suspender automáticamente|Suspensão automática|Automatisch in Bereitschaft gehen|Automaattinen valmiustila|Suspensi Otomatis|自动挂起|स्वत: निलंबित|자동 대기 모드|Kendiliğinden Askıya Al|自動サスペンド
Automatically Delete Temporary Files|Автоматически удалять временные файлы|Автоматично вилучати тимчасові файли|Supprimer automatiquement les fichiers temporaires|Eliminar los archivos temporales automáticamente|Excluir arquivos temporários automaticamente|Automatisch temporäre Dateien löschen|Poista väliaikaistiedostot automaattisesti|Secara Otomatis Hapus Berkas Temporer|自动清理临时文件(F)|अस्थायी फाइलें स्वचालित रूप से मिटाएं (F)|자동으로 임시 파일 삭제(F)|Geçici Dosyaları Kendiliğinden Sil|一時ファイルを自動的に削除する(F)
Automatically Empty Trash|Автоматически очищать корзину|Автоматично спорожняти смітник|Vider la corbeille automatiquement|Vaciar la papelera automáticamente|Esvaziar lixeira automaticamente|Papierkorb automatisch leeren|Tyhjennä roskakori automaattisesti|Kosongkan Tong Sampah Otomatis|自动清空回收站|कूड़ेदान अपने-आप खाली करें|휴지통 자동 비우기|Çöpü Otomatik Boşalt|ゴミ箱を自動的に空にする
Available to All Users|Доступно всем пользователям|Доступно всім користувачам|Disponible pour tous|Disponible para todos|Disponível a todos os usuários|Für alle Benutzer verfügbar|Kaikkien käyttäjien saatavilla|Tersedia bagi Semua Pengguna|对所有用户可用|सभी उपयोगकर्ताओं के लिए उपलब्ध|모든 사용자에게 제공|Tüm Kullanıcılara Açık|すべてのユーザーに提供
Background|Фон|Тло|Arrière-plan|Fondo|Fundo|Hintergrund|Taustakuva|Latar Belakang|背景|पृष्ठभूमि|배경|Arka Plan|背景
Balance|Баланс|Баланс|Balance|Balance|Balanço|Balance|Tasapaino|Balans|均衡|संतुलित|균형|Denge|バランス
Balanced|Сбалансированный|Баланс|Équilibré|Balanceado|Balanceado|Ausgeglichen|Tasapainotettu|Seimbang|平衡|संतुलित|균형|Dengeli|バランス
Blue|Синий|Синій|Bleu|Azul|Azul|Blau|Sininen|Biru|蓝色|नीला|파랑|Mavi|青
Bluetooth|Bluetooth|Bluetooth|Bluetooth|Bluetooth|Bluetooth|Bluetooth|Bluetooth|Bluetooth|蓝牙|ब्लूटूथ|블루투스|Bluetooth|Bluetooth
Break Reminders|Напоминания о перерывах|Нагадування про перерви|Rappels de pause|Recordatorios de descanso|Lembretes de pausa|Pausenerinnerungen|Taukomuistutukset|Pengingat Istirahat|休息提醒|विराम अनुस्मारक|휴식 알림|Mola Hatırlatıcıları|休憩リマインダー
Cache|Кэш|Кеш|Cache|Caché|Memória transitória|Zwischenspeicher|Välimuisti|Singgahan|缓存|कैशे|캐시|Önbellek|キャッシュ
Calendar|Календарь|Календар|Agenda|Calendario|Calendário|Kalender|Kalenteri|Kalender|日历|कैलेंडर|달력|Takvim|カレンダー
Camera|Камера|Камера|Caméra|Cámara|Câmera|Kamera|Kamera|Kamera|相机(C)|कैमरा (a)|카메라(A)|Kamera|カメラ
Cancel|Отмена|Скасувати|Annuler|Cancelar|Cancelar|Abbrechen|Peruuta|Batal|取消|रद्द करें|취소|İptal|キャンセル
Cannot import this file|Не удалось импортировать этот файл|Не вдалося імпортувати цей файл|Impossible d’importer ce fichier|No se puede importar este archivo|Não foi possível importar este arquivo|Datei kann nicht importiert werden|Tiedostoa ei voi tuoda|Berkas ini tidak dapat diimpor|无法导入此文件|यह फ़ाइल आयात नहीं हो सकती|이 파일을 가져올 수 없습니다|Bu dosya içe aktarılamıyor|このファイルは読み込めません
Clear Cache…|Очистить кэш…|Очистити кеш…|Vider le cache…|Vaciar caché…|Limpar cache…|Zwischenspeicher leeren…|Tyhjennä välimuisti…|Hapus Tembolok…|清除缓存…|कैश साफ़ करें…|캐시 지우기…|Önbelleği Temizle…|キャッシュを消去…
Click|Щелчок|Клацання|Clic|Click|Clique|Klick|Napsautus|Klik|点击|क्लिक करें|딸깍|Tık|クリック
Click here|Нажмите здесь|Натисніть тут|Cliquez ici|Haz clic aquí|Clique aqui|Hier klicken|Napsauta tästä|Klik di sini|点击这里|यहाँ क्लिक करें|여기를 클릭|Buraya tıklayın|ここをクリック
Color Management|Управление цветом|Керування кольором|Gestion des couleurs|Gestión del color|Gerenciamento de cores|Farbverwaltung|Värienhallinta|Manajemen Warna|色彩管理|रंग प्रबंधन|색상 관리|Renk Yönetimi|カラーマネジメント
Color Profile|Цветовой профиль|Профіль кольору|Profil colorimétrique|Perfil de color|Perfil de cor|Farbprofil|Väriprofiili|Profil Warna|颜色配置文件|रंग प्रोफ़ाइल|색상 프로파일|Renk Profili|カラープロファイル
Color Temperature|Цветовая температура|Температура кольорів|Température de couleur|Temperatura del color|Temperatura da cor|Farbtemperatur|Värilämpötila|Temperatur Warna|色温(C)|रंग तापमान (C)|색 온도(C)|Renk Sıcaklığı|色温度
Command|Команда|Команда|Commande|Comando|Comando|Befehl|Komento|Perintah|命令|कमांड|명령|Komut|コマンド
Compose Key|Клавиша Compose|Клавіша компонування|Touche de composition|Tecla de composición|Tecla de composição|Compose-Taste|Compose-näppäin|Tombol Compose|Compose 键|लेखन कुंजी (C)|구성 키(C)|Birleştirme Tuşu|Compose キー
Configuration|Конфигурация|Налаштування|Configuration|Configuración|Configuração|Einrichtung|Määritys|Konfigurasi|配置(O)|विन्यास (o)|설정(O)|Yapılandırma|設定
Connect|Подключить|Під’єднати|Connecter|Conectar|Conectar|Verbinden|Yhdistä|Sambungkan|连接|कनेक्ट करें|연결|Bağlan|接続
Connect Automatically|Подключаться автоматически|Під’єднуватися автоматично|Connexion automatique|Conectar automáticamente|Conectar automaticamente|Automatisch verbinden|Yhdistä automaattisesti|Sambung Otomatis|自动连接|अपने-आप कनेक्ट करें|자동 연결|Otomatik Bağlan|自動接続
Connected|Подключено|З'єднано|Connecté|Conectado|Ligado|Verbunden|Yhdistetty|Tersambung|已连接|जुड़ा हुआ|연결됨|Bağlı|接続
Connection|||||||||||||
Connectivity Checking|Проверка подключения|Перевірка з’єднання|Vérification de la connectivité|Comprobación de conectividad|Verificação de conectividade|Verbindungsprüfung|Yhteyden tarkistus|Pemeriksaan Konektivitas|网络连通性检查|कनेक्टिविटी जाँच|연결 확인|Bağlanabilirlik Denetimi|接続チェック
ConnectivityCheckEnabled|||||||||||||
CreateUser|||||||||||||
Cursor Blinking|Мигание курсора|Блимання курсора|Clignotement du curseur|Parpadeo del cursor|Cursor intermitente|Blinkende Eingabemarke|Kohdistimen vilkunta|Kursor Berkedip|光标闪烁(B)|कर्सर झपकाना (C)|커서 깜빡이기(C)|İmleç Yanıp Sönmesi|カーソルの点滅(B)
Cursor Size|Размер указателя|Розмір курсора|Taille de curseur|Tamaño del cursor|Tamanho do cursor|Zeigergröße|Kursorin koko|Ukuran Kursor|光标大小|कर्सर आकार|커서 크기|İmleç Boyutu|カーソルの大きさ
Custom Shortcuts|Дополнительные комбинации клавиш|Власне скорочення|Raccourcis personnalisés|Atajo personalizado|Atalhos personalizados|Eigene Tastenkombinationen|Omat pikanäppäimet|Tombol Pintas Gubahan|自定义快捷键|तदनुकूल शार्टकट|바로 가기 사용자 설정|Özel Kısayollar|独自のショートカット
DNS|DNS|DNS|DNS|DNS|DNS|DNS|DNS|DNS|DNS|DNS|네임서버(DNS)|DNS|DNS
Daily Limit|Дневной лимит|Денний ліміт|Limite quotidienne|Límite diario|Limite diário|Tageslimit|Päiväraja|Batas Harian|每日限额|दैनिक सीमा|일일 제한|Günlük Sınır|1日の上限
Dark|Темный|Темна|Sombre|Oscuro|Escuro|Dunkel|Tumma|Gelap|暗色|गहरी (r)|어둡게(R)|Koyu|暗い
Data|Данные|Дані|Données|Datos|Dados|Daten|Tiedot|Data|数据|डेटा|데이터|Veri|データ
Date & Time|Дата и время|Дата й час|Date et heure|Fecha y hora|Data & hora|Datum und Zeit|Päivä ja aika|Tanggal & Waktu|日期和时间|तिथि एवं समय|날짜 및 시각|Tarih ve Saat|日付と時刻
DeactivateConnection|||||||||||||
Decrease text size|Уменьшить размер текста|Зменшити розмір тексту|Réduire la taille du texte|Reducir el tamaño del texto:|Reduzir o tamanho do texto|Schrift verkleinern|Pienennä tekstin kokoa|Perkecil ukuran teks|减小文本字号|पाठ आकार घटाएं|글자 크기 줄이기|Yazıyı küçült|文字サイズを縮小
Default|По умолчанию|Типове|Par défaut|Predeterminada|Padrão|Standard|Oletus|Baku|默认|तयशुदा|기본값|Öntanımlı|デフォルト
Default Apps|Приложения по умолчанию|Типові програми|Applications par défaut|Aplicaciones predeterminadas|Aplicativos padrão|Standardanwendungen|Oletussovellukset|Aplikasi Baku|默认应用|डिफ़ॉल्ट ऐप्स|기본 앱|Öntanımlı Uygulamalar|デフォルトのアプリ
Delete|Удалить|Вилучити|Supprimer|Eliminar|Eliminar|Löschen|Poista|Hapus|删除(D)|मिटाएं (D)|삭제(D)|Sil|削除(D)
Delete Files|Удалить файлы|Видалити файли|Supprimer les fichiers|Eliminar archivos|Excluir arquivos|Dateien löschen|Poista tiedostot|Hapus Berkas|删除文件|फ़ाइलें मिटाएँ|파일 삭제|Dosyaları Sil|ファイルを削除
DeleteUser|||||||||||||
Device|Устройство|Пристрій|Périphérique|Dispositivo|Dispositivo|Gerät|Laite|Perangkat|设备|डिवाइस|장치|Aygıt|デバイス
Device Name|Имя устройства|Назва пристрою|Nom de l’appareil|Nombre del dispositivo|Nome do dispositivo|Gerätename|Laitteen nimi|Nama +Perangkat|设备名称(E)|उपकरण का नाम (D)|장치 이름(D)|Aygıt Adı|デバイス名
Devices|Устройства|Пристрої|Périphériques|Dispositivos|Dispositivos|Geräte|Laitteet|Perangkat|设备|उपकरण|장치|Aygıtlar|デバイス
Diagnostics|Диагностика|Діагностика|Diagnostics|Diagnósticos|Diagnóstico|Fehlerdiagnose|Diagnostiikka|Diagnostik|诊断(D)|निदान (D)|진단(D)|Tanılama|診断
Dim Screen|Уменьшение яркости экрана|Притлумлення екрана|Écran assombri|Oscurecer la pantalla|Escurecer a tela|Bildschirm abdunkeln|Näytön himmennys|Redupkan Layar|屏幕变暗(D)|मंद स्क्रीन (D)|화면 어둡게(D)|Ekran Işığını Azalt|画面を暗くする
Disable While Typing|Отключать при наборе|Вимикати під час набору|Désactiver pendant la saisie|Desactivar al escribir|Desativar ao digitar|Beim Tippen deaktivieren|Poista käytöstä kirjoittaessa|Nonaktifkan Saat Mengetik|打字时停用|टाइप करते समय बंद करें|입력 중 끄기|Yazarken Devre Dışı Bırak|入力中は無効
Disabled|Выключено|Вимкнено|Désactivé|Desactivada|Desativado|Deaktiviert|Pois käytöstä|Dinonaktifkan|已禁用|अक्षम|사용 안 함|Devre Dışı|無効
Disconnect|Отключить|Від'єднатися|Déconnecter|Desconectar|Desligar|Trennen|Katkaise yhteys|Putuskan|断开连接|संबंध हटाएं|연결 해제|Bağlantıyı Kes|切断(D)
Disk Capacity|Ёмкость диска|Місткість диска|Capacité du disque|Capacidad del disco|Capacidade de disco|Festplattenkapazität|Levyn kapasiteetti|Kapasitas Diska|磁盘容量|डिस्क क्षमता|디스크 용량|Disk Kapasitesi|ディスク容量
Displays|Дисплеи|Дисплеї|Écrans|Pantallas|Telas|Bildschirme|Näytöt|Layar|显示器|डिस्प्ले|디스플레이|Ekranlar|ディスプレイ
Do Not Disturb|Не беспокоить|Не турбувати|Ne pas déranger|No molestar|Não perturbe|Nicht stören|Älä häiritse|Jangan Ganggu|请勿打扰|परेशान न करें|방해 금지|Rahatsız Etme|おやすみモード
Dynamic workspaces|Динамические рабочие столы|Динамічні робочі простори|Espaces de travail dynamiques|Áreas de trabajo dinámicas|Espaços de trabalho dinâmicos|Dynamische Arbeitsflächen|Dynaamiset työtilat|Ruang kerja dinamis|动态工作区|गतिशील कार्यस्थान|동적 작업 공간|Devingen çalışma alanları|動的ワークスペース(D)
Eject|Извлечь|Витягнути|Éjecter|Expulsar|Ejetar|Auswerfen|Irrota|Keluarkan|弹出|निकालें|빼기|Çıkar|取り出し
Enable Animations|Включить анимацию|Увімкнути анімацію|Activer les animations|Activar animaciones|Habilitar animações|Animationen aktivieren|Käytä animaatioita|Aktifkan Animasi|启动动画|एनीमेशन सक्षम करें|애니메이션 사용|Canlandırmaları Etkinleştir|アニメーションを有効にする
Ethernet|||||||||||||
Eyesight Reminders|Напоминания для глаз|Нагадування для очей|Rappels pour les yeux|Recordatorios para la vista|Lembretes para a visão|Augenpausen|Silmien taukomuistutukset|Pengingat Mata|护眼提醒|नेत्र अनुस्मारक|눈 휴식 알림|Göz Hatırlatıcıları|目の休憩リマインダー
File History|История файлов|Журнал файлів|Historique des fichiers|Histórico de archivos|Histórico de arquivos|Dateichronik|Tiedostohistoria|Riwayat Berkas|文件历史(I)|फाइल इतिहास (i)|파일 사용 내역(I)|Dosya Geçmişi|ファイル履歴(I)
File History & Trash|История файлов и корзина|Журнал файлів та смітник|Historique des fichiers et corbeille|Histórico de archivos y papelera|Histórico de arquivos & lixeira|Dateichronik und Papierkorb|Tiedostohistoria ja roskakori|Riwayat Berkas dan Tempat Sampah|文件历史与回收站|फाइल इतिहास एवं रद्दी|파일 사용 내역 및 휴지통|Dosya Geçmişi ve Çöp|ファイルの履歴と削除
Filename|||||||||||||
Files|Файлы|Файли|Fichiers|Nautilus|Ficheiros|Dateien|Tiedostot|Berkas|文件|फाइल्स|파일|Dosyalar|ファイル
FindUserById|||||||||||||
Fixed number of workspaces|Постоянное количество рабочих столов|Незмінна кількість робочих просторів|Nombre fixe d’espaces de travail|Número fijo de áreas de trabajo|Número fixo de espaços de trabalho|Feste Anzahl von Arbeitsflächen|Kiinteä määrä työtiloja|Jumlah ruang kerja tetap|固定数量的工作区|कार्यस्थानों की तय संख्या|고정된 작업 공간 수|Sabit sayıda çalışma alanı|ワークスペースの数を指定する(F)
Formats|Форматы|Формати|Formats|Formatos|Formatos|Formate|Muotoilut|Format|格式(R)|प्रारूप (r)|형식(R)|Biçimler|フォーマット(F)
Full Name|Полное имя|Повне ім’я|Nom complet|Nombre completo|Nome completo|Vollständiger Name|Koko nimi|Nama Lengkap|全名|पूरा नाम|전체 이름|Tam Ad|氏名
GNOME Version|Версия GNOME|Версія GNOME|Version de GNOME|Versión de GNOME|Versão do GNOME|GNOME-Version|Gnomen versio|Versi GNOME|GNOME 版本|GNOME संस्करण|그놈 버전|GNOME Sürümü|GNOME のバージョン
Gateway|Шлюз|Шлюз|Passerelle|Puerta de enlace|Gateway|Gateway|Yhdyskäytävä|Gerbang|网关|गेटवे|게이트웨이|Ağ Geçidi|ゲートウェイ
General|Общие|Загальне|Général|General|Geral|Allgemein|Yleiset|Umum|常规|सामान्य|일반|Genel|全般
GetAllAccessPoints|||||||||||||
GetDevices|||||||||||||
GetManagedObjects|||||||||||||
GetProfiles|||||||||||||
Graphics|Графика|Графіка|Carte graphique|Gráficos|Gráficos|Grafik|Grafiikka|Grafik|显卡|चित्रोपमा|그래픽|Grafik|グラフィック
Grayscale|Оттенки серого|Відтінки сірого|Niveaux de gris|Escala de grises|Escala de cinza|Graustufen|Harmaasävy|Skala Abu-abu|灰度|ग्रेस्केल|흑백|Gri Tonlama|グレースケール
Green|Зелёный|Зелений|Vert|Verde|Verde|Grün|Vihreä|Hijau|绿色|हरा|녹색|Yeşil|緑
HTTP Proxy|HTTP-прокси|HTTP-проксі|Serveur mandataire HTTP|Proxy para HTTP|Proxy HTTP|HTTP-Proxy|HTTP-välityspalvelin|Proksi HTTP|HTTP 代理|HTTP प्रॉक्सी|HTTP 프록시|HTTP Vekili|HTTP プロキシ(H)
Hardware Model|Модель оборудования|Модель обладнання|Modèle du matériel|Modelo de hardware|Modelo do hardware|Hardware-Modell|Laitemalli|Model Perangkat Keras|硬件型号|हार्डवेयर मॉडल|하드웨어 모델|Donanım Modeli|ハードウェアモデル
Hearing|Слух|Слухання|Audition|Audición|Audição|Hören|Kuuleminen|Pendengaran|听觉(H)|सुनना (H)|듣기(H)|İşitme|聞く
Hidden Network|Скрытая сеть|Прихована мережа|Réseau masqué|Red oculta|Rede oculta|Verstecktes Netzwerk|Piilotettu verkko|Jaringan Tersembunyi|隐藏网络|छिपा नेटवर्क|숨겨진 네트워크|Gizli Ağ|非公開ネットワーク
High Contrast|Высокая контрастность|Висока контрастність|Contraste élevé|Contraste alto|Alto contraste|Hoher Kontrast|Korkea kontrasti|Kontras Tinggi|高对比度|उच्च विषमता|고대비|Yüksek Karşıtlık|ハイコントラスト
High contrast on or off|Включить или выключить высокую контрастность|Увімкнути або вимкнути високий контраст|Activer ou désactiver le contraste élevé|Contraste alto activado o desactivado|Ativar ou desativar o alto contraste|Hohen Kontrast ein-/ausschalten|Korkea kontrasti päälle/pois|Nyalakan atau matikan kontras tinggi|高对比度开关|उच्च वैषम्य चालू या बंद|고대비 켜거나 끄기|Yüksek karşıtlık açık ya da kapalı|ハイコントラストのオン/オフを切り替える
Home folder|Домашняя папка|Домівка|Dossier personnel|Carpeta personal|Pasta pessoal|Persönlicher Ordner|Kotikansio|Folder rumah|主目录|गृह फोल्डर|내 폴더|Ev klasörü|ホームフォルダー
Hot Corner|Горячий угол|Гарячий кут|Coin actif|Esquina activa|Canto ativo|Funktionale Ecke|Aktivointikulma|Pojok Panas|热区(H)|हॉट कॉर्नर (H)|구석 누르기(H)|Sıcak Köşe|ホットコーナー(H)
Hover Click|Нажатие при наведении|Клацання під час наведення|Clic par survol|Pulsación al pasar por encima|Clique flutuante|Schwebe-Klick|Napsautus kohdistamalla|Klik Mengambang|悬停点击(H)|होवर क्लिक (H)|자동 누르기(H)|Üzerindeyken Tıklama|ホバークリック(H)
Hum|Гул|Гудіння|Hum|Hum|Zumbido|Summen|Hyräily|Hum|哼唱|गुंजन|허밍|Vız|ハム
IP Address|IP-адрес|IP-адреса|Adresse IP|Dirección IP|Endereço IP|IP-Adresse|IP-osoite|Alamat IP|IP 地址|IP पता|IP 주소|IP Adresi|IPアドレス
Import Profile…|Импортировать профиль…|Імпортувати профіль…|Importer un profil…|Importar perfil…|Importar perfil…|Profil importieren…|Tuo profiili…|Impor Profil…|导入配置文件…|प्रोफ़ाइल आयात करें…|프로파일 가져오기…|Profil İçe Aktar…|プロファイルを読み込む…
Include apps from the current workspace only|Включать приложения только с текущего рабочего стола|Включити лише програми з поточного робочого простору|Inclure les applications de l’espace de travail actuel uniquement|Incluir aplicaciones sólo del área de trabajo actual|Incluir aplicativos somente do espaço de trabalho atual|Anwendungen nur von der aktuellen Arbeitsfläche anzeigen|Sisällytä sovellukset vain nykyisestä työtilasta|Sertakan aplikasi dari ruang kerja saat ini saja|仅包括当前工作空间中的应用(C)|केवल वर्तमान कार्यस्थान से ऐप्स शामिल करें (c)|현재 작업 공간의 앱만 포함(C)|Yalnızca geçerli çalışma alanından uygulamaları içer|現在のワークスペースのアプリのみ
Increase text size|Увеличить размер текста|Збільшити розмір тексту|Augmenter la taille du texte|Aumentar el tamaño del texto:|Aumentar o tamanho do texto|Schrift vergrößern|Suurenna tekstin kokoa|Perbesar ukuran teks|增大文本字号|पाठ आकार बढ़ाएं|글자 크기 늘이기|Yazıyı büyüt|文字サイズを拡大
Input|Вход|Вхід|Entrée|Entrada|Entrada|Eingang|Sisääntulo|Masukan|输入|इनपुट|입력|Girdi|入力
Input Device|Устройство входа|Пристрій введення|Périphérique d’entrée|Dispositivo de entrada|Dispositivos de entrada|Eingabegerät|Sisääntulolaite|Perangkat Masukan|输入设备(I)|इनपुट उपकरण (I)|입력 장치(I)|Girdi Aygıtı|入力デバイス
Input Sources|Источники ввода|Джерела введення|Sources de saisie|Fuente de entrada|Fontes de entrada|Eingabequellen|Syötelähteet|Sumber Masukan|输入源|इनपुट स्रोत|입력 소스|Girdi Kaynakları|入力ソース
Input Volume|Входная громкость|Вхідна гучність|Volume d’entrée|Volumen de entrada|Volume de entrada|Eingabelautstärke|Sisääntulon äänenvoimakkuus|Volume Masukan|输入音量(N)|इनपुट आवाज़ (n)|입력 음량(N)|Girdi Sesi|入力音量
Interface|||||||||||||
Kernel Version|Версия ядра|Версія ядра|Version du noyau|Verificación del núcleo|Verificação do kernel|Kernel-Version|Ytimen versio|Versi Kernel|内核版本|कर्नेल संस्करण|커널 버전|Çekirdek Sürümü|カーネルのバージョン
KeyListEntry|||||||||||||
Keyboard|Клавиатура|Клавіатура|Clavier|Teclado|Teclado|Tastatur|Näppäimistö|Papan Ketik|键盘|कीबोर्ड|키보드|Klavye|キーボード
Keyboard Shortcuts|Комбинации клавиш|Клавіатурні скорочення|Raccourcis clavier|Atajos del teclado|Atalhos de teclado|Tastenkombinationen|Pikanäppäimet|Tombol Pintas|键盘快捷键|कीबोर्ड शॉर्टकट|키보드 바로 가기|Klavye Kısayolları|キーボードショートカット
Language|Язык|Мова|Langue|Idioma|Idioma|Sprache|Kieli|Bahasa|语言|भाषा|언어|Dil|言語
Large|Увеличенный|Великий|Grand|Grande|Grande|Groß|Suuri|Besar|大|बड़ा|크게|Büyük|大
Large Text|Крупный текст|Більший текст|Grand texte|Texto grande|Texto grande|Große Schrift|Suuri tekstin koko|Teks Besar|大号文本|बड़ा पाठ|큰 글자|Büyük Yazı|大きな文字
Launch calculator|Запустить калькулятор|Запустити калькулятор|Démarrer la calculatrice|Lanzar la calculadora|Calculadora|Taschenrechner öffnen|Käynnistä laskin|Luncurkan kalkulator|启动计算器|कैलकुलेटर प्रारंभ करें|계산기 실행|Hesap makinesini çalıştır|電卓を起動
Launch email client|Запустить клиент эл. почты|Запустити поштовий клієнт|Démarrer le client de messagerie|Lanzar el cliente de correo-e|Cliente de correio eletrónico|E-Mail-Programm öffnen|Käynnistä sähköpostisovellus|Luncurkan klien surel|启动邮件客户端|ई-मेल क्लाइंट प्रारंभ करें|전자메일 읽기 실행|E-posta istemcisini çalıştır|メールクライアントを起動
Launch help browser|Запустить справочный браузер|Запустити переглядача довідки|Démarrer le navigateur d’aide|Lanzar el visor de ayuda|Navegador de ajuda|Hilfe-Browser starten|Käynnistä ohjeselain|Tampilkan layar bantuan|启动帮助浏览器|मदद ब्राउज़र प्रारंभ करें|도움말 보기 실행|Yardım tarayıcısını çalıştır|ヘルプブラウザーを起動
Launch media player|Запустить медиапроигрыватель|Запустити програвач|Démarrer le lecteur multimédia|Lanzar el reproductor multimedia|Iniciar o reprodutor multimédia|Medien-Wiedergabe öffnen|Käynnistä mediasoitin|Luncurkan pemutar media|启动媒体播放器|मीडिया प्लेयर प्रारंभ करें|미디어 플레이어 실행|Ortam oynatıcısını çalıştır|メディアプレーヤーを起動
Launch web browser|Запустить веб-браузер|Запустити переглядача тенет|Démarrer le navigateur web|Lanzar navegador web|Navegador Web|Webbrowser starten|Käynnistä internetselain|Tampilkan peramban web|启动网页浏览器|वेब ब्राउज़र प्रारंभ करें|웹 브라우저 실행|Web tarayıcısını çalıştır|ウェブブラウザーを起動
Launchers|Запуск приложений|Пускач|Lanceurs|Lanzadores|Iniciadores|Starter|Käynnistimet|Peluncur|启动器|लांचर|실행 아이콘|Başlatıcılar|ランチャー
Left|Влево|Ліворуч|Gauche|Izquierda|Esquerda|Links|Vasen|Kiri|左对齐(L)|Left|왼쪽 화살표|Sol|左寄せ(L)
Left Alt|Левый Alt|Ліва Alt|Alt gauche|Alt izquierdo|Alt esquerdo|Linke Alt-Taste|Vasen Alt|Alt Kiri|左Alt键|बायां Alt|왼쪽 Alt|Sol Alt|左 Alt
Less Warm|Менее тёплый|Холодніше|Moins chaud|Menos cálido|Menos quente|Kühler|Vähemmän lämpöä|Kurang Hangat|减少暖色|कम गर्म|덜 따뜻하게|Daha Az Sıcak|薄い暖色
Locate Pointer|Обнаружить курсор|Знаходити вказівник миші|Localiser le pointeur|Localizar puntero|Localizar ponteiro|Mauszeiger finden|Paikanna kohdistin|Temukan Penunjuk|定位指针(L)|सूचक खोजें (L)|포인터 찾기(L)|İmlecin Yerini Sapta|ポインターの位置確認(L)
Location|Расположение|Адреса|Emplacement|Lugar|Localização|Standort|Sijainti|Lokasi|位置|स्थान|위치|Konum|場所
Location Services|Службы определения местоположения|Служби розташування|Services de localisation|Servicios de ubicación|Serviços de localização|Ortungsdienste|Sijaintipalvelut|Layanan Lokasi|定位服务|स्थान सेवाएं (L)|위치 정보 서비스(L)|Konum Hizmetleri|位置情報サービス(L)
Lock Screen Notifications|Уведомления на экране блокировки|Сповіщення на екрані блокування|Notifications sur l’écran verrouillé|Notificaciones en la pantalla de bloqueo|Notificações na tela de bloqueio|Benachrichtigungen auf dem Sperrbildschirm|Lukitusnäytön ilmoitukset|Notifikasi Layar Kunci|锁屏通知|लॉक स्क्रीन सूचनाएँ|잠금 화면 알림|Kilit Ekranı Bildirimleri|ロック画面の通知
Lock screen|Заблокировать экран|Заблокувати екран|Verrouiller l’écran|Bloquear la pantalla|Bloquear ecrã|Bildschirm sperren|Lukitse näyttö|Kunci layar|锁定屏幕|लॉक स्क्रीन|화면 잠그기|Ekranları kilitle|画面をロック
Log out|Выйти|Вийти|Se déconnecter|Cerrar la sesión|Terminar sessão|Abmelden|Kirjaudu ulos|Log keluar|注销|लॉग आउट|로그아웃|Oturumu kapat|ログアウト
Lookup|||||||||||||
MAC Address|MAC-адрес|Адреса MAC|Adresse MAC|Dirección MAC|Endereço MAC|MAC-Adresse|MAC-osoite|Alamat MAC|MAC 地址(M)|MAC पता|MAC 주소|MAC Adresi|MAC アドレス(M)
Mail|Почта|Пошта|Courriel|Correo|E-mail|E-Mail|Sähköposti|Surel|邮件|मेल|메일|E-posta|メール
MakeProfileDefault|||||||||||||
Manual|Вручную|Вручну|Manuel|Manual|Manual|Manuell|Käsin|Manual|手动|हस्तचालित|수동|Elle|手動
Media Sharing|Общий доступ к медиа|Оприлюднення матеріалів|Partage de médias|Compartición multimedia|Compartilhamento de mídia|Medienfreigabe|Mediajako|Berbagi Pakai Media|媒体共享|मीडिया साझाकरण|미디어 공유|Ortam Paylaşımı|メディア共有
Medium|Средний|Середній|Moyenne|Media|Média|Medium|Tavallinen|Sedang|中|मध्यम|중간|Orta|普通
MemTotal:\s*(\d+)|||||||||||||
Memory|Память|Пам'ять|Mémoire|Memoria|Memória|Speicher|Muisti|Memori|内存|मेमोरी|메모리|Bellek|メモリ
Menu Key|Клавиша меню|Кнопка меню|Touche Menu|Tecla de menú|Tecla Menu|Menü-Taste|Valikkonäppäin|Tombol Menu|菜单键|मेनू कुंजी|메뉴 키|Menü Tuşu|メニューキー
Metered Connection|Лимитное подключение|Лімітне з’єднання|Connexion limitée|Conexión medida|Conexão limitada|Getaktete Verbindung|Maksullinen yhteys|Koneksi Berkuota|按流量计费的连接|सीमित डेटा कनेक्शन|데이터 통신 연결|Kotalı Bağlantı|従量制接続
Microphone|Микрофон|Мікрофон|Microphone|Micrófono|Microfone|Mikrofon|Mikrofoni|Mikrofon|麦克风|माइक्रोफोन|마이크|Mikrofon|マイク
Microphone mute/unmute|Включить/выключить микрофон|Вимикання/вмикання мікрофона|Couper/activer le micro|Silenciar o no el micrófono|Emudecer/desemudecer o microfone|Mikrofon einschalten/ausschalten|Mikrofonin mykistys päällä/pois|Mikrofon bisu/suarakan|麦克风静音/取消静音|माइक्रोफोन मूक/अमूक|마이크 묵음/해제|Mikrofon kapat/aç|マイクのミュートを切り替える
Middle|Средняя|Середня|Milieu|Central|Meio|Mitte|Keski|Tengah|中键|मध्य|가운데|Orta|中央
Model|Модель|Модель|Modèle|Modelo|Modelo|Modell|Malli|Model|型号|मॉडल|모델|Model|型式
Model:\s*(.+)|||||||||||||
More Warm|Более тёплый|Тепліше|Plus chaud|Más cálido|Mais quente|Wärmer|Enemmän lämpöä|Lebih Hangat|增加暖色|अधिक गर्म|더 따뜻하게|Daha Sıcak|濃い暖色
Mouse|Мышь|Миша|Souris|Ratón|Mouse|Maus|Hiiri|Tetikus|鼠标|माउस|마우스|Fare|マウス
Mouse & Touchpad|Мышь и тачпад|Миша і тачпад|Souris et pavé tactile|Ratón y touchpad|Mouse e touchpad|Maus und Touchpad|Hiiri ja kosketuslevy|Tetikus & Touchpad|鼠标和触摸板|माउस और टचपैड|마우스 및 터치패드|Fare ve Dokunmatik Yüzey|マウスとタッチパッド
Mouse Acceleration|Ускорение мыши|Прискорення миші|Accélération de la souris|Aceleración del ratón|Aceleração do mouse|Zeigerbeschleunigung|Hiiren kiihdytys|Akselerasi Tetikus|鼠标加速(A)|माउस त्वरण (A)|마우스 가속(A)|Fare Hızlandırması|マウスの加速
Mouse Keys|Клавиши мыши|Клавіші миші|Touches de la souris|Teclas del ratón|Teclas do mouse|Tastaturmaus|Hiirinäppäimet|Tombol Tetikus|鼠标按键|माउस कुंजियां|마우스 키|Fare Tuşları|マウスキー
Move Down|Опустить|Пересунути вниз|Descendre|Bajar|Mover abaixo|Nach unten verschieben|Siirrä alas|Turun|下移|नीचे जाएं|아래로 이동|Aşağı Taşı|下へ
Move Up|Поднять|Перемістити вгору|Remonter|Subir|Mover acima|Nach oben verschieben|Siirrä ylös|Naik|上移|ऊपर जाएं|위로 이동|Yukarı Taşı|上へ
Movement Reminders|Напоминания о разминке|Нагадування про рух|Rappels pour bouger|Recordatorios de movimiento|Lembretes de movimento|Bewegungserinnerungen|Liikuntamuistutukset|Pengingat Gerak|活动提醒|गतिविधि अनुस्मारक|움직임 알림|Hareket Hatırlatıcıları|運動リマインダー
Multitasking|Многозадачность|Багатозадачність|Multitâche|Multitarea|Multitarefa|Multitasking|Moniajo|Multitugas|多任务|मल्टीटास्किंग|멀티태스킹|Çoklu Görev|マルチタスク
Music|Музыка|Музика|Musique|Música|Música|Musik|Musiikki|Musik|音乐|संगीत|음악|Müzik|音楽
NM|||||||||||||
NONE|||||||||||||
Name|Имя|Назва|Nom|Nombre|Nome|Name|Nimi|Nama|名称|नाम|이름|Ad|名前
Natural|Естественное|Природний|Naturelle|Natural|Natural|Natürlich|Luonnollinen|Alami|自然(N)|स्वाभाविक (N)|뒤바뀐 방식(N)|Doğal|ナチュラル
Natural Scrolling|Естественная прокрутка|Природне гортання|Défilement naturel|Desplazamiento natural|Rolagem natural|Natürlicher Bildlauf|Luonnollinen vieritys|Pengguliran Alami|自然滚动|प्राकृतिक स्क्रॉलिंग|자연스러운 스크롤|Doğal Kaydırma|ナチュラルスクロール
Network|Сеть|Мережа|Réseau|Red|Rede|Netzwerk|Verkko|Jaringan|网络|नेटवर्क|네트워크|Ağ|ネットワーク
Network Proxy|Сетевой прокси|Проксі-сервер мережі|Serveur mandataire|Proxy de la red|Proxy de rede|Netzwerk-Proxy|Verkon välityspalvelin|Proksi Jaringan|网络代理(N)|नेटवर्क प्रॉक्सी (N)|네트워크 프록시(N)|Ağ Vekili|ネットワークプロキシ
Never|Никогда|Ніколи|Jamais|Nunca|Nunca|Nie|Ei koskaan|Tak pernah|从不|कभी नहीं|안 함|Asla|しない
Next track|Следующая дорожка|Наступна доріжка|Piste suivante|Siguiente pista|Faixa seguinte|Nächster Titel|Seuraava kappale|Trek selanjutnya|下一曲目|अगला ट्रैक|다음 트랙|Sonraki parça|次のトラック
Night Light|Ночной свет|Нічне світло|Mode nuit|Luz nocturna|Luz noturna|Nachtmodus|Yövalo|Cahaya Malam|夜灯|रात्रि प्रकाश|야간 모드|Gece Işığı|夜間モード
Nothing|Ничего не делать|Нічого|Rien|Nada|Nenhum|Nichts|Ei mitään|Bukan apapun|不处理|कुछ नहीं|아무것도 하지 않기|Hiçbir şey|なにもしない
Notification Popups|Всплывающие уведомления|Спливні сповіщення|Fenêtres de notification|Notificaciones emergentes|Pop-ups de notificação|Benachrichtigungs-Popups|Ponnahdusilmoitukset|Popup Notifikasi|通知弹窗|सूचना पॉपअप|알림 팝업|Açılır Bildirimler|通知ポップアップ
Notifications|Уведомления|Сповіщення|Notifications|Notificaciones|Notificações|Benachrichtigungen|Ilmoitukset|Notifikasi|通知|सूचनाएँ|알림|Bildirimler|通知
Number of Workspaces|Количество рабочих столов|Кількість робочих просторів|Nombre d’espaces de travail|Número de áreas de trabajo|Número de áreas de trabalho|Anzahl der Arbeitsflächen|Työtilojen määrä|Cacah ruang kerja|工作空间数量(N)|कार्यस्थलों की संख्या (N)|작업 공간 개수(N)|Çalışma Alanı Sayısı|ワークスペースの数(N)
OK|OK|Гаразд|Valider|Aceptar|OK|OK|OK|Ok|确定(O)|ठीक है (O)|확인(O)|Tamam|OK(O)
OS Type|Тип ОС|Тип ОС|Type de système d’exploitation|Tipo de SO|Tipo do SO|Typ des Betriebssystems|Käyttöjärjestelmän tyyppi|Tipe Sistem Operasi|操作系统类型|OS प्रकार|운영 체제 종류|İşletim Sistemi Türü|OS の種類
Off|Выкл.|Вимк.|Désactivé|Desactivado|Desligado|Aus|Pois|Mati|关|बंद|끔|Kapalı|オフ
On|Вкл.|Увімк.|Activé|Activado|Ligado|Ein|Päällä|Nyala|开|चालू|켬|Açık|オン
Online Accounts|Сетевые учётные записи|Облікові записи в мережі|Comptes en ligne|Cuentas en línea|Contas on-line|Online-Konten|Verkkotilit|Akun Daring|在线账户|ऑनलाइन खाते|온라인 계정|Çevrimiçi Hesaplar|オンラインアカウント
Open|Открыть|Відкрити|Ouvrir|Abrir|Abrir|Öffnen|Avaa|Buka|打开(O)|खोलें (O)|열기(O)|Aç|開く
Operating System|Операционная система|Операційна система|Système d’exploitation|Sistema operativo|Sistema operacional|Betriebssystem|Käyttöjärjestelmä|Sistem Operasi|操作系统|ऑपरेटिंग सिस्टम|운영체제|İşletim Sistemi|オペレーティングシステム
Orange|Оранжевый|Жовтогарячий|Orange|Naranja|Laranja|Orange|Oranssi|Oranye|橙色|नारंगी|주황|Turuncu|オレンジ
Other|Другой|Інше|Autre|Otra|Outro|Weitere|Muu|Lainnya|其他|अन्य|기타|Diğer|その他
Output|Выход|Вивід|Sortie|Salida|Saída|Ausgabe|Ulostulo|Keluaran|输出|आउटपुट|출력|Çıktı|出力
Output Device|Устройство выхода|Пристрій відтворення|Périphérique de sortie|Dispositivo de salida|Dispositivos de saída|Ausgabegerät|Ulostulolaite|Perangkat Keluaran|输出设备(O)|आउटपुट उपकरण (O)|출력 장치(O)|Çıktı Aygıtı|出力デバイス
Output Volume|Выходная громкость|Вихідна гучність|Volume de sortie|Volumen de salida|Volume de saída|Ausgabelautstärke|Ulostulon äänenvoimakkuus|Volume Keluaran|输出音量(U)|आउटपुट आवाज़ (u)|출력 음량(U)|Çıktı Sesi|出力音量
Over-Amplification|Сверхусиление|Надпідсилення|Suramplification|Sobreamplificación|Superamplificação|Übersteuerung|Ylivahvistus|Penguatan Berlebih|音量增强|अति-प्रवर्धन|과증폭|Aşırı Yükseltme|過剰増幅
Overview Shortcut|Комбинация клавиш для входа в меню Обзор|Клавіша, щоб відкрити Огляд|Raccourci d’aperçu|Vista general de los atajos|Atalho da Vista Geral|Tastenkürzel für Übersicht|Yleisnäkymän pikanäppäin|Ikhtisar Pintasan|概览视图快捷键|अवलोकन शॉर्टकट|바로 가기 키 개요|Kısayollara Genel Bakış|アクティビティ画面のショートカット
Pair|||||||||||||
Paired||||Emparejado|||||||||
Password|Пароль|Пароль|Mot de passe|Contraseña|Senha|Passwort|Salasana|Kata Sandi|密码|पासवर्ड|암호|Parola|パスワード
Pause playback|Приостановить воспроизведение|Призупинити відтворення|Mettre en pause|Pausar la reproducción|Pausar a reprodução|Wiedergabe unterbrechen|Keskeytä toisto|Jeda memutar|暂停播放|प्लेबैक विरामित करें|재생 일시 중지|Oynatmayı beklet|再生を一時停止
Per-Window Input Sources|Своя раскладка для каждого окна|Окрема розкладка для кожного вікна|Source de saisie par fenêtre|Fuente de entrada por ventana|Fonte de entrada por janela|Eingabequelle je Fenster|Ikkunakohtainen syöttölähde|Sumber Input per Jendela|每个窗口单独输入源|हर विंडो का अलग इनपुट स्रोत|창별 입력 소스|Pencereye Özel Giriş Kaynağı|ウィンドウごとの入力ソース
Performance|Производительный|Швидкодія|Performance|Rendimiento|Desempenho|Leistung|Suorituskyky|Performa|性能|प्रदर्शन|성능|Başarım|パフォーマンス
Permissions|Разрешения|Права доступу|Permissions|Permisos|Permissões|Berechtigungen|Oikeudet|Izin|权限|अनुमतियां|권한|İzinler|アクセス権
Photos|Фотографии|Світлини|Photos|Fotos|Fotos|Fotos|Valokuvat|Foto|照片|फ़ोटो|사진|Fotoğraflar|写真
Pictures|Изображения|Зображення|Images|Imágenes|Imagens|Bilder|Kuvat|Gambar|图片|चित्र|사진|Resimler|画像
Pink|Розовый|Рожевий|Rose|Rosa|Rosa|Rosa|Pinkki|Merah Muda|粉色|गुलाबी|분홍|Pembe|ピンク
Play (or play/pause)|Воспроизвести (или воспроизвести/приостановить)|Грати (або грати/зупинити)|Lire (ou lire/suspendre)|Reproducir (o reproducir/pausar)|Reproduzir (ou reproduzir/pausar)|Wiedergabe (bzw. Wiedergabe/Unterbrechen)|Soita (tai tauko)|Putar (atau putar/istirahat)|播放（或播放/暂停）|बजाएं (या बजाएं/ठहरें)|재생(또는 재생/일시 중지)|Oynat (ya da oynat/beklet)|再生 (あるいは再生/一時停止)
Pointer Speed|Скорость курсора|Покажчик швидкості|Vitesse du pointeur|Velocidad del puntero|Velocidade do cursor|Zeigergeschwindigkeit|Osoittimen nopeus|Laju Penunjuk|指针速度|सूचक गति (i)|포인터 속도|İmleç Hızı|ポインターの速度
Pointing & Clicking|Наведение и нажатие|Вказування та натискання|Pointage et clic de souris|Apuntar y pulsar|Apontamento e clique|Zeigen und Klicken|Kohdistaminen ja napsauttaminen|Menunjuk & Mengklik|指向和点击|इंगित और क्लिक|마우스 이동 및 누르기|İmleme ve Tıklama|ポイントとクリック
Port|Порт|Порт|Port|Puerto|Porta|Port|Portti|Port|端口(P)|पोर्ट (P)|포트(P)|Bağlantı Noktası|ポート
Power|Электропитание|Живлення|Énergie|Energía|Energia|Energie|Virta|Daya|电源|पावर|전원|Güç|電源
Power Button Behavior|Действие кнопки питания устройства|Поведінка кнопки живлення|Action du bouton d’extinction|Comportamiento del botón de encendido|Comportamento do botão de energia|Auswirkung des Einschaltknopfs|Virtapainikkeen toiminto|Perilaku Tombol Daya|电源按钮行为(W)|पावर बटन व्यवहार (w)|전원 단추 동작(W)|Güç Düğmesi Davranışı|電源ボタンの挙動(W)
Power Mode|Режим питания|Режим живлення|Mode puissance|Modo de energía|Modo de energia|Energiemodus|Tehotila|Mode Daya|性能模式|ऊर्जा मोड|전원 모드|Güç Kipi|電源モード
Power Off|Выключить|Вимкнути|Éteindre|Apagar|Desligar|Ausschalten|Sammuta|Matikan|关机|बंद करें|컴퓨터 끄기|Gücü Kapat|電源オフ
Power Saver|Энергосберегающий|Заощадження|Économie d’énergie|Ahorro de energía|Economia de energia|Energie sparen|Virransäästö|Penghemat Daya|节电|ऊर्जा बचत|전기 절약|Güç Tutumu|省電力
Power Saving|Энергосбережение|Заощадження енергії|Économie d’énergie|Ahorro de energía|Economia de energia|Energiesparen|Virransäästö|Penghematan Daya|节电|ऊर्जा बचत|전기 절약|Güç Tutumu|省電力
Powered|||||||||||||
Press the new shortcut|Нажмите новое сочетание клавиш|Натисніть нове сполучення клавіш|Appuyez sur le nouveau raccourci|Pulsa el nuevo atajo|Pressione o novo atalho|Neues Tastenkürzel drücken|Paina uutta pikanäppäintä|Tekan pintasan baru|请按下新快捷键|नया शॉर्टकट दबाएँ|새 단축키를 누르세요|Yeni kısayola basın|新しいショートカットを押してください
Previous track|Предыдущая дорожка|Попередня доріжка|Piste précédente|Pista anterior|Faixa anterior|Vorheriger Titel|Edellinen kappale|Trek sebelumnya|上一曲目|पिछला ट्रैक|이전 트랙|Önceki parça|前のトラック
Primary Button|Основная кнопка|Основна кнопка|Bouton principal|Botón primario|Botão primário|Primäre Taste|Ensisijainen painike|Tombol primer|主按键|प्राथमिक बटन|기본 단추|Birincil Düğme|主ボタン
Printer|Принтер|Принтер|Imprimante|Impresora|Impressora|Drucker|Tulostin|Pencetak|打印机|प्रिंटर|프린터|Yazıcı|プリンター
PrinterAdd|||||||||||||
PrinterDelete|||||||||||||
PrinterSetAcceptJobs|||||||||||||
PrinterSetEnabled|||||||||||||
Printers|Принтеры|Принтери|Imprimantes|Impresoras|Impressoras|Drucker|Tulostimet|Pencetak|打印机|प्रिंटर|프린터|Yazıcılar|プリンター
Privacy & Security|Конфиденциальность и безопасность|Приватність і безпека|Confidentialité et sécurité|Privacidad y seguridad|Privacidade e segurança|Datenschutz und Sicherheit|Yksityisyys ja turvallisuus|Privasi & Keamanan|隐私与安全|गोपनीयता और सुरक्षा|개인정보 및 보안|Gizlilik ve Güvenlik|プライバシーとセキュリティ
Processor|Процессор|Процесор|Processeur|Procesador|Processador|Prozessor|Suoritin|Prosesor|处理器|प्रोसेसर|프로세서|İşlemci|プロセッサー
Profiles|||||||||||||
Proxy|Прокси|Проксі|Serveur mandataire|Proxy|Proxy|Proxy|Välityspalvelin|Proksi|代理(P)|प्रॉक्सी (P)|프록시(P)|Vekil Sunucu|プロキシ
Purple|Фиолетовый|Пурпуровий|Violet|Morado|Roxo|Violett|Violetti|Ungu|紫色|बैंगनी|보라|Mor|紫
Red|Красный|Червоний|Rouge|Rojo|Vermelho|Rot|Punainen|Merah|红色|लाल|빨강|Kırmızı|赤
Region & Language|Регион и язык|Регіон та мова|Pays et langue|Región e idioma|Região & idioma|Region und Sprache|Alue ja kielet|Wilayah & Bahasa|区域与语言|क्षेत्र और भाषा|지역 및 언어|Bölge ve Dil|地域と言語
Remote Desktop|Удаленный рабочий стол|Віддалена стільниця|Bureau distant|Escritorio remoto|Área de trabalho remota|Bildschirmfreigabe|Etätyöpöytä|Destop Jauh|远程桌面(R)|रिमोट डेस्कटॉप|원격 데스크톱|Uzak Masaüstü|リモートデスクトップ
Remove|Удалить|Видалити|Supprimer|Eliminar|Remover|Entfernen|Poista|Hapus|移除|हटाएँ|제거|Kaldır|削除
Repeat Keys|Автоповтор клавиш|Повторення клавіш|Répétition des touches|Repetición de teclas|Repetição de teclas|Tastenwiederholung|Toistonäppäimet|Pengulangan Tombol|重复键(E)|कुंजी दोहराएं (R)|반복 키(R)|Tuş Yinelemesi|リピートキー(E)
RequestScan|||||||||||||
Reset|Сбросить|Скинути|Réinitialiser|Reiniciar|Repor|Zurücksetzen|Tyhjennä|Reset|重置(R)|रीसेट (R)|초기화(R)|Sıfırla|リセット
Reset All…|Сбросить все…|Скасувати всі зміни…|Tout réinitialiser…|Restablecer todo…|Repor tudo…|Alles zurücksetzen …|Palauta kaikki oletusasetukset…|Atur Ulang Semua…|全部重置(R)…|सभी रीसेट करें (R)…|모두 초기화(R)…|Tümünü Sıfırla…|すべてリセット…
Resolution|Разрешение|Роздільність|Résolution|Resolución|Resolução|Auflösung|Tarkkuus|Resolusi|分辨率|रिज़ॉल्यूशन|해상도|Çözünürlük|解像度
Right|Вправо|Праворуч|Droite|Derecha|Direita|Rechts|Oikea|Kanan|右对齐(R)|Right|오른쪽 화살표|Sağ|右寄せ(R)
Right Alt|Правый Alt|Права Alt|Alt droit|Alt derecho|Alt direito|Rechte Alt-Taste|Oikea Alt|Alt Kanan|右Alt键|दायां Alt|오른쪽 Alt|Sağ Alt|右 Alt
Right Ctrl|Правый Ctrl|Права Ctrl|Ctrl droit|Ctrl derecho|Ctrl direito|Rechte Strg-Taste|Oikea Ctrl|Ctrl Kanan|右Ctrl键|दायां Ctrl|오른쪽 Ctrl|Sağ Ctrl|右 Ctrl
RsnFlags|||||||||||||
Run in Background|Запуск в фоновом режиме|Запустити на фоні|Exécuter en arrière-plan|Ejecutar en segundo plano|Executar em segundo plano|Im Hintergrund ausführen|Suorita taustalla|Jalankan di Latar Belakang|后台运行(R)|पृष्ठभूमि में चलाएं (R)|백그라운드에서 실행(R)|Arka Planda Çalış|バックグラウンドで実行
Saved Networks|Сохранённые сети|Збережені мережі|Réseaux enregistrés|Redes guardadas|Redes salvas|Gespeicherte Netzwerke|Tallennetut verkot|Jaringan Tersimpan|已保存的网络|सहेजे गए नेटवर्क|저장된 네트워크|Kayıtlı Ağlar|保存済みネットワーク
Scale|Масштаб|Масштаб|Échelle|Escala|Escala|Skalierung|Skaalaus|Skala|缩放|स्केल|배율|Ölçek|拡大縮小
Screen Blank|Выключение экрана|Вимикання екрана|Écran noir|Apagar la pantalla|Apagar a tela|Bildschirm ausschalten|Tyhjä näyttö|Pengosongan Layar|息屏(B)|खाली स्क्रीन (B)|검은 화면(B)|Ekranı Kapat|画面のブランク(B)
Screen Keyboard|Экранная клавиатура|Екранна клавіатура|Clavier visuel|Teclado en pantalla|Teclado na tela|Bildschirmtastatur|Näyttönäppäimistö|Papan Tik di Layar|屏幕键盘|स्क्रीन कुंजीपट|화면 키보드|Ekran Klavyesi|スクリーンキーボード
Screen Limits|Ограничения экранного времени|Обмеження екранного часу|Limites d’écran|Límites de pantalla|Limites de tela|Bildschirmzeitlimits|Ruutuajan rajat|Batas Layar|屏幕限制|स्क्रीन सीमाएँ|화면 제한|Ekran Sınırları|画面の制限
Screen Lock|Блокировка экрана|Блокування екрана|Verrouillage de l’écran|Bloqueo de pantalla|Tela de bloqueio|Bildschirmsperre|Näytön lukitus|Kunci Layar|锁屏|स्क्रीन लॉक|화면 잠금|Ekran Kilidi|画面ロック
Screen Reader|Экранный диктор|Читання з екрану|Lecteur d’écran|Lector de pantalla|Leitor de tela|Bildschirmleser|Näytönlukija|Pembaca Layar|屏幕阅读器|स्क्रीन वाचक|화면 읽기|Ekran Okuyucu|スクリーンリーダー
Screen Time|Экранное время|Екранний час|Temps d’écran|Tiempo de pantalla|Tempo de tela|Bildschirmzeit|Ruutuaika|Waktu Layar|屏幕时间|स्क्रीन समय|화면 시간|Ekran Süresi|スクリーンタイム
Screen Time Limit|Лимит экранного времени|Ліміт екранного часу|Limite de temps d’écran|Límite de tiempo de pantalla|Limite de tempo de tela|Bildschirmzeitlimit|Ruutuaikaraja|Batas Waktu Layar|屏幕时间限制|स्क्रीन समय सीमा|화면 시간 제한|Ekran Süresi Sınırı|画面時間の制限
Screen Turns Off|Выключение экрана|Екран вимикається|Extinction de l’écran|Se apaga la pantalla|O ecrã desliga-se em|Bildschirm schaltet ab|Näyttö sammuu|Layar Dimatikan|屏幕关闭|स्क्रीन बंद|화면 끄기|Ekran Kapanınca|画面オフのとき
Screenshots|Снимки экрана|Знімки екрана|Captures d’écran|Capturas de pantalla|Capturas de ecrã|Bildschirmfotos|Kuvakaappaukset|Cuplikan Layar|截图(E)|स्क्रीनशॉट (e)|스크린샷(E)|Ekran Görüntüleri|スクリーンショット
Search|Поиск|Пошук|Recherche|Búsqueda|Pesquisa|Suche|Haku|Pencarian|搜索|खोज|검색|Arama|検索
Search Results|Результаты поиска|Результати пошуку|Résultats pour la recherche|Resultados de la búsqueda|Resultados da pesquisa|Suchergebnisse|Hakutulokset|Hasil Pencarian|搜索结果|खोज परिणाम|검색 결과|Arama Sonuçları|検索結果
Seconds|Секунды|Секунди|Secondes|Segundos|Segundos|Sekunden|Sekunnit|Detik|秒(S)|सेकेंड (S)|초(S)|Saniye|秒
Secure Shell|Безопасная оболочка|Захищена оболонка|Shell sécurisé|Shell segura|Secure Shell|Secure Shell|Secure Shell|Secure Shell|SSH|सुरक्षित शैल|보안 쉘|Güvenli Kabuk|セキュアシェル
Seeing|Зрение|Бачення|Vision|Visión|Visão|Sehen|Näkeminen|Penglihatan|视觉|देखना|보기|Görme|見る
SetLanguage|||||||||||||
SetNTP|||||||||||||
SetPassword|||||||||||||
SetPermission|||||||||||||
SetStaticHostname|||||||||||||
SetTimezone|||||||||||||
Settings|Настройки|Налаштування|Paramètres|Configuración|Configurações|Einstellungen|Asetukset|Pengaturan|设置|सेटिंग्स|설정|Ayarlar|設定
Sharing|Общий доступ|Спільний доступ|Partage|Compartir|Compartilhamento|Freigabe|Jakaminen|Berbagi|共享|साझाकरण|공유|Paylaşım|共有
Show Battery Percentage|Показать процент заряда батареи|Показувати відсоток заряду акумулятора|Afficher le pourcentage de batterie|Mostrar porcentaje de la batería|Mostrar porcentagem da bateria|Prozentsatz der Akkuladung anzeigen|Näytä akun prosentti|Tampilkan Persentase Baterai|显示电量百分比(P)|बैटरी प्रतिशत दिखाएं (P)|배터리 백분율 표시(P)|Pil Yüzdesini Göster|バッテリー残量を表示する(P)
Simulated Secondary Click|Симуляция вторичного нажатия|Імітація клацання другою кнопкою|Simulation du clic secondaire|Pulsación secundaria simulada|Clique secundário simulado|Simulierter Kontextklick|Kakkospainikkeen simuloitu napsautus|Klik Sekunder Tersimulasi|模拟副键点击(S)|अनुकरणित द्वितीयक क्लिक (S)|두 번째 누르기 흉내 내기(S)|Sahte İkincil Tıklama|副ボタンのクリックの代替(S)
Slate|Сланцевый|Сланцевий|Ardoise|Pizarra|Ardósia|Schiefer|Liuskekivi|Abu Batu|青灰色|स्लेट|청회색|Arduvaz|スレート
Slow Keys|Медленные клавиши|Повільні клавіші|Touches lentes|Teclas lentas|Teclas lentas|Tastenverzögerung|Hitaat näppäimet|Tombol Lambat|慢速键|धीमी कुंजियां|느린 키|Yavaş Tuşlar|スローキー
Software Updates|Обновления ПО|Оновлення програм|Mises à jour logicielles|Actualizaciones de software|Atualização de Software|Software-Aktualisierungen|Ohjelmistopäivitykset|Pembaruan Perangkat Lunak|软件更新(U)|सॉफ्टवेयर अद्यतन (U)|소프트웨어 업데이트(U)|Yazılım Güncellemeleri|ソフトウェアのアップデート
Sound|Звук|Звук|Son|Sonido|Som|Klang|Ääni|Suara|声音|ध्वनि|소리|Ses|サウンド
Sound Alerts|Звуковые сигналы|Звукові сигнали|Alertes sonores|Alertas sonoras|Alertas sonoros|Signaltöne|Äänimerkit|Peringatan Suara|声音提醒|ध्वनि चेतावनी|알림음|Sesli Uyarılar|通知音
Sound and Media|Звук и носители|Звук та відео|Son et média|Sonido y medios|Som e Multimédia|Ton und Medien|Ääni ja media|Suara dan Media|声音和媒体|ध्वनि और मीडिया|사운드 및 미디어|Ses ve Ortam|音とメディア
Sounds|Звуки|Звуки|Sons|Sonidos|Sons|Klänge|Äänet|Suara|声音|ध्वनियां|소리|Sesler|サウンド
Special Character Entry|Ввод специальных знаков|Введення спеціальних символів|Saisie de caractères spéciaux|Entrada de caracteres especiales|Entrada de caracteres especiais|Eingabe von Sonderzeichen|Erikoismerkkien kirjoitus|Entri Karakter Khusus|特殊字符输入|विशेष वर्ण प्रविष्टि|특수 문자 입력|Özel Karakter Girdisi|特殊文字の入力
Ssid|||||||||||||
StartDiscovery|||||||||||||
State|Состояние|Стан|État|Estado|Estado|Status|Tila|Kondisi|状态|स्थिति|상태|Durum|状態
Sticky Keys|Залипающие клавиши|Липкі клавіші|Touches rémanentes|Teclas persistentes|Teclas de aderência|Einrastfunktion|Pohjaan jäävät näppäimet|Tombol Lengket|粘滞键|स्टिकी कुंजियां|고정 키|Yapışkan Tuşlar|固定キー
Stop playback|Остановить воспроизведение|Зупинити відтворення|Arrêter la lecture|Detener la reproducción|Parar a reprodução|Wiedergabe anhalten|Pysäytä toisto|Berhenti memutar|停止播放|प्लेबैक रोकें|재생 중지|Oynatmayı durdur|再生を停止
StopDiscovery|||||||||||||
Storage|Хранилище|Сховище даних|Stockage|Almacenamiento|Armazenamento de dados|Datenspeicher|Tallennustila|Penyimpanan|存储(T)|स्टोरेज (t)|저장 공간(T)|Depolama|ストレージ
Strength|||||||||||||
String|Струна|Струна|Corde|Cadena|Corda|Saite|Jousi|String|弦乐|तार|현악기|Tel|弦
Style|Стиль|Стиль|Style|Estilo|Estilo|Stil|Tyyli|Gaya|样式|शैली|모양새|Biçim|スタイル
Suspend|Режим ожидания|Suspend|Suspension|Suspender|Suspender|In Bereitschaft versetzen|Suspend|Suspend|挂起|Suspend|절전|Askıya Al|Suspend
Swing|Взмах|Свінг|Balançoire|Swing|Movimento|Schwingen|Heilahdus|Ayun|摇摆|झूला|휘두르기|Salla|スイング
Switch to next input source|Переключиться на следующий источник ввода|Перемкнутись до наступного джерела введення|Passer à la source de saisie suivante|Cambiar a la siguiente fuente de entrada|Alternar para a fonte de introdução seguinte|Zur nächsten Quelle wechseln|Vaihda seuraavaan lähteeseen|Pindah ke sumber masukan selanjutnya|切换至下个输入源|अगले इनपुट स्रोत पर जाएं|다음 입력 소스로 전환|Diğer girdi kaynağına geç|次の入力ソースへ切り替える
Switch to previous input source|Переключиться на предыдущий источник ввода|Перемкнутись до попереднього джерела введення|Passer à la source de saisie précédente|Cambiar a la fuente de entrada anterior|Alternar para fonte de introdução anterior|Zur vorherigen Quelle wechseln|Vaihda edelliseen lähteeseen|Pindah ke sumber masukan sebelumnya|切换至上个输入源|पिछले इनपुट स्रोत पर जाएं|이전 입력 소스로 전환|Önceki girdi kaynağına geç|前の入力ソースへ切り替える
System|Система|Система|Système|Sistema|Sistema|System|Järjestelmä|Sistem|系统|सिस्टम|시스템|Sistem|システム
System Sounds|Системные звуки|Системні звуки|Sons système|Sonidos del sistema|Sons do sistema|Systemklänge|Järjestelmän äänet|Suara Sistem|系统声音|सिस्टम ध्वनियां|시스템 사운드|Sistem Sesleri|システムのサウンド
Tap to Click|Нажатие касанием|Натиск для клацання|Tapez pour cliquer|Tocar para pulsar|Toque para clicar|Antippen zum Klicken|Napsauta napauttamalla|Ketuk untuk Mengklik|轻触以点击(A)|क्लिक हेतु टैप करें (a)|터치패드 두드리면 단추 누름으로 취급(A)|Tıklamak İçin Dokun|タップでクリックする
Teal|Бирюзовый|Бірюзовий|Sarcelle|Verde azulado|Azul-petróleo|Blaugrün|Sinivihreä|Hijau Kebiruan|蓝绿色|टील|청록|Camgöbeği|青緑
Test Settings|Проверить настройки|Випробувати параметри|Tester les paramètres|Probar la configuración|Testar definições|Einstellungen testen|Testaa asetukset|Uji Pengaturan|测试设置(S)|सेटिंग जांचे (S)|설정 검사(S)|Ayarları Sına|設定をテスト
Time Format|Формат времени|Формат часу|Format de l’heure|Formato de fecha|Formato da hora|Zeitformat|Ajan muoto|Format Waktu|时间格式(F)|समय प्रारूप (F)|시각 형식(F)|Saat Biçimi|日時書式(F)
Time Zone|Часовой пояс|Часовий пояс|Fuseau horaire|Zona horaria|Fuso horário|Zeitzone|Aikavyöhyke|Zona Waktu|时区(Z)|समय क्षेत्र (o)|표준 시간대(O)|Saat Dilimi|タイムゾーン(O)
Title|Заголовок|Заголовок|Titre|Título|Título|Titel|Nimi|Judul|标题|शीर्षक|제목|Başlık|タイトル
Touchpad|Сенсорная панель|Сенсорний пристрій|Pavé tactile|Panel táctil|Touchpad|Tastfeld|Kosketuslevy|Touchpad|触摸板(O)|टचपैड (o)|터치패드(O)|Dokunmatik Yüzey|タッチパッド
Traditional|Традиционное|Традиційний|Traditionnelle|Tradicional|Tradicional|Traditionell|Perinteinen|Tradisional|传统(D)|परंपरागत (d)|전통적 방식(D)|Geleneksel|従来の方式
Trusted|||||||||||||
Turn on-screen keyboard on or off|Включить или выключить экранную клавиатуру|Увімкнути або вимкнути екранну клавіатуру|Activer ou désactiver le clavier visuel|Activar o desactivar el teclado en pantalla|Ativar ou desativar o teclado no ecrã|Bildschirmtastatur ein- oder ausschalten|Virtuaalinäppäimistö päällä/pois|Nyalakan atau matikan papan tik di layar|开关屏幕键盘|ऑन-स्क्रीन कीबोर्ड चालू या बंद करें|화면 키보드를 켜거나 끄기|Ekran klavyesini aç ya da kapat|オンスクリーンキーボードのオン/オフを切り替える
Turn screen reader on or off|Включить или выключить чтение с экрана|Увімкнути або вимкнути читач екрана|Activer ou désactiver le lecteur d’écran|Activar o desactivar el lector de pantalla|Ativar ou desativar o leitor de ecrã|Bildschirmleser ein- oder ausschalten|Näytönlukija päällä/pois|Nyalakan atau matikan pembaca layar|开关屏幕阅读器|स्क्रीन रीडर को चालू या बंद करें|화면 읽기 켜거나 끄기|Ekran okuyucuyu aç ya da kapat|スクリーンリーダーのオン/オフを切り替える
Turn zoom on or off|Включить или выключить увеличение|Вимкнути або ввімкнути масштаб|Activer ou désactiver le zoom|Activar o desactivar la ampliación|Ativar ou desativar a ampliação|Vergrößerung ein-/ausschalten|Suurennus päällä/pois|Nyalakan atau matikan zum|开关屏幕缩放|जूम चालू या बंद करें|확대 켜기 또는 끄기|Yakınlaştırmayı aç ya da kapat|ズームのオン/オフを切り替える
Two-finger Scrolling|Прокрутка двумя пальцами|Гортання двома пальцями|Défilement à deux doigts|Desplazamiento con dos dedos|Rolagem com dois dedos|Bildlauf mit zwei Fingern|Kahden sormen vieritys|Pengguliran Dua Jari|双指滚动|दो उंगलियों से स्क्रॉल|두 손가락 스크롤|İki Parmakla Kaydırma|2 本指でのスクロール
Typing|Ввод текста|Набирання|Saisie|Escritura|Digitação|Tippen|Kirjoittaminen|Mengetik|打字(T)|टाइपिंग (T)|자판 입력(T)|Yazma|タイピング
UTF-8|||||||||||||
Unknown|Неизвестный|невідома|Inconnu|Desconocido|Desconhecido|Unbekannt|Tuntematon|Tidak Diketahui|未知|अज्ञात|알 수 없음|Bilinmeyen|不明
Uptime|Время работы|Час роботи|Durée de fonctionnement|Tiempo encendido|Tempo ligado|Laufzeit|Käyttöaika|Waktu Aktif|运行时间|चालू रहने का समय|가동 시간|Çalışma Süresi|稼働時間
Username|Имя пользователя|Ім’я користувача|Nom d’utilisateur|Nombre de usuario|Nome de usuário|Benutzername|Käyttäjätunnus|Nama Pengguna|用户名|उपयोगकर्ता नाम|사용자 이름|Kullanıcı Adı|ユーザー名
Users|Пользователи|Користувачі|Utilisateurs|Usuarios|Usuários|Benutzer|Käyttäjät|Pengguna|用户|उपयोगकर्ता|사용자|Kullanıcılar|ユーザー
VPN|VPN|VPN|VPN|VPN|VPN|VPN|VPN|VPN|VPN|VPN|VPN(가상사설망)|VPN|VPN
Video|Видео|Відео|Vidéo|Vídeo|Vídeo|Video|Video|Video|视频|वीडियो|동영상|Video|動画
Videos|Видео|Відео|Vidéos|Vídeos|Vídeos|Videos|Videot|Video|视频|वीडियो|동영상|Videolar|ビデオ
View and Customize Shortcuts|Просмотр и изменение комбинаций клавиш|Перегляд і налаштовування скорочень|Voir et personnaliser les raccourcis|Ver y personalizar atajos|Ver e personalizar atalhos|Tastenkombinationen anzeigen und anpassen|Katsele ja mukauta pikanäppäimiä|Lihat dan Ubah Pintasan|查看及自定义快捷键(V)|शॉर्टकट देखें और अनुकूलित करें (V)|바로 가기 보기 및 사용자 설정(V)|Kısayolları Gör ve Özelleştir|ショートカットの表示とカスタマイズ
Visual Alerts|Визуальные предупреждения|Візуальні тривоги|Alertes visuelles|Alertas visuales|Alertas visuais|Visuelle Warnungen|Visuaaliset hälytykset|Peringatan Visual|视觉响铃|दृश्यमान चेतावनियां|화면 알림|Görsel Uyarılar|視覚警告
Volume Levels|Уровни громкости|Рівні гучності|Niveaux de volume|Niveles de volumen|Níveis de volume|Lautstärkestufen|Äänitasot|Tingkat Volume|音量级别(L)|आवाज स्तर (l)|음량 수준(L)|Ses Düzeyleri|音量レベル
Volume down|Уменьшить громкость|Тихіше|Diminuer le son|Bajar volumen|Reduzir o volume|Leiser|Vähennä äänenvoimakkuutta|Kecilkan volume|减小音量|आवाज घटाएं|음량 낮추기|Ses kıs|音量を下げる
Volume mute/unmute|Включить/выключить звук|Вимикання/вмикання звуку|Couper/activer le son|Silenciar o no el volumen|Emudecer/desemudecer o volume|Stumm schalten/Stummschaltung aufheben|Äänen mykistys päällä/pois|Volume bisu/suarakan|音量静音/取消静音|आवाज़ मूक/अमूक|음량 묵음/해제|Ses kapat/aç|ミュートを切り替える
Volume up|Увеличить громкость|Гучніше|Monter le son|Subir volumen|Aumentar o volume|Lauter|Lisää äänenvoimakkuutta|Besarkan volume|增大音量|आवाज बढ़ाएं|음량 높이기|Ses aç|音量を上げる
Web|Веб|Веб|Web|Web|Web|Web|Verkkoselain|Web|网页|वेब|웹|Web|ウェブ
Week Day|День недели|День тижня|Jour de la semaine|Día de la semana|Dia da semana|Wochentag|Viikonpäivä|Hari Kerja|工作日(W)|सप्ताह दिवस (W)|요일(W)|Haftanın Günü|曜日
Wellbeing|Благополучие|Добробут|Bien-être|Bienestar|Bem-estar|Wohlbefinden|Hyvinvointi|Kesejahteraan|身心健康|कल्याण|디지털 웰빙|Dijital Denge|ウェルビーイング
Wi-Fi|Wi-Fi|Wi-Fi|Wi-Fi|Inalámbrica|Wi-Fi|WLAN|Wi-Fi|Wi-Fi|Wi-Fi|वाई-फाई|와이파이|Kablosuz|Wi-Fi
Windowing System|Оконный интерфейс|Керування вікнами|Système de fenêtrage|Sistema de ventanas|Sistema de janelas|Fenstermanager|Ikkunointijärjestelmä|Sistem Jendela|窗口系统|विंडोइंग सिस्टम|윈도우 시스템|Pencere Sistemi|ウィンドウシステム
Wired|Проводное подключение|Дротовий|Filaire|Cableada|Cabeada|Kabelnetz|Kiinteä|Kabel|有线|तारयुक्त|유선|Kablolu|有線
WirelessEnabled|||||||||||||
Workspaces|Рабочие столы|Робочі простори|Espace de travail|Áreas de trabajo|Espaços de trabalho|Arbeitsflächen|Työtilat|Ruang kerja|工作空间|कार्यस्थान|작업 공간|Çalışma Alanları|ワークスペース
Workspaces on primary display only|Рабочие столы только на основном дисплее|Робочі простори лише на основному дисплеї|Espaces de travail sur l’écran principal uniquement|Áreas de trabajo sólo en la pantalla primaria|Espaços de trabalho somente na tela principal|Arbeitsflächen nur auf dem primären Bildschirm|Työtilat vain ensisijaisella näytöllä|Ruang kerja hanya pada tampilan primer|工作空间仅位于主显示器上(P)|कार्यस्थान केवल प्राथमिक डिस्प्ले पर (p)|주 디스플레이만 작업 공간 사용(P)|Çalışma alanları yalnızca birincil ekranda|プライマリーディスプレイにのみワークスペースを表示する(P)
Yellow|Жёлтый|Жовтий|Jaune|Amarillo|Amarelo|Gelb|Keltainen|Kuning|黄色|पीला|노랑|Sarı|黄色
Zoom|Масштабирование|Масштаб|Zoom|Ampliación|Ampliador|Vergrößern|Lähennys|Zum|缩放|छोटा-बड़ा करें|크기 조정|Yakınlaştırma|ズーム
Zoom in|Приблизить|Наблизити|Zoom avant|Ampliar|Ampliar|Vergrößern|Lähennä|Perbesar|放大|बडे रूप में दिखाएं|확대|Yakınlaştır|ズームイン
Zoom out|Отдалить|Віддалити|Zoom arrière|Reducir|Reduzir|Verkleinern|Loitonna|Perkecil|缩小|छोटे रूप में दिखाएं|축소|Uzaklaştır|ズームアウト
Account Type|Тип учётной записи|Тип облікового запису|Type de compte|Tipo de cuenta|Tipo de conta|Kontotyp|Tilin tyyppi|Jenis Akun|账户类型|खाता प्रकार|계정 유형|Hesap Türü|アカウントの種類
Accounts|Учётные записи|Облікові записи|Comptes|Cuentas|Contas|Konten|Tilit|Akun|账户|खाते|계정|Hesaplar|アカウント
Automatic Login|Автоматический вход|Автоматичний вхід|Connexion automatique|Inicio de sesión automático|Início de sessão automático|Automatische Anmeldung|Automaattinen kirjautuminen|Masuk Otomatis|自动登录|स्वचालित लॉगिन|자동 로그인|Otomatik Giriş|自動ログイン
Change Avatar…|Сменить аватар…|Змінити аватар…|Changer d’avatar…|Cambiar avatar…|Alterar avatar…|Avatar ändern…|Vaihda profiilikuva…|Ubah Avatar…|更改头像…|अवतार बदलें…|아바타 변경…|Avatarı Değiştir…|アバターを変更…
Crop Avatar|Обрезать аватар|Обрізати аватар|Recadrer l’avatar|Recortar avatar|Cortar avatar|Avatar zuschneiden|Rajaa profiilikuva|Potong Avatar|裁剪头像|अवतार क्रॉप करें|아바타 자르기|Avatarı Kırp|アバターを切り抜き
Images|Изображения|Зображення|Images|Imágenes|Imagens|Bilder|Kuvat|Gambar|图像|चित्र|이미지|Resimler|画像
My Account|Моя учётная запись|Мій обліковий запис|Mon compte|Mi cuenta|Minha conta|Mein Konto|Oma tili|Akun Saya|我的账户|मेरा खाता|내 계정|Hesabım|マイアカウント
Other Users|Другие пользователи|Інші користувачі|Autres utilisateurs|Otros usuarios|Outros usuários|Andere Benutzer|Muut käyttäjät|Pengguna Lain|其他用户|अन्य उपयोगकर्ता|다른 사용자|Diğer Kullanıcılar|その他のユーザー
Remove Avatar|Удалить аватар|Видалити аватар|Supprimer l’avatar|Eliminar avatar|Remover avatar|Avatar entfernen|Poista profiilikuva|Hapus Avatar|移除头像|अवतार हटाएं|아바타 제거|Avatarı Kaldır|アバターを削除
Set Password…|Задать пароль…|Встановити пароль…|Définir un mot de passe…|Establecer contraseña…|Definir palavra-passe…|Passwort festlegen…|Aseta salasana…|Atur Kata Sandi…|设置密码…|पासवर्ड सेट करें…|비밀번호 설정…|Parola Belirle…|パスワードを設定…
Standard|Обычный|Звичайний|Standard|Estándar|Padrão|Standard|Tavallinen|Standar|标准|मानक|표준|Standart|標準
""")



# ======================================================================
# EasyHelp (integrated from easyhelper.py)
# ======================================================================
APP_ID = "org.easyhelper.App"
APP_DIR = Path(GLib.get_user_data_dir()) / "easyhelper"
CONTAINER = "easyhelper-sandbox"
LOGO_PATH = "/usr/share/ksnip_20261111-174102-removebg-preview.png"
SETTINGS_FILE = APP_DIR / "settings.json"
 
 
def _eh_register_local_fonts():
    """Подключает .ttf/.otf из папок fonts/ (рядом с программой и в ~/.local/share/easyhelper/fonts)."""
    try:
        import ctypes
        import ctypes.util
        lib = ctypes.util.find_library("fontconfig")
        if not lib:
            return
        fc = ctypes.CDLL(lib)
        fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        fc.FcConfigAppFontAddFile.restype = ctypes.c_int
        for d in (APP_DIR / "fonts", Path(__file__).resolve().parent / "fonts"):
            if d.is_dir():
                for p in sorted(list(d.glob("*.ttf")) + list(d.glob("*.otf"))):
                    fc.FcConfigAppFontAddFile(None, str(p).encode())
    except Exception as e:  # noqa
        print("font register error:", e)
 
 
_eh_register_local_fonts()
 
# ════════════════════════════════════════════════════════════════════
#  ЯЗЫКИ  (все переводы встроены в программу — интернет НЕ нужен)
#  (код, название на своём языке, название по-английски, служебное поле)
#  ru / en / zh_CN — ручные переводы прямо в коде (функция L и словари TR/DESC_TR).
#  uk, fr, es, pt, de, fi, id, hi, ko, tr, ja — офлайн-таблицы в конце файла.
# ════════════════════════════════════════════════════════════════════
LANGUAGES = [
    ("ru", "Русский", "Russian", "ru"),
    ("uk", "Українська", "Ukrainian", "uk"),
    ("en", "English", "English", "en"),
    ("fr", "Français", "French", "fr"),
    ("es", "Español", "Spanish", "es"),
    ("pt", "Português", "Portuguese", "pt"),
    ("de", "Deutsch", "German", "de"),
    ("fi", "Suomi", "Finnish", "fi"),
    ("id", "Bahasa Indonesia", "Indonesian", "id"),
    ("zh_CN", "简体中文", "Chinese (Mandarin)", "zh-CN"),
    ("hi", "हिन्दी", "Hindi", "hi"),
    ("ko", "한국어", "Korean", "ko"),
    ("tr", "Türkçe", "Turkish", "tr"),
    ("ja", "日本語", "Japanese", "ja"),
]
LANG_INDEX = {l[0]: l for l in LANGUAGES}
BUILTIN = {"ru": "ru", "en": "en", "zh_CN": "zh"}
RTL_LANGS = set()
DEFAULT_LANG = "ru"
 
_eh_CUR = DEFAULT_LANG      # выбранный язык (код из LANGUAGES)
UI_LANG = "ru"          # ru / en / zh — переводы в коде; auto — офлайн-таблицы
 
_TRANS = {}             # кэш системных gettext-переводов
HAS_LETTER = re.compile(r"[^\W\d_]")
 
# Порядок языков в офлайн-таблицах (после английского оригинала)
_eh_LANG_ORDER = ("uk", "fr", "es", "pt", "de", "fi", "id", "hi", "ko", "tr", "ja")
_eh_OFFLINE = {c: {} for c in _eh_LANG_ORDER}     # язык -> {английский текст: перевод}
DESC_OFF = {}                             # команда -> {язык: описание}
 
 
def _eh_reg_rows(rows):
    """Строка: (english, uk, fr, es, pt, de, fi, id, hi, ko, tr, ja)."""
    for r in rows:
        if len(r) != 1 + len(_eh_LANG_ORDER):
            print("offline row skipped:", r[0])
            continue
        for code, tr in zip(_eh_LANG_ORDER, r[1:]):
            _eh_OFFLINE[code][r[0]] = tr
 
 
def reg_desc(rows):
    """Строка: (команда, uk, fr, es, pt, de, fi, id, hi, ko, tr, ja)."""
    for r in rows:
        if len(r) != 1 + len(_eh_LANG_ORDER):
            print("offline desc skipped:", r[0])
            continue
        DESC_OFF[r[0]] = dict(zip(_eh_LANG_ORDER, r[1:]))
 
 
def _eh_load_lang():
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            code = json.load(f).get("lang")
        if code in LANG_INDEX:
            return code
    except Exception:
        pass
    return DEFAULT_LANG
 
 
def _eh_save_lang(code):
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump({"lang": code}, f)
    except Exception as e:  # noqa
        print("settings error:", e)
 
 
def _eh_set_lang(code):
    global _eh_CUR, UI_LANG
    if code not in LANG_INDEX:
        code = DEFAULT_LANG
    _eh_CUR = code
    UI_LANG = BUILTIN.get(code, "auto")
    _TRANS.clear()
 
 
def _eh_apply_direction():
    pass
 
 
def mt(text):
    """Офлайн-перевод английского текста на выбранный язык (из встроенных таблиц)."""
    if not text or not HAS_LETTER.search(text):
        return text
    core = text.strip()
    tr = _eh_OFFLINE.get(_eh_CUR, {}).get(core)
    if tr is None:
        return text
    lead = text[:len(text) - len(text.lstrip())]
    trail = text[len(text.rstrip()):]
    return lead + tr + trail
 
 
def L(ru, en, zh):
    """Выбрать строку под выбранный язык."""
    if UI_LANG == "ru":
        return ru
    if UI_LANG == "zh":
        return zh
    if UI_LANG == "en":
        return en
    return mt(en)
 
 
_eh_set_lang(_eh_load_lang())
 
 
TR = {
    # категории команд
    "Обновление системы (APT)": ("System updates (APT)", "系统更新 (APT)"),
    "Flatpak / dpkg": ("Flatpak / dpkg", "Flatpak / dpkg"),
    "Файлы и папки": ("Files and folders", "文件和文件夹"),
    "Информация о системе": ("System information", "系统信息"),
    "Процессы и службы": ("Processes and services", "进程和服务"),
    "CacheClean (вкл/выкл)": ("CacheClean (on/off)", "CacheClean（开/关）"),
    "Полезное": ("Useful tips", "实用技巧"),
    # названия разделов горячих клавиш
    "🪟 Окна и рабочие столы": ("🪟 Windows and workspaces", "🪟 窗口和工作区"),
    "🐚 GNOME Shell": ("🐚 GNOME Shell", "🐚 GNOME Shell"),
    "🧱 Mutter: мозаика и мониторы": ("🧱 Mutter: tiling and monitors", "🧱 Mutter：平铺与显示器"),
    "🌊 Wayland": ("🌊 Wayland", "🌊 Wayland"),
    "🎛 Система и мультимедиа": ("🎛 System and multimedia", "🎛 系统和多媒体"),
    "⚓ Док": ("⚓ Dock", "⚓ 程序坞"),
    "⭐ Ваши собственные сочетания": ("⭐ Your custom shortcuts", "⭐ 你的自定义快捷键"),
    "💻 Терминал и командная строка": ("💻 Terminal and command line", "💻 终端和命令行"),
    "📝 Общие для программ": ("📝 Common to all apps", "📝 通用应用快捷键"),
    "Без названия": ("Untitled", "未命名"),
    # клавиши дока и шаблоны
    "Показать док (фокус на док)": ("Show the dock (focus the dock)", "显示程序坞（聚焦程序坞）"),
    "Запустить приложение из дока по номеру (Super+1 … Super+9)":
        ("Launch app from the dock by number (Super+1 … Super+9)", "按序号启动程序坞中的应用 (Super+1 … Super+9)"),
    "Перейти на рабочий стол {}": ("Go to workspace {}", "切换到工作区 {}"),
    "Переместить окно на рабочий стол {}": ("Move window to workspace {}", "将窗口移到工作区 {}"),
    "Открыть приложение №{} из дока": ("Open app #{} from the dock", "打开程序坞中的第 {} 个应用"),
    "(отпустить)": ("(release)", "(松开)"),
    "` (над Tab)": ("` (above Tab)", "` (Tab 上方)"),
    # терминал
    "Скопировать в терминале": ("Copy in terminal", "在终端中复制"),
    "Вставить в терминале": ("Paste in terminal", "在终端中粘贴"),
    "Новая вкладка терминала": ("New terminal tab", "新建终端标签页"),
    "Новое окно терминала": ("New terminal window", "新建终端窗口"),
    "Прервать запущенную команду": ("Interrupt the running command", "中断正在运行的命令"),
    "Конец ввода / выйти из терминала": ("End of input / exit the terminal", "输入结束 / 退出终端"),
    "Очистить экран": ("Clear the screen", "清屏"),
    "Поиск по истории команд": ("Search command history", "搜索命令历史"),
    "В начало строки": ("Jump to start of line", "跳到行首"),
    "В конец строки": ("Jump to end of line", "跳到行尾"),
    "Удалить всё слева от курсора": ("Delete everything left of the cursor", "删除光标左侧所有内容"),
    "Удалить всё справа от курсора": ("Delete everything right of the cursor", "删除光标右侧所有内容"),
    "Удалить слово слева": ("Delete the word on the left", "删除左侧的一个单词"),
    "Автодополнение имён и команд": ("Autocomplete names and commands", "自动补全名称和命令"),
    "Приостановить программу (вернуть: fg)": ("Suspend the program (resume with: fg)", "暂停程序（用 fg 恢复）"),
    "Последний аргумент предыдущей команды": ("Last argument of the previous command", "上一条命令的最后一个参数"),
    # общие
    "Копировать": ("Copy", "复制"),
    "Вставить": ("Paste", "粘贴"),
    "Вырезать": ("Cut", "剪切"),
    "Отменить действие": ("Undo", "撤销"),
    "Выделить всё": ("Select all", "全选"),
    "Поиск на странице / в файле": ("Find on page / in file", "在页面/文件中查找"),
    "Сохранить": ("Save", "保存"),
    "Новая вкладка в браузере": ("New browser tab", "新建浏览器标签页"),
    "Закрыть вкладку": ("Close tab", "关闭标签页"),
}
 
 
def T(s):
    """Перевод строки-ключа (русский оригинал) на выбранный язык."""
    if UI_LANG == "ru":
        return s
    e = TR.get(s)
    if not e:
        return s
    if UI_LANG == "en":
        return e[0]
    if UI_LANG == "zh":
        return e[1]
    if e[0] == s:
        return s
    return mt(e[0])
 
 
# Переводы «плейсхолдеров» в командах: <пакет> → <package> / <软件包>
PH = {
    "пакет": ("package", "软件包"), "слово": ("word", "关键词"), "файл.deb": ("file.deb", "文件.deb"),
    "имя": ("name", "名称"), "папка": ("folder", "文件夹"), "откуда": ("from", "源"),
    "куда": ("to", "目标"), "файл": ("file", "文件"), "текст": ("text", "文本"),
    "архив.tar.gz": ("archive.tar.gz", "压缩包.tar.gz"), "цель": ("target", "目标"),
    "ссылка": ("link", "链接"), "PID": ("PID", "PID"), "сервис": ("service", "服务"),
    "команда": ("command", "命令"),
}
 
 
def tr_cmd(cmd):
    if UI_LANG == "ru":
        return cmd
 
    def rep(m):
        name = m.group(1)
        v = PH.get(name)
        if not v:
            return "<" + name + ">"
        if UI_LANG == "en":
            w = v[0]
        elif UI_LANG == "zh":
            w = v[1]
        else:
            w = v[0]
            if "." not in w and w != "PID":
                w = mt(w)
            w = w.replace("<", "").replace(">", "").strip() or v[0]
        return "<" + w + ">"
 
    return re.sub(r"<([^<>]+)>", rep, cmd)
 
 
# Описания команд: ключ — команда (русский оригинал), значение — (en, zh)
DESC_TR = {
    "sudo apt update": (
        "Refreshes the LIST of available packages from the repositories. It doesn't change any programs — it just checks what's new.",
        "从软件源刷新可用软件包的列表。不会改动任何程序——只是“看看有什么新东西”。"),
    "sudo apt full-upgrade": (
        "Full upgrade: may remove old and install new packages when needed to update (for example, a new kernel).",
        "完整升级：为完成升级，必要时会删除旧软件包并安装新软件包（例如新内核）。"),
    "sudo apt dist-upgrade": (
        "Old name of full-upgrade. Smartly resolves dependencies, upgrading the whole system.",
        "full-upgrade 的旧名称。智能处理依赖关系，升级整个系统。"),
    "sudo apt install <пакет>": (
        "Installs a program by package name. For example: sudo apt install vlc",
        "按软件包名称安装程序。例如：sudo apt install vlc"),
    "sudo apt remove <пакет>": (
        "Removes a program but keeps its configuration files.", "卸载程序，但保留其配置文件。"),
    "sudo apt purge <пакет>": (
        "Removes a program TOGETHER with its settings.", "卸载程序并同时删除其配置。"),
    "sudo apt autoremove": (
        "Removes “orphaned” packages that were installed as dependencies and are no longer needed.",
        "删除作为依赖安装、现已不再需要的“孤立”软件包。"),
    "sudo apt autoclean": (
        "Cleans the cache of downloaded .deb files that are now outdated.", "清理已过时的已下载 .deb 文件缓存。"),
    "sudo apt clean": (
        "Completely clears the downloaded package cache — frees disk space.", "彻底清空已下载软件包的缓存——释放磁盘空间。"),
    "apt search <слово>": (
        "Searches packages by a word in the name and description.", "按名称和描述中的关键词搜索软件包。"),
    "apt show <пакет>": (
        "Shows detailed package information: version, size, description.", "显示软件包详细信息：版本、大小、描述。"),
    "apt list --installed": ("List of all installed packages.", "所有已安装软件包的列表。"),
    "apt list --upgradable": (
        "Which packages can be upgraded (after apt update).", "哪些软件包可以升级（需先执行 apt update）。"),
    "sudo apt --fix-broken install": (
        "Tries to fix broken dependencies after a failed installation.", "尝试修复安装失败后损坏的依赖关系。"),
    "flatpak list": ("List of Flatpak programs.", "Flatpak 程序列表。"),
    "flatpak update": ("Update all Flatpak programs.", "更新所有 Flatpak 程序。"),
    "sudo dpkg -i <файл.deb>": ("Install a downloaded .deb file manually.", "手动安装已下载的 .deb 文件。"),
    "dpkg -l | grep <имя>": (
        "Check whether a package with this name is installed.", "检查是否已安装该名称的软件包。"),
    "pwd": ("Show which folder you are currently in.", "显示当前所在的文件夹。"),
    "ls -la": (
        "List files (including hidden) with permissions, size and date.", "列出文件（包括隐藏文件）及其权限、大小和日期。"),
    "cd <папка>": (
        "Go to a folder. “cd ..” goes up one level, “cd ~” goes home.", "进入文件夹。“cd ..”返回上一级，“cd ~”回到主目录。"),
    "mkdir -p <папка>": (
        "Create a folder (and all parent folders if they don't exist).", "创建文件夹（若父文件夹不存在则一并创建）。"),
    "touch <файл>": ("Create an empty file or update the modification time.", "创建空文件或更新修改时间。"),
    "cp -r <откуда> <куда>": ("Copy a file or folder (-r means recursive).", "复制文件或文件夹（-r 表示递归）。"),
    "mv <откуда> <куда>": ("Move or rename a file/folder.", "移动或重命名文件/文件夹。"),
    "rm <файл>": (
        "Delete a file. It does NOT go to the trash — it is gone forever!", "删除文件。不会进入回收站——将永久删除！"),
    "rm -r <папка>": (
        "Delete a folder with all its contents. Forever! Double-check the path.", "删除文件夹及其全部内容。永久删除！请务必再三确认路径。"),
    "cat <файл>": ("Print the file contents to the terminal.", "在终端中输出文件内容。"),
    "less <файл>": ("Read a file page by page (q — quit, / — search).", "分页阅读文件（q 退出，/ 搜索）。"),
    "tail -f <файл>": (
        "Follow the end of a file in real time (handy for logs).", "实时跟踪文件末尾（查看日志很方便）。"),
    "nano <файл>": (
        "A simple text editor in the terminal (Ctrl+O — save, Ctrl+X — exit).",
        "终端中的简易文本编辑器（Ctrl+O 保存，Ctrl+X 退出）。"),
    'find ~ -name "<имя>"': ("Find a file by name in the home folder.", "在主目录中按名称查找文件。"),
    'grep -rn "<текст>" .': ("Find text inside files of the current folder.", "在当前文件夹的文件内容中查找文本。"),
    "du -sh *": (
        "Size of each file and folder in the current directory.", "当前目录中每个文件和文件夹的大小。"),
    "chmod +x <файл>": ("Allow the file to be run as a program.", "允许将文件作为程序运行。"),
    "sudo chown $USER:$USER <файл>": ("Make yourself the owner of the file.", "将你自己设为该文件的所有者。"),
    "tar -czf <архив.tar.gz> <папка>": ("Pack a folder into a tar.gz archive.", "将文件夹打包为 tar.gz 压缩包。"),
    "tar -xzf <архив.tar.gz>": ("Unpack a tar.gz archive.", "解压 tar.gz 压缩包。"),
    "ln -s <цель> <ссылка>": ("Create a symbolic link (like a shortcut).", "创建符号链接（类似快捷方式）。"),
    "uname -a": ("Kernel version and architecture.", "内核版本和架构。"),
    "lsb_release -a": ("Which system version is installed.", "已安装的系统版本。"),
    "hostnamectl": ("Computer name, OS, kernel, virtualization.", "计算机名称、操作系统、内核、虚拟化信息。"),
    "uptime": (
        "How long the system has been running and the load average.", "系统已运行多长时间及平均负载。"),
    "whoami": ("Which user you are working as.", "你当前使用的用户名。"),
    "df -h": ("Free and used space on disks.", "磁盘的可用和已用空间。"),
    "free -h": ("RAM and swap usage.", "内存和交换空间使用情况。"),
    "lscpu": ("Processor information.", "处理器信息。"),
    "lsblk": ("Tree of disks and partitions.", "磁盘和分区树。"),
    "lspci": (
        "List of PCI devices (graphics card, network, etc.).", "PCI 设备列表（显卡、网卡等）。"),
    "lsusb": ("List of connected USB devices.", "已连接的 USB 设备列表。"),
    "ip a": ("Network interfaces and IP addresses.", "网络接口和 IP 地址。"),
    "ping -c 4 8.8.8.8": ("Check the internet connection (4 packets).", "检查网络连接（发送 4 个数据包）。"),
    "ss -tulpn": (
        "Which programs listen on which network ports.", "哪些程序在监听哪些网络端口。"),
    "top": ("Process monitor (q — quit).", "进程监视器（q 退出）。"),
    "htop": (
        "A friendlier process monitor (sudo apt install htop).", "更友好的进程监视器（sudo apt install htop）。"),
    "ps aux | grep <имя>": ("Find a running process by name.", "按名称查找正在运行的进程。"),
    "kill <PID>": (
        "End a process by its number. kill -9 — forcibly.", "按编号结束进程。kill -9 为强制结束。"),
    "killall <имя>": ("End all processes with this name.", "结束所有同名进程。"),
    "systemctl status <сервис>": (
        "Service status (for example: ssh, NetworkManager).", "服务状态（例如：ssh、NetworkManager）。"),
    "sudo systemctl restart <сервис>": ("Restart a service.", "重启服务。"),
    "systemctl --failed": ("Show services that failed to start.", "显示启动失败的服务。"),
    "journalctl -xe": (
        "Latest system messages with explanations (for finding errors).", "最新的系统消息及说明（用于排查错误）。"),
    "journalctl -b -p err": ("Only errors since the last boot.", "仅显示自上次启动以来的错误。"),
    "dmesg | tail": (
        "Latest kernel messages (drivers, USB, disks).", "最新的内核消息（驱动、USB、磁盘）。"),
    "sudo reboot": ("Reboot the computer.", "重启计算机。"),
    "sudo shutdown now": ("Shut down the computer immediately.", "立即关闭计算机。"),
    "sudo chmod -x /usr/share/cacheclean/cacheclean.sh": (
        "DISABLES the cache cleaning script: the file's execute permission is removed. The file itself stays in "
        "place and is not deleted, so you can enable it again with the command below.",
        "禁用缓存清理脚本：移除该文件的执行权限。文件本身保留在原处，不会被删除，因此可以用下面的命令重新启用。"),
    "sudo chmod +x /usr/share/cacheclean/cacheclean.sh": (
        "ENABLES the cache cleaning script again: restores the execute permission. This is the pair of the "
        "command above.",
        "重新启用缓存清理脚本：恢复执行权限。这是上一条命令的配套命令。"),
    "history": ("History of your commands. Ctrl+R — search it.", "你的命令历史。Ctrl+R 可搜索。"),
    "man <команда>": ("Manual for a command (q — quit).", "命令的手册（q 退出）。"),
    "<команда> --help": ("A short hint for a command.", "命令的简短帮助。"),
    "sudo !!": ("Repeat the previous command with sudo.", "用 sudo 重新执行上一条命令。"),
    "which <команда>": ("Where a program is located.", "程序所在的位置。"),
    "echo $PATH": (
        "List of folders where the system looks for programs.", "系统查找程序的文件夹列表。"),
    "clear": ("Clear the terminal screen (Ctrl+L).", "清除终端屏幕（Ctrl+L）。"),
    "sudo ufw status": ("Firewall status.", "防火墙状态。"),
    "sudo ufw enable": ("Enable the firewall.", "启用防火墙。"),
    "gsettings list-recursively org.gnome.desktop.wm.keybindings": (
        "Show all GNOME window-management keyboard shortcuts.", "显示 GNOME 所有窗口管理键盘快捷键。"),
}
 
 
def tr_desc(cmd, desc):
    if UI_LANG == "ru":
        return desc
    e = DESC_TR.get(cmd)
    if not e:
        return desc
    if UI_LANG == "en":
        return e[0]
    if UI_LANG == "zh":
        return e[1]
    return DESC_OFF.get(cmd, {}).get(_eh_CUR) or e[0]
 
 
def apply_env_messages():
    """Сообщения приветствия песочницы (читаются из окружения в .zshrc)."""
    def esc(s):
        return s.replace("%", "%%")
 
    os.environ["EH_MSG1A"] = esc(L("🧪 Песочница EasyHelper", "🧪 EasyHelper sandbox", "🧪 EasyHelper 沙盒"))
    os.environ["EH_MSG1B"] = esc(L(" — это не ваша система, ломайте что хотите.",
                                   " — this is not your system, break whatever you like.",
                                   " —— 这不是你的系统，随便折腾。"))
    os.environ["EH_MSG2"] = esc(L("→ принимает подсказку, ↑/↓ — история, Tab — дополнение",
                                  "→ accepts the suggestion, ↑/↓ — history, Tab — completion",
                                  "→ 接受建议，↑/↓ — 历史记录，Tab — 补全"))
    os.environ["EH_MSG3"] = L(
        "[песочница] симуляция: настоящая система не меняется",
        "[sandbox] simulated — your real system is not changed",
        "[沙盒] 模拟执行——真实系统不会被更改")
 
 
# ════════════════════════════════════════════════════════════════════
#  СТИЛИ
#  Окно прозрачное "в целом", но все части интерфейса, кроме терминала,
#  закрашены непрозрачным цветом (.opaque-bg). Поэтому прозрачным
#  остаётся только терминал.
#  Два набора: тёмный и светлый — выбирается по теме системы.
# ════════════════════════════════════════════════════════════════════
from string import Template  # noqa: E402
 
# Пиксельные шрифты: интерфейс — Pixelify Sans, моноширинный/запасной — GNU Unifont
PIXEL_UI_FONT = "Pixelify Sans"
PIXEL_MONO_FONT = "Unifont"
 
_CSS_TPL = Template("""
* { font-family: 'Pixelify Sans', 'Silkscreen', 'Press Start 2P', 'Unifont', 'Unifont Upper', sans-serif; }
window, window.csd, window.csd > decoration, window.background { border-radius:0; }
window.background { background-color: transparent; color:$fg; }
window.background.opaque-bg { background-color:$bg; }
.opaque-bg { background-color:$bg; }
.pad-bar { padding:8px 14px; }
 
headerbar { background:$bar; background-image:linear-gradient(to right, alpha($grad_from, 0.16), alpha($grad_to, 0.16));
  box-shadow:none; border-radius:0; border-bottom:2px solid $edge; color:$fg; }
headerbar button { border-radius:0; border:2px solid $edge; background:$card; background-image:none;
  color:$fg; box-shadow:2px 2px 0 $shadow; padding:4px 10px; }
headerbar button:hover { background:$hover; }
headerbar button:active { box-shadow:none; }
stackswitcher button {
  background:transparent; background-image:none; border:2px solid $edge; border-radius:0;
  padding:6px 18px; margin:0 4px; color:$fg; box-shadow:2px 2px 0 $shadow; }
stackswitcher button:hover { background:$hover; }
stackswitcher button:checked { background:$grad_to; background-image:linear-gradient(to right, $grad_from, $grad_to);
  color:$grad_text; border-color:$accent_edge; box-shadow:none; }
stackswitcher button:checked:hover { background-image:linear-gradient(to right, $grad_from_hover, $grad_to_hover); }
 
.app-title { font-size:26px; font-weight:800; }
.app-sub   { color:$sub; }
.section-title { font-weight:700; font-size:15px; color:$title; margin-top:6px; }
.dim { color:$dim; font-size:12px; }
 
list.card-list { background:$card; border-radius:0; border:2px solid $edge; box-shadow:4px 4px 0 $shadow; }
list.card-list > row { background:transparent; border-radius:0; padding:10px 14px; border-bottom:2px solid $rowline; }
list.card-list > row:last-child { border-bottom:none; }
 
.keycap { background:$keycap; border-radius:0; padding:2px 9px; font-family:'Unifont','Pixelify Sans',monospace;
          font-weight:600; border:2px solid $keycap_edge; border-bottom-width:4px; color:$keycap_fg; }
.cmd { font-family:'Unifont','Pixelify Sans',monospace; font-size:13px; color:$cmd; font-weight:600; }
 
button.accent-btn { background:$grad_to; background-image:linear-gradient(to right, $grad_from, $grad_to);
          color:$grad_text; font-weight:600;
          border-radius:0; padding:6px 14px; border:2px solid $accent_edge; box-shadow:3px 3px 0 $shadow; }
button.accent-btn:hover { background:$grad_to_hover; background-image:linear-gradient(to right, $grad_from_hover, $grad_to_hover); }
button.accent-btn:active { background-image:linear-gradient(to right, $grad_from, $grad_to); box-shadow:none; }
button.accent-btn:disabled { background:$bar; background-image:none; color:$dim; border-color:$edge; box-shadow:none; }
button.ghost-btn { background:transparent; background-image:none; border:2px solid $edge;
          border-radius:0; padding:6px 14px; color:$fg; box-shadow:3px 3px 0 $shadow; }
button.ghost-btn:hover { background:$ghost_hover; }
button.ghost-btn:active { box-shadow:none; }
button.danger-btn { background:#dc2626; background-image:none; color:#fff; border:2px solid #7f1d1d;
          border-radius:0; padding:6px 14px; box-shadow:3px 3px 0 $shadow; }
button.danger-btn:hover { background:#ef4444; }
button.danger-btn:active { box-shadow:none; }
 
entry, searchentry { background:$card; color:$fg; border:2px solid $edge;
          border-radius:0; box-shadow:none; }
entry:focus-within, searchentry:focus-within { border-color:$accent; box-shadow:2px 2px 0 $accent; }
entry.cmd-entry { font-family:'Unifont','Pixelify Sans',monospace; font-size:14px; }
 
popover > contents { background:$card; color:$fg; border:2px solid $edge; border-radius:0; box-shadow:4px 4px 0 $shadow; }
popover > arrow { background:transparent; border:none; box-shadow:none; }
popover list, popover row { background:transparent; border-radius:0; }
popover row:hover { background:$hover; }
tooltip, tooltip.background { background:$card; color:$fg; border:2px solid $edge; border-radius:0; box-shadow:3px 3px 0 $shadow; }
tooltip > box { background:transparent; }
toast { background:$card; color:$fg; border:2px solid $edge; border-radius:0; box-shadow:3px 3px 0 $shadow; }
 
scrollbar trough { background:$card; border-radius:0; }
scrollbar slider { background:$grad_to; background-image:linear-gradient(to right, $grad_from, $grad_to);
          border:2px solid $accent_edge; border-radius:0; min-width:10px; min-height:10px; }
 
.warn { color:$warn; }
.ok   { color:$ok; }
.terminal-frame { border-top:2px solid $edge; border-bottom:2px solid $edge; border-radius:0; }
scrolledwindow, viewport { background:transparent; }

@keyframes eh-flow { from { background-position:0% 50%; } to { background-position:300% 50%; } }
@keyframes eh-glow {
  0% { box-shadow:0 0 4px 0 alpha($grad_from, 0.5); }
  50% { box-shadow:0 0 18px 4px alpha($accent, 0.85); }
  100% { box-shadow:0 0 4px 0 alpha($grad_from, 0.5); } }
.important { padding:10px; margin:8px 6px; border:2px solid $accent_edge; background:$card;
  animation:eh-glow 2.4s ease-in-out infinite; }
.important-title { font-size:20px; font-weight:800; color:$grad_text; padding:8px 12px; margin:0;
  background-image:linear-gradient(90deg, $grad_from, $grad_to, $grad_from);
  background-size:300% 100%; animation:eh-flow 3s linear infinite; }
.important list.card-list { box-shadow:none; }
.important-detail { color:$fg; font-size:13px; }
""")
 
_PAL_DARK = dict(
    bg="#181326", fg="#e8e3f3", bar="#1e182f", edge="#4a3d6e", shadow="#0d0916", accent="#a855f7",
    accent_edge="#6b21a8", sub="#a29bb8", title="#d8b4fe", dim="#8f88a6", card="#2a2142", rowline="#3a3058",
    keycap="#3f3162", keycap_edge="#1b1430", keycap_fg="#f3e8ff", cmd="#e9d5ff", ghost_hover="#34285a",
    hover="#34285a", checked="#3b2d63", warn="#fca5a5", ok="#86efac")
_PAL_LIGHT = dict(
    bg="#f6f3fb", fg="#241c3a", bar="#ece7f6", edge="#b5a6d6", shadow="#d6cde8", accent="#a855f7",
    accent_edge="#7e22ce", sub="#5f5778", title="#7e22ce", dim="#6b6482", card="#ffffff", rowline="#e3dcf0",
    keycap="#ece4fa", keycap_edge="#c9bde3", keycap_fg="#3b1f6b", cmd="#581c87", ghost_hover="#ece4fa",
    hover="#ece4fa", checked="#e3d6fb", warn="#b91c1c", ok="#15803d")
 
# Градиент «оранжевый → фиолетовый» (как в PixelTweak). Края подобраны так, чтобы белый текст
# читался (контраст ≥ 4.5:1) на обоих концах; в тёмной и светлой теме значения одинаковы.
_eh_GRAD = dict(
    grad_from="#c2410c", grad_to="#7e22ce",
    grad_from_hover="#cf4510", grad_to_hover="#9333ea",
    grad_text="#ffffff")
_PAL_DARK.update(_eh_GRAD)
_PAL_LIGHT.update(_eh_GRAD)

CSS_DARK = _CSS_TPL.substitute(_PAL_DARK)
CSS_LIGHT = _CSS_TPL.substitute(_PAL_LIGHT)
 
# ════════════════════════════════════════════════════════════════════
#  КОМАНДЫ  (категория, команда, описание, опасная?)
#  <в угловых скобках> — место, куда надо подставить своё значение
# ════════════════════════════════════════════════════════════════════
COMMANDS = [
    # ── APT
    ("Обновление системы (APT)", "sudo apt update",
     "Обновляет СПИСОК доступных пакетов из репозиториев. Сами программы не меняет — это «посмотреть, что нового есть».", False),
    ("Обновление системы (APT)", "sudo apt full-upgrade",
     "Полное обновление: может удалять старые и ставить новые пакеты, если это нужно для обновления (например, новое ядро).", False),
    ("Обновление системы (APT)", "sudo apt dist-upgrade",
     "Старое название full-upgrade. Умно разрешает зависимости, обновляя систему целиком.", False),
    ("Обновление системы (APT)", "sudo apt install <пакет>",
     "Устанавливает программу по имени пакета. Например: sudo apt install vlc", False),
    ("Обновление системы (APT)", "sudo apt remove <пакет>",
     "Удаляет программу, но оставляет её файлы настроек.", False),
    ("Обновление системы (APT)", "sudo apt purge <пакет>",
     "Удаляет программу ВМЕСТЕ с настройками.", False),
    ("Обновление системы (APT)", "sudo apt autoremove",
     "Удаляет «осиротевшие» пакеты, которые ставились как зависимости и больше не нужны.", False),
    ("Обновление системы (APT)", "sudo apt autoclean",
     "Чистит кэш скачанных .deb-файлов, которые уже устарели.", False),
    ("Обновление системы (APT)", "sudo apt clean",
     "Полностью очищает кэш скачанных пакетов — освобождает место на диске.", False),
    ("Обновление системы (APT)", "apt search <слово>",
     "Ищет пакеты по слову в названии и описании.", False),
    ("Обновление системы (APT)", "apt show <пакет>",
     "Показывает подробную информацию о пакете: версию, размер, описание.", False),
    ("Обновление системы (APT)", "apt list --installed",
     "Список всех установленных пакетов.", False),
    ("Обновление системы (APT)", "apt list --upgradable",
     "Какие пакеты можно обновить (после apt update).", False),
    ("Обновление системы (APT)", "sudo apt --fix-broken install",
     "Пытается починить сломанные зависимости после неудачной установки.", False),
    # ── Пакеты
    ("Flatpak / dpkg", "flatpak list", "Список Flatpak-программ.", False),
    ("Flatpak / dpkg", "flatpak update", "Обновить все Flatpak-программы.", False),
    ("Flatpak / dpkg", "sudo dpkg -i <файл.deb>", "Установить скачанный .deb-файл вручную.", False),
    ("Flatpak / dpkg", "dpkg -l | grep <имя>", "Проверить, установлен ли пакет с таким именем.", False),
    # ── Файлы
    ("Файлы и папки", "pwd", "Показать, в какой папке вы сейчас находитесь.", False),
    ("Файлы и папки", "ls -la", "Список файлов (включая скрытые) с правами, размером и датой.", False),
    ("Файлы и папки", "cd <папка>", "Перейти в папку. «cd ..» — на уровень вверх, «cd ~» — домой.", False),
    ("Файлы и папки", "mkdir -p <папка>", "Создать папку (и все родительские, если их нет).", False),
    ("Файлы и папки", "touch <файл>", "Создать пустой файл или обновить время изменения.", False),
    ("Файлы и папки", "cp -r <откуда> <куда>", "Копировать файл или папку (-r — рекурсивно).", False),
    ("Файлы и папки", "mv <откуда> <куда>", "Переместить или переименовать файл/папку.", False),
    ("Файлы и папки", "rm <файл>", "Удалить файл. В корзину НЕ попадает — удаляется навсегда!", True),
    ("Файлы и папки", "rm -r <папка>", "Удалить папку со всем содержимым. Навсегда! Проверяйте путь дважды.", True),
    ("Файлы и папки", "cat <файл>", "Вывести содержимое файла в терминал.", False),
    ("Файлы и папки", "less <файл>", "Постранично читать файл (q — выход, / — поиск).", False),
    ("Файлы и папки", "tail -f <файл>", "Следить за концом файла в реальном времени (удобно для логов).", False),
    ("Файлы и папки", "nano <файл>", "Простой текстовый редактор в терминале (Ctrl+O — сохранить, Ctrl+X — выход).", False),
    ("Файлы и папки", 'find ~ -name "<имя>"', "Найти файл по имени в домашней папке.", False),
    ("Файлы и папки", 'grep -rn "<текст>" .', "Найти текст внутри файлов текущей папки.", False),
    ("Файлы и папки", "du -sh *", "Размер каждого файла и папки в текущей директории.", False),
    ("Файлы и папки", "chmod +x <файл>", "Разрешить запуск файла как программы.", False),
    ("Файлы и папки", "sudo chown $USER:$USER <файл>", "Сделать себя владельцем файла.", False),
    ("Файлы и папки", "tar -czf <архив.tar.gz> <папка>", "Упаковать папку в архив tar.gz.", False),
    ("Файлы и папки", "tar -xzf <архив.tar.gz>", "Распаковать архив tar.gz.", False),
    ("Файлы и папки", "ln -s <цель> <ссылка>", "Создать символическую ссылку (как ярлык).", False),
    # ── Система
    ("Информация о системе", "uname -a", "Версия ядра и архитектура.", False),
    ("Информация о системе", "lsb_release -a", "Какая версия системы установлена.", False),
    ("Информация о системе", "hostnamectl", "Имя компьютера, ОС, ядро, виртуализация.", False),
    ("Информация о системе", "uptime", "Сколько времени система работает и средняя нагрузка.", False),
    ("Информация о системе", "whoami", "Под каким пользователем вы работаете.", False),
    ("Информация о системе", "df -h", "Свободное и занятое место на дисках.", False),
    ("Информация о системе", "free -h", "Использование оперативной памяти и swap.", False),
    ("Информация о системе", "lscpu", "Информация о процессоре.", False),
    ("Информация о системе", "lsblk", "Дерево дисков и разделов.", False),
    ("Информация о системе", "lspci", "Список PCI-устройств (видеокарта, сеть и т.д.).", False),
    ("Информация о системе", "lsusb", "Список подключённых USB-устройств.", False),
    ("Информация о системе", "ip a", "Сетевые интерфейсы и IP-адреса.", False),
    ("Информация о системе", "ping -c 4 8.8.8.8", "Проверить связь с интернетом (4 пакета).", False),
    ("Информация о системе", "ss -tulpn", "Какие программы слушают какие сетевые порты.", False),
    # ── Процессы и службы
    ("Процессы и службы", "top", "Монитор процессов (q — выход).", False),
    ("Процессы и службы", "htop", "Удобный монитор процессов (sudo apt install htop).", False),
    ("Процессы и службы", "ps aux | grep <имя>", "Найти запущенный процесс по имени.", False),
    ("Процессы и службы", "kill <PID>", "Завершить процесс по номеру. kill -9 — принудительно.", False),
    ("Процессы и службы", "killall <имя>", "Завершить все процессы с таким именем.", False),
    ("Процессы и службы", "systemctl status <сервис>", "Статус службы (например: ssh, NetworkManager).", False),
    ("Процессы и службы", "sudo systemctl restart <сервис>", "Перезапустить службу.", False),
    ("Процессы и службы", "systemctl --failed", "Показать службы, которые не смогли запуститься.", False),
    ("Процессы и службы", "journalctl -xe", "Последние системные сообщения с пояснениями (для поиска ошибок).", False),
    ("Процессы и службы", "journalctl -b -p err", "Только ошибки с момента последней загрузки.", False),
    ("Процессы и службы", "dmesg | tail", "Последние сообщения ядра (драйверы, USB, диски).", False),
    ("Процессы и службы", "sudo reboot", "Перезагрузить компьютер.", True),
    ("Процессы и службы", "sudo shutdown now", "Выключить компьютер немедленно.", True),
    # ── Прочее
    ("CacheClean (вкл/выкл)", "sudo chmod -x /usr/share/cacheclean/cacheclean.sh",
     "ОТКЛЮЧАЕТ скрипт очистки кэша: у файла снимается право на запуск. Сам файл остаётся на месте и не удаляется, "
     "так что его можно включить обратно командой ниже.", False),
    ("CacheClean (вкл/выкл)", "sudo chmod +x /usr/share/cacheclean/cacheclean.sh",
     "ВКЛЮЧАЕТ скрипт очистки кэша обратно: возвращает право на запуск. Это пара к команде выше.", False),
    ("Полезное", "history", "История ваших команд. Ctrl+R — поиск по ней.", False),
    ("Полезное", "man <команда>", "Справка по команде (q — выход).", False),
    ("Полезное", "<команда> --help", "Краткая подсказка по команде.", False),
    ("Полезное", "sudo !!", "Повторить предыдущую команду с sudo.", False),
    ("Полезное", "which <команда>", "Где лежит программа.", False),
    ("Полезное", "echo $PATH", "Список папок, где система ищет программы.", False),
    ("Полезное", "clear", "Очистить экран терминала (Ctrl+L).", False),
    ("Полезное", "sudo ufw status", "Состояние брандмауэра.", False),
    ("Полезное", "sudo ufw enable", "Включить брандмауэр.", False),
    ("Полезное", "gsettings list-recursively org.gnome.desktop.wm.keybindings",
     "Показать все клавиатурные сочетания управления окнами GNOME.", False),
]
 
# ════════════════════════════════════════════════════════════════════
#  ГОРЯЧИЕ КЛАВИШИ: что анализируем
# ════════════════════════════════════════════════════════════════════
DOCK_KEYS = {"shortcut", "app-hotkey-1"}
SCHEMAS = [
    ("org.gnome.desktop.wm.keybindings", "🪟 Окна и рабочие столы", None),
    ("org.gnome.shell.keybindings", "🐚 GNOME Shell", None),
    ("org.gnome.mutter.keybindings", "🧱 Mutter: мозаика и мониторы", None),
    ("org.gnome.mutter.wayland.keybindings", "🌊 Wayland", None),
    ("org.gnome.settings-daemon.plugins.media-keys", "🎛 Система и мультимедиа", None),
    ("org.gnome.shell.extensions.dash-to-dock", "⚓ Док", DOCK_KEYS),
]
CUSTOM_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys"
 
KEY_RU = {
    # окна
    "close": "Закрыть окно", "minimize": "Свернуть окно", "maximize": "Развернуть окно",
    "unmaximize": "Восстановить размер окна", "toggle-maximized": "Развернуть / восстановить окно",
    "toggle-fullscreen": "Полноэкранный режим", "show-desktop": "Показать рабочий стол",
    "switch-windows": "Переключение между окнами", "switch-windows-backward": "Переключение между окнами (назад)",
    "switch-applications": "Переключение между приложениями",
    "switch-applications-backward": "Переключение между приложениями (назад)",
    "switch-group": "Переключение между окнами одного приложения",
    "switch-group-backward": "Окна одного приложения (назад)",
    "cycle-windows": "Циклический перебор окон", "cycle-windows-backward": "Перебор окон (назад)",
    "cycle-group": "Перебор окон группы", "cycle-group-backward": "Перебор окон группы (назад)",
    "switch-to-workspace-left": "Рабочий стол слева", "switch-to-workspace-right": "Рабочий стол справа",
    "switch-to-workspace-up": "Рабочий стол выше", "switch-to-workspace-down": "Рабочий стол ниже",
    "switch-to-workspace-last": "Последний рабочий стол",
    "move-to-workspace-left": "Переместить окно на рабочий стол слева",
    "move-to-workspace-right": "Переместить окно на рабочий стол справа",
    "move-to-workspace-up": "Переместить окно на рабочий стол выше",
    "move-to-workspace-down": "Переместить окно на рабочий стол ниже",
    "move-to-workspace-last": "Переместить окно на последний рабочий стол",
    "move-to-monitor-left": "Окно на монитор слева", "move-to-monitor-right": "Окно на монитор справа",
    "move-to-monitor-up": "Окно на монитор выше", "move-to-monitor-down": "Окно на монитор ниже",
    "toggle-on-all-workspaces": "Окно на всех рабочих столах",
    "activate-window-menu": "Меню окна", "begin-move": "Переместить окно с клавиатуры",
    "begin-resize": "Изменить размер окна с клавиатуры", "lower": "Опустить окно под остальные",
    "raise": "Поднять окно над остальными", "raise-or-lower": "Поднять / опустить окно",
    "panel-run-dialog": "Окно «Выполнить команду»", "panel-main-menu": "Главное меню",
    "switch-input-source": "Следующая раскладка клавиатуры",
    "switch-input-source-backward": "Предыдущая раскладка клавиатуры",
    # shell
    "toggle-overview": "Обзор окон (Activities)", "toggle-application-view": "Все приложения",
    "toggle-message-tray": "Календарь и уведомления", "focus-active-notification": "Фокус на уведомлении",
    "screenshot": "Снимок всего экрана", "screenshot-window": "Снимок окна",
    "show-screenshot-ui": "Скриншот / запись экрана (интерфейс)",
    "show-screen-recording-ui": "Запись экрана", "toggle-quick-settings": "Быстрые настройки",
    "open-application-menu": "Меню приложения", "shift-overview-up": "Обзор: сдвиг вверх",
    "shift-overview-down": "Обзор: сдвиг вниз", "toggle-tiled-left": "Прижать окно к левой половине",
    "toggle-tiled-right": "Прижать окно к правой половине", "switch-monitor": "Режим мониторов (дублировать/расширить)",
    "rotate-monitor": "Повернуть экран", "cancel-input-capture": "Отменить захват ввода",
    # media-keys
    "terminal": "Открыть терминал", "home": "Домашняя папка", "www": "Открыть браузер",
    "email": "Почта", "calculator": "Калькулятор", "search": "Поиск", "help": "Справка",
    "screensaver": "Заблокировать экран", "logout": "Меню выключения / выхода",
    "volume-up": "Громкость +", "volume-down": "Громкость −", "volume-mute": "Выключить звук",
    "mic-mute": "Выключить микрофон", "play": "Воспроизведение", "pause": "Пауза",
    "stop": "Стоп", "next": "Следующий трек", "previous": "Предыдущий трек", "eject": "Извлечь диск",
    "screenreader": "Экранный диктор", "magnifier": "Лупа (экранная)",
    "magnifier-zoom-in": "Лупа: приблизить", "magnifier-zoom-out": "Лупа: отдалить",
    "on-screen-keyboard": "Экранная клавиатура", "increase-text-size": "Увеличить текст",
    "decrease-text-size": "Уменьшить текст", "toggle-contrast": "Высокий контраст",
    "control-center": "Параметры системы", "touchpad-toggle": "Вкл/выкл тачпад",
    "touchpad-on": "Включить тачпад", "touchpad-off": "Выключить тачпад",
    "screen-brightness-up": "Яркость экрана +", "screen-brightness-down": "Яркость экрана −",
    "keyboard-brightness-up": "Подсветка клавиатуры +", "keyboard-brightness-down": "Подсветка клавиатуры −",
    "keyboard-brightness-toggle": "Подсветка клавиатуры вкл/выкл", "power": "Кнопка питания",
    "suspend": "Ждущий режим", "hibernate": "Гибернация", "rfkill": "Режим «в самолёте»",
    "rotate-video-lock": "Блокировка поворота экрана", "playback-rewind": "Перемотка назад",
    "playback-forward": "Перемотка вперёд", "playback-repeat": "Повтор", "playback-random": "Случайный порядок",
    "media": "Медиаплеер", "battery": "Показать заряд батареи", "shortcut": "Показать док (фокус на док)",
    "app-hotkey-1": "Запустить приложение из дока по номеру (Super+1 … Super+9)",
}
KEY_PATTERNS = [
    (r"switch-to-workspace-(\d+)", "Перейти на рабочий стол {}"),
    (r"move-to-workspace-(\d+)", "Переместить окно на рабочий стол {}"),
    (r"switch-to-application-(\d+)", "Открыть приложение №{} из дока"),
]
 
MODS = {"Primary": "Ctrl", "Control": "Ctrl", "Ctrl": "Ctrl", "Shift": "Shift", "Alt": "Alt",
        "Mod1": "Alt", "Super": "Super", "Mod4": "Super", "Meta": "Meta", "Hyper": "Hyper",
        "Release": "(отпустить)"}
KEYS = {"Return": "Enter", "Page_Up": "PgUp", "Page_Down": "PgDn", "Prior": "PgUp", "Next": "PgDn",
        "Print": "PrtSc", "Escape": "Esc", "space": "Space", "minus": "−", "plus": "+",
        "Above_Tab": "` (над Tab)", "grave": "`", "Left": "←", "Right": "→", "Up": "↑", "Down": "↓",
        "BackSpace": "⌫", "Delete": "Del", "comma": ",", "period": ".", "slash": "/",
        "bracketleft": "[", "bracketright": "]", "Super_L": "Super", "Super_R": "Super",
        "XF86AudioRaiseVolume": "Vol+", "XF86AudioLowerVolume": "Vol−", "XF86AudioMute": "Mute",
        "XF86AudioPlay": "Play", "XF86AudioPause": "Pause", "XF86AudioStop": "Stop",
        "XF86AudioNext": "Next", "XF86AudioPrev": "Prev", "XF86MonBrightnessUp": "Bright+",
        "XF86MonBrightnessDown": "Bright−", "XF86AudioMicMute": "MicMute", "XF86Calculator": "Calc",
        "XF86WWW": "WWW", "XF86Mail": "Mail", "XF86HomePage": "Home", "XF86Search": "Search"}
 
TERMINAL_SHORTCUTS = [
    ("Скопировать в терминале", "", ["<Primary><Shift>c"]),
    ("Вставить в терминале", "", ["<Primary><Shift>v"]),
    ("Новая вкладка терминала", "", ["<Primary><Shift>t"]),
    ("Новое окно терминала", "", ["<Primary><Shift>n"]),
    ("Прервать запущенную команду", "SIGINT", ["<Primary>c"]),
    ("Конец ввода / выйти из терминала", "EOF", ["<Primary>d"]),
    ("Очистить экран", "clear", ["<Primary>l"]),
    ("Поиск по истории команд", "reverse-search", ["<Primary>r"]),
    ("В начало строки", "", ["<Primary>a"]),
    ("В конец строки", "", ["<Primary>e"]),
    ("Удалить всё слева от курсора", "", ["<Primary>u"]),
    ("Удалить всё справа от курсора", "", ["<Primary>k"]),
    ("Удалить слово слева", "", ["<Primary>w"]),
    ("Автодополнение имён и команд", "", ["Tab"]),
    ("Приостановить программу (вернуть: fg)", "SIGTSTP", ["<Primary>z"]),
    ("Последний аргумент предыдущей команды", "", ["<Alt>period"]),
]
GENERAL_SHORTCUTS = [
    ("Копировать", "", ["<Primary>c"]), ("Вставить", "", ["<Primary>v"]),
    ("Вырезать", "", ["<Primary>x"]), ("Отменить действие", "", ["<Primary>z"]),
    ("Выделить всё", "", ["<Primary>a"]), ("Поиск на странице / в файле", "", ["<Primary>f"]),
    ("Сохранить", "", ["<Primary>s"]), ("Новая вкладка в браузере", "", ["<Primary>t"]),
    ("Закрыть вкладку", "", ["<Primary>w"]),
]
 
 
def tr_items(lst):
    return [(T(d), s, a) for d, s, a in lst]
 
 
def terminal_sections():
    return [(T("💻 Терминал и командная строка"), tr_items(TERMINAL_SHORTCUTS)),
            (T("📝 Общие для программ"), tr_items(GENERAL_SHORTCUTS))]
 
 
def looks_accel(a: str) -> bool:
    if not a or a == "disabled" or a.startswith("/"):
        return False
    if "<" in a:
        return True
    return bool(re.fullmatch(r"(XF86\w+|F\d{1,2}|Print|Pause|Home|Escape|Cancel|Super_[LR]|Num_Lock|Scroll_Lock)", a))
 
 
def parse_accels(val: str):
    v = val.strip()
    if v.startswith("@as"):
        v = v[3:].strip()
    try:
        x = ast.literal_eval(v)
    except Exception:
        return []
    if isinstance(x, str):
        x = [x]
    if not isinstance(x, (list, tuple)):
        return []
    return [a for a in x if isinstance(a, str) and looks_accel(a)]
 
 
def pretty_accel(accel: str):
    mods = re.findall(r"<(\w+)>", accel)
    key = re.sub(r"<\w+>", "", accel)
    parts = [T(MODS.get(m, m)) for m in mods]
    if key:
        if key in KEYS:
            k = T(KEYS[key])
        elif key.startswith("XF86"):
            k = key[4:]
        elif len(key) == 1:
            k = key.upper()
        else:
            k = key
        parts.append(k)
    return parts
 
 
# ── системные переводы (gettext) — названия клавиш на выбранном языке
GCC_DOMAINS = ("gnome-control-center-2.0", "gnome-control-center", "gnome-settings-daemon", "mutter", "gnome-shell")
LOCALE_DIRS = ("/usr/share/locale-langpack", "/usr/share/locale")
 
 
def gettext_langs():
    if _eh_CUR == "en":
        return []
    langs = [_eh_CUR]
    base = _eh_CUR.split("_")[0]
    if base != _eh_CUR:
        langs.append(base)
    return langs
 
 
def _get_trans(domain):
    t = _TRANS.get(domain)
    if t is None:
        t = gettext.NullTranslations()
        langs = gettext_langs()
        if langs:
            for d in LOCALE_DIRS:
                try:
                    t = gettext.translation(domain, d, languages=langs)
                    break
                except Exception:
                    continue
        _TRANS[domain] = t
    return t
 
 
def _gt(domain, msg, ctx=None):
    if not domain or _eh_CUR == "en":
        return msg
    t = _get_trans(domain)
    try:
        if ctx:
            m = ctx + "\x04" + msg
            r = t.gettext(m)
            return msg if r == m else r
        return t.gettext(msg)
    except Exception:
        return msg
 
 
def sys_tr(domains, msg, ctx=None):
    for d in domains:
        if not d:
            continue
        r = _gt(d, msg, ctx)
        if r != msg:
            return r
    # системного перевода нет: пробуем встроенную офлайн-таблицу (если есть), иначе оригинал
    return mt(msg) if UI_LANG == "auto" else msg
 
 
def describe_key(schema, key, gcc, summaries):
    if UI_LANG == "ru":
        if key in KEY_RU:
            return KEY_RU[key]
        for pat, tpl in KEY_PATTERNS:
            m = re.fullmatch(pat, key)
            if m:
                return tpl.format(m.group(1))
        return gcc.get((schema, key)) or summaries.get((schema, key)) or key
    # другие языки: сначала системные (переведённые) описания GNOME
    if schema.endswith("dash-to-dock") and key in DOCK_KEYS:
        return T(KEY_RU[key])
    v = gcc.get((schema, key)) or summaries.get((schema, key))
    if v:
        return v
    for pat, tpl in KEY_PATTERNS:
        m = re.fullmatch(pat, key)
        if m:
            return T(tpl).format(m.group(1))
    return key
 
 
def run_out(cmd, timeout=6):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
 
 
def load_summaries(ids):
    res = {}
    for p in glob.glob("/usr/share/glib-2.0/schemas/*.gschema.xml"):
        try:
            txt = open(p, encoding="utf-8").read()
            if not any(f'"{i}"' in txt for i in ids):
                continue
            root = ET.fromstring(txt)
        except Exception:
            continue
        for sc in root.iter("schema"):
            sid = sc.get("id")
            if sid not in ids:
                continue
            dom = sc.get("gettext-domain") or root.get("gettext-domain")
            for k in sc.findall("key"):
                s = k.find("summary")
                if s is not None and s.text:
                    text = s.text.strip()
                    res[(sid, k.get("name"))] = sys_tr((dom,) + GCC_DOMAINS, text, s.get("context"))
    return res
 
 
def load_gcc_descriptions():
    res = {}
    for p in glob.glob("/usr/share/gnome-control-center/keybindings/*.xml"):
        try:
            root = ET.parse(p).getroot()
        except Exception:
            continue
        for ents in root.iter("KeyListEntries"):
            schema = ents.get("schema")
            domains = (ents.get("package"),) + GCC_DOMAINS
            for e in ents.findall("KeyListEntry"):
                if schema and e.get("name") and e.get("description"):
                    res[(schema, e.get("name"))] = sys_tr(domains, e.get("description"))
    return res
 
 
def analyze_shortcuts():
    """Читает реальные комбинации системы. Возвращает (секции, статистика)."""
    stats = {"schemas": 0, "count": 0, "gsettings": True}
    sections = []
    try:
        have = set(run_out(["gsettings", "list-schemas"]).split())
    except Exception:
        have = set()
        stats["gsettings"] = False
    summaries = load_summaries({s[0] for s in SCHEMAS})
    gcc = load_gcc_descriptions()
 
    for schema, title, allow in SCHEMAS:
        if schema not in have:
            continue
        try:
            out = run_out(["gsettings", "list-recursively", schema])
        except Exception:
            continue
        items = []
        for line in out.splitlines():
            parts = line.split(" ", 2)
            if len(parts) < 3:
                continue
            _, key, val = parts
            if allow and key not in allow:
                continue
            accels = parse_accels(val)
            if accels:
                items.append((describe_key(schema, key, gcc, summaries), schema.split(".")[-1] + " · " + key, accels))
        if items:
            items.sort(key=lambda i: i[0].lower())
            sections.append((T(title), items))
            stats["schemas"] += 1
            stats["count"] += len(items)
 
    # пользовательские
    try:
        raw = run_out(["gsettings", "get", CUSTOM_SCHEMA, "custom-keybindings"]).strip()
        if raw.startswith("@as"):
            raw = raw[3:].strip()
        paths = ast.literal_eval(raw) if raw else []
        items = []
        for path in paths:
            sch = f"{CUSTOM_SCHEMA}.custom-keybinding:{path}"
            g = lambda k: ast.literal_eval(run_out(["gsettings", "get", sch, k]).strip() or "''")
            name, cmd, bind = g("name"), g("command"), g("binding")
            if looks_accel(bind):
                items.append((name or T("Без названия"),
                              L("команда: {cmd}", "command: {cmd}", "命令：{cmd}").format(cmd=cmd), [bind]))
        if items:
            sections.append((T("⭐ Ваши собственные сочетания"), items))
            stats["count"] += len(items)
    except Exception:
        pass
 
    sections.extend(terminal_sections())
    return sections, stats
 
 
# ════════════════════════════════════════════════════════════════════
#  ПЕСОЧНИЦА: файлы, движок, запуск
# ════════════════════════════════════════════════════════════════════
ZSHRC = r'''# EasyHelper sandbox zsh
export LANG=C.UTF-8
export TERM=${TERM:-xterm-256color}
HISTFILE=~/.zsh_history
HISTSIZE=50000
SAVEHIST=50000
if [ -r /opt/easyhelper/seed_history ] && [ ! -s "$HISTFILE" ]; then
  cp /opt/easyhelper/seed_history "$HISTFILE" 2>/dev/null
fi
setopt APPEND_HISTORY SHARE_HISTORY INC_APPEND_HISTORY HIST_IGNORE_DUPS HIST_REDUCE_BLANKS
setopt AUTO_CD INTERACTIVE_COMMENTS PROMPT_SUBST
autoload -Uz compinit && compinit -u -d ~/.zcompdump
zstyle ':completion:*' menu select
zstyle ':completion:*' matcher-list 'm:{a-z}={A-Z}'
zstyle ':completion:*' list-colors ''
autoload -Uz colors && colors
bindkey -e
bindkey '^[[A' history-beginning-search-backward
bindkey '^[OA' history-beginning-search-backward
bindkey '^[[B' history-beginning-search-forward
bindkey '^[OB' history-beginning-search-forward
bindkey '^[[3~' delete-char
bindkey '^[[H' beginning-of-line
bindkey '^[[F' end-of-line
PROMPT='%F{141}sandbox%f%F{245}@%f%F{51}easyhelper%f %F{221}%~%f %F{141}❯%f '
alias ls='ls --color=auto' ll='ls -alF --color=auto' la='ls -A --color=auto' grep='grep --color=auto'
precmd() { print -Pn "\e]0;sandbox:%~\a" }
ZSH_AUTOSUGGEST_STRATEGY=(history completion)
ZSH_AUTOSUGGEST_HIGHLIGHT_STYLE='fg=244'
for f in /usr/share/zsh-autosuggestions/zsh-autosuggestions.zsh \
         /usr/share/zsh/plugins/zsh-autosuggestions/zsh-autosuggestions.zsh; do
  [ -r "$f" ] && source "$f" && break
done
# подсветка синтаксиса — строго последней
for f in /usr/share/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh \
         /usr/share/zsh/plugins/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh; do
  [ -r "$f" ] && source "$f" && break
done
print -P "%F{141}${EH_MSG1A:-EasyHelper sandbox}%f${EH_MSG1B}"
print -P "%F{245}${EH_MSG2}%f\n"
'''
 
DOCKERFILE = '''FROM docker.io/library/ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8
RUN apt-get update && apt-get install -y --no-install-recommends \\
    zsh zsh-autosuggestions zsh-syntax-highlighting sudo ca-certificates locales \\
    nano vim-tiny curl wget git htop tree less man-db manpages procps psmisc \\
    iputils-ping iproute2 net-tools dnsutils file zip unzip lsb-release \\
    bash-completion pciutils usbutils bsdmainutils unminimize \\
    && (yes | unminimize || true)
RUN useradd -m -s /usr/bin/zsh -G sudo user \\
    && echo 'user ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/user && chmod 0440 /etc/sudoers.d/user
COPY --chown=user:user zshrc /home/user/.zshrc
COPY seed_history /opt/easyhelper/seed_history
USER user
WORKDIR /home/user
CMD ["zsh"]
'''
 
# аргументы: $1 движок, $2 образ, $3 папка, $4 имя, $5/$6/$7 — сообщения
BOOT_SCRIPT = r'''
engine="$1"; img="$2"; dir="$3"; name="$4"
"$engine" rm -f "$name" >/dev/null 2>&1
if ! "$engine" image inspect "$img" >/dev/null 2>&1; then
  echo "$5"
  "$engine" build -t "$img" "$dir" || { echo "$6"; read -rsn1 -p "$7"; exit 1; }
fi
exec "$engine" run --rm -it --name "$name" --hostname easyhelper --memory 1g --pids-limit 512 --security-opt no-new-privileges=false \
  -e TERM=xterm-256color -e COLORTERM=truecolor -e EH_MSG1A -e EH_MSG1B -e EH_MSG2 "$img"
'''
 
 
# ── обёртки для режима bubblewrap (там sudo не работает: ядро запрещает повышение привилегий)
SHIM_SUDO = r'''#!/bin/bash
# EasyHelper sandbox: эмуляция sudo (повышать права не нужно и нельзя)
while [ $# -gt 0 ]; do
  case "$1" in
    -u|-g|-h|-p|-C|-D|-R|-T|-U) shift 2 ;;
    --) shift; break ;;
    -*) shift ;;
    *) break ;;
  esac
done
if [ $# -eq 0 ]; then
  exec "${SHELL:-/bin/bash}"
fi
exec "$@"
'''

SHIM_APT = r'''#!/bin/bash
# EasyHelper sandbox: безопасная имитация apt (настоящая система не меняется)
me="${0##*/}"
sub=""
pk=()
for a in "$@"; do
  case "$a" in
    -*) ;;
    *) if [ -z "$sub" ]; then sub="$a"; else pk+=("$a"); fi ;;
  esac
done
note() { printf '\033[2m%s\033[0m\n' "${EH_MSG3:-[sandbox] simulated}"; }
lists() {
  echo "Reading package lists... Done"
  echo "Building dependency tree... Done"
  echo "Reading state information... Done"
}
case "$sub" in
  update)
    sleep 0.4
    echo "Hit:1 http://archive.ubuntu.com/ubuntu noble InRelease"
    echo "Hit:2 http://archive.ubuntu.com/ubuntu noble-updates InRelease"
    echo "Hit:3 http://archive.ubuntu.com/ubuntu noble-backports InRelease"
    echo "Hit:4 http://security.ubuntu.com/ubuntu noble-security InRelease"
    lists
    echo "All packages are up to date."
    note ;;
  upgrade|full-upgrade|dist-upgrade)
    sleep 0.3
    lists
    echo "Calculating upgrade... Done"
    echo "0 upgraded, 0 newly installed, 0 to remove and 0 not upgraded."
    note ;;
  autoremove|autopurge)
    lists
    echo "0 upgraded, 0 newly installed, 0 to remove and 0 not upgraded."
    note ;;
  autoclean|auto-clean)
    lists
    note ;;
  clean)
    note ;;
  install|reinstall)
    lists
    if [ ${#pk[@]} -gt 0 ]; then
      echo "The following NEW packages will be installed:"
      echo "  ${pk[*]}"
    fi
    echo "0 upgraded, ${#pk[@]} newly installed, 0 to remove and 0 not upgraded."
    for p in "${pk[@]}"; do echo "Setting up $p ..."; done
    note ;;
  remove|purge)
    lists
    if [ ${#pk[@]} -gt 0 ]; then
      echo "The following packages will be REMOVED:"
      echo "  ${pk[*]}"
    fi
    echo "0 upgraded, 0 newly installed, ${#pk[@]} to remove and 0 not upgraded."
    for p in "${pk[@]}"; do echo "Removing $p ..."; done
    note ;;
  *)
    exec "/usr/bin/$me" "$@" ;;
esac
'''


def write_shims():
    d = APP_DIR / "bwrap-bin"
    d.mkdir(parents=True, exist_ok=True)
    for name, body in (("sudo", SHIM_SUDO), ("apt", SHIM_APT), ("apt-get", SHIM_APT)):
        p = d / name
        p.write_text(body, encoding="utf-8")
        p.chmod(0o755)
    return d


def prepare_files():
    ctx = APP_DIR / "build"
    ctx.mkdir(parents=True, exist_ok=True)
    seen, hist = set(), []
    for _, cmd, _, danger in COMMANDS:
        if "<" in cmd or danger or cmd in seen:
            continue
        seen.add(cmd)
        hist.append(cmd)
    seed = "\n".join(hist) + "\n"
    (ctx / "Dockerfile").write_text(DOCKERFILE, encoding="utf-8")
    (ctx / "zshrc").write_text(ZSHRC, encoding="utf-8")
    (ctx / "seed_history").write_text(seed, encoding="utf-8")
    (APP_DIR / "passwd").write_text(
        "root:x:0:0:root:/root:/bin/sh\nuser:x:1000:1000:user:/home/user:/usr/bin/zsh\n"
        "nobody:x:65534:65534:nobody:/nonexistent:/usr/sbin/nologin\n", encoding="utf-8")
    (APP_DIR / "group").write_text("root:x:0:\nuser:x:1000:\nnogroup:x:65534:\n", encoding="utf-8")
    write_shims()
    h = hashlib.sha1((DOCKERFILE + ZSHRC + seed).encode()).hexdigest()[:8]
    return ctx, f"easyhelper-sandbox:{h}"
 
 
def detect_engine():
    for e in ("podman", "docker"):
        if shutil.which(e):
            try:
                if subprocess.run([e, "info"], capture_output=True, timeout=20).returncode == 0:
                    return e
            except Exception:
                pass
    return "bwrap" if shutil.which("bwrap") else None
 
 
def bwrap_argv():
    zsh = shutil.which("zsh")
    zsh = os.path.realpath(zsh) if zsh else None
    use_zsh = bool(zsh and zsh.startswith("/usr/"))
    shell = [zsh] if use_zsh else ["/usr/bin/bash", "--noprofile", "--norc", "-i"]
    ctx = APP_DIR / "build"
    a = ["bwrap", "--unshare-all", "--share-net", "--die-with-parent", "--uid", "1000", "--gid", "1000",
         "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin", "--symlink", "usr/sbin", "/sbin",
         "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
         "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/run", "--tmpfs", "/home/user",
         "--ro-bind-try", "/etc/alternatives", "/etc/alternatives",
         "--ro-bind-try", "/etc/ld.so.cache", "/etc/ld.so.cache",
         "--ro-bind-try", "/etc/ssl", "/etc/ssl",
         "--ro-bind-try", "/etc/resolv.conf", "/etc/resolv.conf",
         "--ro-bind-try", "/run/systemd/resolve", "/run/systemd/resolve",
         "--ro-bind-try", "/etc/hosts", "/etc/hosts",
         "--ro-bind", str(APP_DIR / "passwd"), "/etc/passwd", "--ro-bind", str(APP_DIR / "group"), "/etc/group",
         "--ro-bind", str(ctx / "zshrc"), "/home/user/.zshrc",
         "--ro-bind", str(ctx / "seed_history"), "/opt/easyhelper/seed_history",
         "--ro-bind", str(APP_DIR / "bwrap-bin"), "/opt/easyhelper/bin",
         "--ro-bind-try", "/etc/apt", "/etc/apt",
         "--ro-bind-try", "/var/lib/dpkg", "/var/lib/dpkg",
         "--ro-bind-try", "/var/lib/apt/lists", "/var/lib/apt/lists",
         "--ro-bind-try", "/var/cache/apt", "/var/cache/apt",
         "--setenv", "HOME", "/home/user", "--setenv", "USER", "user", "--setenv", "LANG", "C.UTF-8",
         "--setenv", "TERM", "xterm-256color", "--setenv", "COLORTERM", "truecolor",
         "--setenv", "PATH", "/opt/easyhelper/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
         "--setenv", "EH_MSG1A", os.environ.get("EH_MSG1A", ""),
         "--setenv", "EH_MSG1B", os.environ.get("EH_MSG1B", ""),
         "--setenv", "EH_MSG2", os.environ.get("EH_MSG2", ""),
         "--setenv", "EH_MSG3", os.environ.get("EH_MSG3", ""),
         "--setenv", "PS1", r"\[\e[35m\]sandbox\[\e[0m\]@easyhelper \w $ ",
         "--setenv", "PROMPT_COMMAND", r'printf "\033]0;sandbox:%s\007" "$PWD"',
         "--chdir", "/home/user"]
    return a + shell, use_zsh
 
 
# ════════════════════════════════════════════════════════════════════
#  ВСПОМОГАТЕЛЬНОЕ ДЛЯ VTE
# ════════════════════════════════════════════════════════════════════
def rgba(r, g, b, a=1.0):
    c = Gdk.RGBA()
    c.red, c.green, c.blue, c.alpha = r, g, b, a
    return c
 
 
def style_terminal(t):
    t.set_font(Pango.FontDescription("Unifont,VT323,Monospace 12"))
    try:
        t.set_cursor_shape(Vte.CursorShape.BLOCK)
    except Exception:
        pass
    t.set_color_foreground(rgba(0.90, 0.88, 0.94))
    t.set_color_background(rgba(0, 0, 0, 0.62))          # чёрный полупрозрачный
    t.set_color_cursor(rgba(0.66, 0.33, 0.97))
    t.set_scrollback_lines(20000)
    t.set_scroll_on_keystroke(True)
    t.set_audible_bell(False)
    t.set_allow_hyperlink(True)
    t.set_hexpand(True)
    t.set_vexpand(True)
    kc = Gtk.EventControllerKey()
    kc.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
 
    def pressed(_c, keyval, _code, state):
        m = state & Gtk.accelerator_get_default_mod_mask()
        if m == (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK):
            if keyval in (Gdk.KEY_C, Gdk.KEY_c):
                t.copy_clipboard_format(Vte.Format.TEXT)
                return True
            if keyval in (Gdk.KEY_V, Gdk.KEY_v):
                t.paste_clipboard()
                return True
        return False
 
    kc.connect("key-pressed", pressed)
    t.add_controller(kc)
 
 
def spawn(term, argv, on_pid=None, cwd=None):
    def cb(_t, pid, err, *_a):
        if err:
            print("spawn error:", err)
        elif on_pid:
            on_pid(pid)
 
    args = (Vte.PtyFlags.DEFAULT, cwd, argv, None, GLib.SpawnFlags.DEFAULT, None, None, -1, None, cb)
    try:
        term.spawn_async(*args)
    except TypeError:
        term.spawn_async(*args, None)
 
 
def term_feed_text(term, text):
    data = text.replace("\n", "\r\n").encode()
    try:
        term.feed(data)
    except TypeError:
        term.feed(data.decode(), -1)
 
 
def term_feed_child(term, data: bytes):
    try:
        term.feed_child(data)
    except TypeError:
        term.feed_child(data.decode(), -1)
 
 
# ════════════════════════════════════════════════════════════════════
#  ЛОГОТИП
# ════════════════════════════════════════════════════════════════════
def load_logo(height=64):
    """Картинка-логотип. Если файла нет или он битый — возвращает None."""
    try:
        if not os.path.isfile(LOGO_PATH):
            return None
        pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(LOGO_PATH, -1, height, True)
        pic = Gtk.Picture.new_for_paintable(Gdk.Texture.new_for_pixbuf(pb))
        pic.set_can_shrink(False)
        pic.set_halign(Gtk.Align.START)
        pic.set_valign(Gtk.Align.CENTER)
        return pic
    except Exception as e:  # noqa
        print("logo error:", e)
        return None
 
 
# ════════════════════════════════════════════════════════════════════
#  UI-КОМПОНЕНТЫ
# ════════════════════════════════════════════════════════════════════
def make_card():
    lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
    lb.add_css_class("card-list")
    return lb
 
 
def make_section(title):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    box.append(Gtk.Label(label=title, xalign=0, css_classes=["section-title"]))
    lb = make_card()
    box.append(lb)
    return box, lb
 
 
def keycaps_box(accel):
    box = Gtk.Box(spacing=4, halign=Gtk.Align.END)
    parts = pretty_accel(accel)
    for i, p in enumerate(parts):
        if i:
            box.append(Gtk.Label(label="+", css_classes=["dim"]))
        box.append(Gtk.Label(label=p, css_classes=["keycap"]))
    return box
 
 
def page_scaffold(search_placeholder):
    """Вертикальный контейнер: поиск сверху + прокручиваемый список по центру."""
    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    search = Gtk.SearchEntry(placeholder_text=search_placeholder)
    status = Gtk.Label(xalign=0, wrap=True, css_classes=["dim"])
    top = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_start=12, margin_end=12, margin_top=6)
    top.append(search)
    top.append(status)
    outer.append(Adw.Clamp(maximum_size=760, child=top))
    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin_start=12, margin_end=12,
                      margin_top=6, margin_bottom=20)
    scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
    scroll.set_child(Adw.Clamp(maximum_size=760, child=content))
    outer.append(scroll)
    return outer, search, status, content
 
 
def make_lang_button(on_pick):
    """Кнопка выбора языка со списком и поиском."""
    cur = LANG_INDEX[_eh_CUR]
    btn = Gtk.MenuButton()
    btn.set_label("🌐 " + cur[1])
    btn.set_tooltip_text(L("Язык интерфейса", "Interface language", "界面语言"))
 
    pop = Gtk.Popover()
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=8, margin_bottom=8,
                  margin_start=8, margin_end=8)
    search = Gtk.SearchEntry(placeholder_text=L("Поиск языка…", "Search language…", "搜索语言…"))
    lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
    for code, native, eng, _g in LANGUAGES:
        row = Gtk.ListBoxRow()
        h = Gtk.Box(spacing=10, margin_top=4, margin_bottom=4, margin_start=6, margin_end=6)
        h.append(Gtk.Label(label=native, xalign=0, hexpand=True))
        if eng != native:
            h.append(Gtk.Label(label=eng, css_classes=["dim"]))
        h.append(Gtk.Label(label="✓" if code == _eh_CUR else "  "))
        row.set_child(h)
        lb.append(row)
 
    def flt(row):
        q = search.get_text().strip().lower()
        if not q:
            return True
        code, native, eng, _g = LANGUAGES[row.get_index()]
        return q in (native + " " + eng + " " + code).lower()
 
    lb.set_filter_func(flt)
    search.connect("search-changed", lambda *_: lb.invalidate_filter())
 
    def activated(_lb, row):
        code = LANGUAGES[row.get_index()][0]
        pop.popdown()
        GLib.idle_add(lambda: (on_pick(code), False)[1])
 
    lb.connect("row-activated", activated)
    lb.set_activate_on_single_click(True)
 
    sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, min_content_height=360, min_content_width=320)
    sw.set_child(lb)
    box.append(search)
    box.append(sw)
    pop.set_child(box)
    btn.set_popover(pop)
    return btn, "🌐 " + cur[1]
 
 
class ShortcutsPage(Gtk.Box):
    def __init__(self, on_done=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.on_done = on_done
        self.add_css_class("opaque-bg"); self.add_css_class("easyhelper-view")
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
        q = entry.get_text().strip().lower()
        for box, rows in self.sections:
            any_vis = False
            for row, text in rows:
                vis = q in text
                row.set_visible(vis)
                any_vis |= vis
            box.set_visible(any_vis)
 
 
# ── самые важные команды (отдельный подсвеченный блок вверху вкладки «Команды»)
IMPORTANT_TITLE = "MOST IMPORTANT COMMANDS"
IMPORTANT_CMDS = ("pixium upgrader", "sudo apt update", "sudo apt full-upgrade",
                  "sudo apt dist-upgrade", "sudo apt install <пакет>")
PIXIUM_DESC = "Обновляет PixiumOS её собственной командой."
DESC_TR["pixium upgrader"] = ("Upgrades PixiumOS with its own command.", "使用 PixiumOS 自带命令升级系统。")
reg_desc([("pixium upgrader", "Оновлює PixiumOS її власною командою.",
           "Met à niveau PixiumOS avec sa propre commande.", "Actualiza PixiumOS con su propio comando.",
           "Atualiza o PixiumOS com o comando próprio dele.", "Aktualisiert PixiumOS mit dem eigenen Befehl.",
           "Päivittää PixiumOS:n sen omalla komennolla.", "Memutakhirkan PixiumOS dengan perintahnya sendiri.",
           "PixiumOS को उसकी अपनी कमांड से अपग्रेड करता है।", "PixiumOS 전용 명령어로 시스템을 업그레이드합니다.",
           "PixiumOS'u kendi komutuyla yükseltir.", "PixiumOS 専用のコマンドでシステムを更新します。")])
# подробности: (ru, en, zh); для остальных языков показывается английский
IMPORTANT_DETAILS = {
    "pixium upgrader": (
        "Это команда именно PixiumOS, в других дистрибутивах её нет. Перед запуском сохраните открытые файлы "
        "и не выключайте компьютер до конца обновления. В песочнице команда может не работать.",
        "This command is specific to PixiumOS and does not exist on other distributions. Save your open files "
        "first and keep the computer on until it finishes. It may not work in the sandbox.",
        "这是 PixiumOS 专有命令，其他发行版没有。运行前请保存文件，完成前不要关机。在沙盒中可能无法使用。"),
    "sudo apt update": (
        "С неё стоит начинать: без свежего списка apt может не увидеть новые версии. Ошибки в выводе обычно "
        "означают, что нет интернета или не отвечает один из репозиториев.",
        "Start here: without a fresh list apt may not see new versions. Errors in the output usually mean "
        "there is no internet connection or one of the repositories is not responding.",
        "建议先执行它：列表过旧时 apt 可能看不到新版本。输出中的错误通常表示没有网络或某个软件源无响应。"),
    "sudo apt full-upgrade": (
        "Запускайте после sudo apt update. Перед тем как нажать Y, прочитайте список удаляемых пакетов: "
        "если там что-то важное, ответьте n.",
        "Run it after sudo apt update. Before pressing Y, read the list of packages to be removed: "
        "if something important is there, answer n.",
        "请在 sudo apt update 之后运行。按 Y 之前查看将被删除的软件包列表；若有重要内容，请输入 n。"),
    "sudo apt dist-upgrade": (
        "Делает по сути то же, что full-upgrade, поэтому достаточно одной из двух. Встречается в старых "
        "инструкциях. На новый выпуск системы сама по себе не переводит.",
        "Does essentially the same as full-upgrade, so one of the two is enough. You will see it in older "
        "guides. By itself it does not move you to a new system release.",
        "作用基本等同于 full-upgrade，二者用一个即可。常见于旧教程。它本身不会升级到新的系统版本。"),
    "sudo apt install <пакет>": (
        "Замените <пакет> на имя программы; можно указать несколько через пробел. Имя ищется через apt search. "
        "Для скачанного файла укажите путь: sudo apt install ./file.deb",
        "Replace <package> with the program name; you can list several separated by spaces. Find names with "
        "apt search. For a downloaded file give its path: sudo apt install ./file.deb",
        "将 <软件包> 换成程序名，多个名称用空格分隔。可用 apt search 查找。安装下载的文件：sudo apt install ./file.deb"),
}


# ── переводы блока важных команд: uk, fr, es, pt, de, fi, id, hi, ko, tr, ja
IMPORTANT_TR_ADDED = True
_eh_reg_rows([("MOST IMPORTANT COMMANDS", "НАЙВАЖЛИВІШІ КОМАНДИ", "COMMANDES LES PLUS IMPORTANTES",
    "COMANDOS MÁS IMPORTANTES", "COMANDOS MAIS IMPORTANTES", "DIE WICHTIGSTEN BEFEHLE", "TÄRKEIMMÄT KOMENNOT",
    "PERINTAH TERPENTING", "सबसे ज़रूरी कमांड", "가장 중요한 명령어", "EN ÖNEMLİ KOMUTLAR", "最も重要なコマンド")])
reg_desc([
("sudo apt update",
 "Оновлює список доступних пакунків. Програми не змінює.",
 "Actualise la liste des paquets disponibles. Ne modifie aucun programme.",
 "Actualiza la lista de paquetes disponibles. No cambia ningún programa.",
 "Atualiza a lista de pacotes disponíveis. Não altera nenhum programa.",
 "Aktualisiert die Liste verfügbarer Pakete. Programme bleiben unverändert.",
 "Päivittää saatavilla olevien pakettien luettelon. Ei muuta ohjelmia.",
 "Memperbarui daftar paket yang tersedia. Tidak mengubah program.",
 "उपलब्ध पैकेजों की सूची ताज़ा करता है। कोई प्रोग्राम नहीं बदलता।",
 "설치 가능한 패키지 목록을 새로 고칩니다. 프로그램은 바꾸지 않습니다.",
 "Mevcut paketlerin listesini yeniler. Programları değiştirmez.",
 "利用可能なパッケージの一覧を更新します。プログラムは変更しません。"),
("sudo apt full-upgrade",
 "Повне оновлення: за потреби видаляє старі пакунки та встановлює нові.",
 "Mise à niveau complète : supprime ou installe des paquets si nécessaire.",
 "Actualización completa: elimina o instala paquetes si hace falta.",
 "Atualização completa: remove ou instala pacotes se necessário.",
 "Vollständiges Upgrade: entfernt oder installiert bei Bedarf Pakete.",
 "Täysi päivitys: poistaa tai asentaa paketteja tarvittaessa.",
 "Pemutakhiran penuh: menghapus atau memasang paket bila perlu.",
 "पूरा अपग्रेड: ज़रूरत होने पर पैकेज हटाता या इंस्टॉल करता है।",
 "전체 업그레이드: 필요하면 패키지를 삭제하거나 새로 설치합니다.",
 "Tam yükseltme: gerekirse paket kaldırır veya kurar.",
 "完全アップグレード：必要に応じてパッケージを削除・追加します。"),
("sudo apt dist-upgrade",
 "Стара назва full-upgrade. Оновлює всю систему з урахуванням залежностей.",
 "Ancien nom de full-upgrade. Met à niveau tout le système en gérant les dépendances.",
 "Nombre antiguo de full-upgrade. Actualiza todo el sistema resolviendo dependencias.",
 "Nome antigo do full-upgrade. Atualiza todo o sistema resolvendo dependências.",
 "Alter Name von full-upgrade. Aktualisiert das ganze System samt Abhängigkeiten.",
 "full-upgraden vanha nimi. Päivittää koko järjestelmän riippuvuuksineen.",
 "Nama lama full-upgrade. Memutakhirkan seluruh sistem beserta dependensinya.",
 "full-upgrade का पुराना नाम। निर्भरताएँ सुलझाते हुए पूरा सिस्टम अपग्रेड करता है।",
 "full-upgrade의 옛 이름입니다. 의존성을 해결하며 시스템 전체를 업그레이드합니다.",
 "full-upgrade'in eski adı. Bağımlılıkları çözerek tüm sistemi yükseltir.",
 "full-upgrade の旧名称です。依存関係を解決してシステム全体を更新します。"),
("sudo apt install <пакет>",
 "Встановлює програму за назвою пакунка.", "Installe un programme d’après le nom du paquet.",
 "Instala un programa por el nombre del paquete.", "Instala um programa pelo nome do pacote.",
 "Installiert ein Programm über den Paketnamen.", "Asentaa ohjelman paketin nimellä.",
 "Memasang program berdasarkan nama paket.", "पैकेज के नाम से प्रोग्राम इंस्टॉल करता है।",
 "패키지 이름으로 프로그램을 설치합니다.", "Programı paket adıyla kurar.", "パッケージ名でプログラムをインストールします。"),
])
_DETAIL_TR = {
"pixium upgrader": (
 "Команда лише для PixiumOS. Спершу збережіть файли й не вимикайте комп’ютер до кінця. У пісочниці може не працювати.",
 "Commande propre à PixiumOS. Enregistrez vos fichiers et n’éteignez pas avant la fin. Peut ne pas marcher dans le bac à sable.",
 "Comando propio de PixiumOS. Guarda tus archivos y no apagues hasta que termine. Puede no funcionar en el sandbox.",
 "Comando exclusivo do PixiumOS. Salve os arquivos e não desligue até terminar. Pode não funcionar no sandbox.",
 "Nur in PixiumOS. Dateien speichern und bis zum Ende nicht ausschalten. Funktioniert in der Sandbox eventuell nicht.",
 "Vain PixiumOS:n komento. Tallenna tiedostot äläkä sammuta ennen loppua. Ei ehkä toimi hiekkalaatikossa.",
 "Khusus PixiumOS. Simpan berkas dan jangan matikan sampai selesai. Mungkin tidak berfungsi di sandbox.",
 "यह सिर्फ़ PixiumOS की कमांड है। फ़ाइलें सहेजें और पूरा होने तक बंद न करें। सैंडबॉक्स में शायद न चले।",
 "PixiumOS 전용입니다. 파일을 저장하고 끝날 때까지 끄지 마세요. 샌드박스에서는 안 될 수 있습니다.",
 "Yalnızca PixiumOS'a özgüdür. Dosyaları kaydedin, bitene kadar kapatmayın. Korumalı alanda çalışmayabilir.",
 "PixiumOS 専用です。ファイルを保存し、完了まで電源を切らないでください。サンドボックスでは動かない場合があります。"),
"sudo apt update": (
 "Починайте з неї. Помилки зазвичай означають, що немає інтернету або не відповідає репозиторій.",
 "Commencez par elle. Les erreurs signalent souvent une absence d’Internet ou un dépôt injoignable.",
 "Empieza por aquí. Los errores suelen indicar falta de internet o un repositorio que no responde.",
 "Comece por ele. Erros costumam indicar falta de internet ou um repositório sem resposta.",
 "Damit beginnen. Fehler bedeuten meist: kein Internet oder eine Paketquelle antwortet nicht.",
 "Aloita tästä. Virheet johtuvat yleensä verkon puutteesta tai vastaamattomasta ohjelmalähteestä.",
 "Mulai dari sini. Galat biasanya berarti tidak ada internet atau repositori tidak merespons.",
 "शुरुआत इसी से करें। त्रुटि का मतलब अक्सर इंटरनेट न होना या रिपॉज़िटरी का जवाब न देना है।",
 "먼저 실행하세요. 오류는 대개 인터넷이 없거나 저장소가 응답하지 않는다는 뜻입니다.",
 "Önce bunu çalıştırın. Hatalar genelde internet yokluğu veya yanıt vermeyen depo demektir.",
 "最初に実行します。エラーは通常、ネット未接続かリポジトリの無応答が原因です。"),
"sudo apt full-upgrade": (
 "Запускайте після sudo apt update. Перед Y перегляньте, що буде видалено; якщо там важливе — n.",
 "Après sudo apt update. Avant Y, vérifiez ce qui sera supprimé ; si c’est important, tapez n.",
 "Tras sudo apt update. Antes de pulsar Y, revisa qué se eliminará; si es importante, responde n.",
 "Após sudo apt update. Antes do Y, veja o que será removido; se for importante, responda n.",
 "Nach sudo apt update. Vor Y die zu entfernenden Pakete prüfen; bei Wichtigem n eingeben.",
 "Aja sudo apt update ensin. Tarkista poistettavat ennen Y:tä; jos tärkeää, vastaa n.",
 "Setelah sudo apt update. Sebelum Y, periksa yang akan dihapus; jika penting, jawab n.",
 "sudo apt update के बाद चलाएँ। Y से पहले हटने वाले पैकेज देखें; कुछ ज़रूरी हो तो n दें।",
 "sudo apt update 후 실행하세요. Y 전에 삭제 목록을 확인하고 중요한 것이 있으면 n을 입력하세요.",
 "sudo apt update'ten sonra çalıştırın. Y'den önce kaldırılacaklara bakın; önemliyse n yazın.",
 "sudo apt update の後に実行。Y の前に削除一覧を確認し、重要なものがあれば n を入力します。"),
"sudo apt dist-upgrade": (
 "Робить по суті те саме, що full-upgrade, тож досить однієї. Новий випуск системи сама не встановлює.",
 "Fait essentiellement comme full-upgrade : une seule suffit. Ne passe pas à une nouvelle version du système.",
 "Hace prácticamente lo mismo que full-upgrade: basta con uno. No pasa a una nueva versión del sistema.",
 "Faz praticamente o mesmo que o full-upgrade: basta um. Não muda para uma nova versão do sistema.",
 "Entspricht im Wesentlichen full-upgrade; eines genügt. Wechselt nicht auf eine neue Systemversion.",
 "Käytännössä sama kuin full-upgrade, joten yksi riittää. Ei vaihda uuteen järjestelmäversioon.",
 "Pada dasarnya sama dengan full-upgrade, cukup salah satu. Tidak naik ke rilis sistem baru.",
 "लगभग full-upgrade जैसा ही है, इसलिए एक काफ़ी है। नए सिस्टम रिलीज़ पर नहीं ले जाता।",
 "full-upgrade와 사실상 같아 하나면 충분합니다. 새 시스템 버전으로 올리지는 않습니다.",
 "Özünde full-upgrade ile aynıdır, biri yeter. Yeni bir sistem sürümüne geçirmez.",
 "実質 full-upgrade と同じで、どちらか一方で十分です。新しいリリースには移行しません。"),
"sudo apt install <пакет>": (
 "Замініть <пакет> на назву програми (кілька — через пробіл). Пошук: apt search. Файл: sudo apt install ./file.deb",
 "Remplacez <paquet> par le nom (plusieurs : avec des espaces). Recherche : apt search. Fichier : sudo apt install ./file.deb",
 "Cambia <paquete> por el nombre (varios, con espacios). Buscar: apt search. Archivo: sudo apt install ./file.deb",
 "Troque <pacote> pelo nome (vários, com espaços). Busca: apt search. Arquivo: sudo apt install ./file.deb",
 "<Paket> durch den Namen ersetzen (mehrere mit Leerzeichen). Suche: apt search. Datei: sudo apt install ./file.deb",
 "Korvaa <paketti> nimellä (useat välilyönnein). Haku: apt search. Tiedosto: sudo apt install ./file.deb",
 "Ganti <paket> dengan nama (beberapa dipisah spasi). Cari: apt search. Berkas: sudo apt install ./file.deb",
 "<पैकेज> की जगह नाम लिखें (कई हों तो स्पेस से)। खोज: apt search। फ़ाइल: sudo apt install ./file.deb",
 "<패키지>를 이름으로 바꾸세요(여러 개는 공백으로 구분). 검색: apt search. 파일: sudo apt install ./file.deb",
 "<paket> yerine adı yazın (birden çoksa boşlukla). Arama: apt search. Dosya: sudo apt install ./file.deb",
 "<パッケージ> を名前に置き換えます（複数は空白区切り）。検索：apt search。ファイル：sudo apt install ./file.deb"),
}
_eh_reg_rows([(IMPORTANT_DETAILS[c][1], *t) for c, t in _DETAIL_TR.items()])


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
 
 
class SandboxPage(Gtk.Box):
    """Страница НЕ закрашена: сквозь терминал виден рабочий стол.
    Полоса статуса сверху и подсказка снизу закрашены непрозрачно."""
 
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.engine = None
        self.started = False
        self.ready = False
        self.alive = False
        self.suppress_exit = False
        self.pending = []
        self.pid = None
 
        bar = Gtk.Box(spacing=8, css_classes=["opaque-bg", "pad-bar"])
        self.status = Gtk.Label(xalign=0, hexpand=True, wrap=True, css_classes=["dim"],
                                label=L("Песочница запустится при открытии вкладки.",
                                        "The sandbox will start when you open this tab.",
                                        "打开此标签页时将启动沙盒。"))
        restart = Gtk.Button(label=L("↻ Новая сессия", "↻ New session", "↻ 新会话"), css_classes=["ghost-btn"])
        restart.connect("clicked", lambda *_: self.restart())
        bar.append(self.status)
        bar.append(restart)
        self.append(bar)
 
        self.term = Vte.Terminal()
        style_terminal(self.term)
        self.term.connect("window-title-changed", self.on_title)
        self.term.connect("child-exited", self.on_exit)
        frame = Gtk.ScrolledWindow(vexpand=True, css_classes=["terminal-frame"])
        frame.set_child(self.term)
        self.append(frame)
 
        self.append(Gtk.Label(
            xalign=0, wrap=True, css_classes=["dim", "opaque-bg", "pad-bar"],
            label=L("Копировать/вставить: Ctrl+Shift+C / Ctrl+Shift+V. Это изолированная среда — "
                    "системные службы (systemctl, ufw) и реальные диски здесь не работают.",
                    "Copy/paste: Ctrl+Shift+C / Ctrl+Shift+V. This is an isolated environment — "
                    "system services (systemctl, ufw) and real disks do not work here.",
                    "复制/粘贴：Ctrl+Shift+C / Ctrl+Shift+V。这是隔离环境——"
                    "系统服务（systemctl、ufw）和真实磁盘在这里无法使用。")))
 
    # --- запуск
    def start(self):
        if self.started:
            return
        self.started = True
        self.ready = False
        self.status.set_text(L("⏳ Подготавливаю песочницу…", "⏳ Preparing the sandbox…", "⏳ 正在准备沙盒…"))
        threading.Thread(target=self._detect, daemon=True).start()
 
    def _detect(self):
        try:
            ctx, image = prepare_files()
            eng = detect_engine()
        except Exception as e:  # noqa
            ctx, image, eng = None, None, None
            print(e)
        GLib.idle_add(self._spawn, eng, ctx, image)
 
    def _spawn(self, eng, ctx, image):
        self.engine = eng
        apply_env_messages()
        if eng is None:
            self.status.set_text(L("❌ Нет podman / docker / bubblewrap.",
                                   "❌ No podman / docker / bubblewrap found.",
                                   "❌ 未找到 podman / docker / bubblewrap。"))
            cmds = ("\n\n  sudo apt install podman            "
                    + L("(лучший вариант, полноценный Ubuntu)", "(best option, a full Ubuntu)",
                        "（最佳选择，完整的 Ubuntu）")
                    + "\n  sudo apt install bubblewrap zsh zsh-autosuggestions zsh-syntax-highlighting\n\n")
            term_feed_text(self.term,
                           L("Для песочницы установите один из движков:",
                             "To use the sandbox, install one of the engines:",
                             "要使用沙盒，请安装以下任一引擎：")
                           + cmds
                           + L("и нажмите «Новая сессия».", "and press “New session”.", "然后点击“新会话”。")
                           + "\n")
            return False
        if eng == "bwrap":
            argv, use_zsh = bwrap_argv()
            self.status.set_text(
                L("🧪 Режим bubblewrap (лёгкая изоляция, без apt install)",
                  "🧪 bubblewrap mode (light isolation, no apt install)",
                  "🧪 bubblewrap 模式（轻量隔离，无需 apt install）")
                + ("" if use_zsh else L(" · zsh не найден, используется bash",
                                        " · zsh not found, using bash",
                                        " · 未找到 zsh，使用 bash")))
        else:
            msg1 = L("⏳ Первый запуск: собираю образ песочницы (нужен интернет, 2–6 минут)…",
                     "⏳ First run: building the sandbox image (internet required, 2–6 minutes)…",
                     "⏳ 首次运行：正在构建沙盒镜像（需要联网，约 2–6 分钟）…")
            msg2 = L("❌ Не удалось собрать образ.", "❌ Failed to build the image.", "❌ 镜像构建失败。")
            msg3 = L("Нажмите любую клавишу…", "Press any key…", "按任意键继续…")
            argv = ["bash", "-c", BOOT_SCRIPT, "easyhelper", eng, image, str(ctx), CONTAINER, msg1, msg2, msg3]
            self.status.set_text(L(
                "🧪 Контейнер Ubuntu 24.04 через {eng} · изменения исчезают после сессии",
                "🧪 Ubuntu 24.04 container via {eng} · changes disappear after the session",
                "🧪 通过 {eng} 运行的 Ubuntu 24.04 容器 · 会话结束后更改将消失").format(eng=eng))
        self.alive = True
        spawn(self.term, argv, on_pid=lambda p: setattr(self, "pid", p))
        return False
 
    def restart(self):
        if self.alive and self.pid:
            self.suppress_exit = True
            try:
                os.kill(self.pid, signal.SIGHUP)
            except Exception:
                self.suppress_exit = False
        self.term.reset(True, True)
        self.started = False
        self.pending.clear()
        self.start()
 
    def shutdown(self):
        if self.engine in ("podman", "docker"):
            subprocess.Popen([self.engine, "rm", "-f", CONTAINER], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
 
    # --- события
    def on_title(self, term):
        title = term.get_window_title() or ""
        if title.startswith("sandbox") and not self.ready:
            self.ready = True
            self.status.set_text(self.status.get_text().replace("⏳", "✔"))
            data, self.pending = self.pending, []
            for d in data:
                GLib.timeout_add(300, lambda d=d: (term_feed_child(self.term, d), False)[1])
 
    def on_exit(self, *_):
        self.alive = False
        if self.suppress_exit:
            self.suppress_exit = False
            return
        self.ready = False
        self.started = False
        term_feed_text(self.term, L("\n[Сессия завершена — нажмите «↻ Новая сессия»]\n",
                                    "\n[Session ended — press “↻ New session”]\n",
                                    "\n[会话已结束——请点击“↻ 新会话”]\n"))
 
    def send(self, cmd):
        self.start()
        data = (cmd + "\n").encode()
        if self.ready:
            term_feed_child(self.term, data)
        else:
            self.pending.append(data)
        self.term.grab_focus()
 
 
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
 
 
# ════════════════════════════════════════════════════════════════════
#  ГЛАВНОЕ ОКНО
# ════════════════════════════════════════════════════════════════════

# ════════════════════════════════════════════════════════════════════
#  ОФЛАЙН-ПЕРЕВОДЫ (встроены в файл)
#  Порядок колонок: English, uk, fr, es, pt, de, fi, id, hi, ko, tr, ja
# ════════════════════════════════════════════════════════════════════
_SRC = "dconf/gsettings, /usr/share/glib-2.0/schemas, gnome-control-center."
 
# ── Интерфейс (строки из L(...))
_eh_reg_rows([
    ("Interface language", "Мова інтерфейсу", "Langue de l’interface", "Idioma de la interfaz",
     "Idioma da interface", "Sprache der Oberfläche", "Käyttöliittymän kieli", "Bahasa antarmuka",
     "इंटरफ़ेस की भाषा", "인터페이스 언어", "Arayüz dili", "インターフェースの言語"),
    ("Search language…", "Пошук мови…", "Rechercher une langue…", "Buscar idioma…", "Pesquisar idioma…",
     "Sprache suchen…", "Hae kieltä…", "Cari bahasa…", "भाषा खोजें…", "언어 검색…", "Dil ara…", "言語を検索…"),
    ("Search: action or key…", "Пошук: дія або клавіша…", "Recherche : action ou touche…",
     "Buscar: acción o tecla…", "Pesquisar: ação ou tecla…", "Suche: Aktion oder Taste…",
     "Haku: toiminto tai näppäin…", "Cari: aksi atau tombol…", "खोजें: क्रिया या कुंजी…",
     "검색: 동작 또는 키…", "Ara: eylem veya tuş…", "検索：操作またはキー…"),
    ("🔍 Analyzing GNOME settings…", "🔍 Аналізую налаштування GNOME…", "🔍 Analyse des paramètres GNOME…",
     "🔍 Analizando la configuración de GNOME…", "🔍 Analisando as configurações do GNOME…",
     "🔍 GNOME-Einstellungen werden analysiert…", "🔍 Analysoidaan GNOMEn asetuksia…",
     "🔍 Menganalisis pengaturan GNOME…", "🔍 GNOME सेटिंग्स का विश्लेषण हो रहा है…",
     "🔍 GNOME 설정을 분석하는 중…", "🔍 GNOME ayarları çözümleniyor…", "🔍 GNOME の設定を分析中…"),
    ("✔ Shortcuts found: {count} · GNOME schemas: {schemas}. Sources: " + _SRC,
     "✔ Знайдено комбінацій: {count} · схем GNOME: {schemas}. Джерела: " + _SRC,
     "✔ Raccourcis trouvés : {count} · schémas GNOME : {schemas}. Sources : " + _SRC,
     "✔ Atajos encontrados: {count} · esquemas de GNOME: {schemas}. Fuentes: " + _SRC,
     "✔ Atalhos encontrados: {count} · esquemas do GNOME: {schemas}. Fontes: " + _SRC,
     "✔ Gefundene Tastenkürzel: {count} · GNOME-Schemas: {schemas}. Quellen: " + _SRC,
     "✔ Pikanäppäimiä löytyi: {count} · GNOME-skeemoja: {schemas}. Lähteet: " + _SRC,
     "✔ Pintasan ditemukan: {count} · skema GNOME: {schemas}. Sumber: " + _SRC,
     "✔ मिले शॉर्टकट: {count} · GNOME स्कीमा: {schemas}। स्रोत: " + _SRC,
     "✔ 발견된 단축키: {count}개 · GNOME 스키마: {schemas}개. 출처: " + _SRC,
     "✔ Bulunan kısayollar: {count} · GNOME şemaları: {schemas}. Kaynaklar: " + _SRC,
     "✔ 見つかったショートカット：{count} 件 · GNOME スキーマ：{schemas} 件。情報源：" + _SRC),
    ("⚠ GNOME/gsettings not found — only universal shortcuts are shown.",
     "⚠ GNOME/gsettings не знайдено — показано лише універсальні комбінації.",
     "⚠ GNOME/gsettings introuvable — seuls les raccourcis universels sont affichés.",
     "⚠ No se encontró GNOME/gsettings: solo se muestran los atajos universales.",
     "⚠ GNOME/gsettings não encontrado — apenas os atalhos universais são mostrados.",
     "⚠ GNOME/gsettings nicht gefunden – es werden nur allgemeine Tastenkürzel angezeigt.",
     "⚠ GNOME/gsettings ei löytynyt — näytetään vain yleiset pikanäppäimet.",
     "⚠ GNOME/gsettings tidak ditemukan — hanya pintasan umum yang ditampilkan.",
     "⚠ GNOME/gsettings नहीं मिला — केवल सामान्य शॉर्टकट दिखाए गए हैं।",
     "⚠ GNOME/gsettings를 찾을 수 없습니다 — 범용 단축키만 표시됩니다.",
     "⚠ GNOME/gsettings bulunamadı — yalnızca genel kısayollar gösteriliyor.",
     "⚠ GNOME/gsettings が見つかりません — 汎用のショートカットのみ表示しています。"),
    ("Search command or description…", "Пошук команди або опису…", "Rechercher une commande ou une description…",
     "Buscar comando o descripción…", "Pesquisar comando ou descrição…", "Befehl oder Beschreibung suchen…",
     "Hae komentoa tai kuvausta…", "Cari perintah atau deskripsi…", "कमांड या विवरण खोजें…",
     "명령어 또는 설명 검색…", "Komut veya açıklama ara…", "コマンドまたは説明を検索…"),
    ("Press “Run” — you can edit the command and choose: system or sandbox.",
     "Натисніть «Виконати» — ви зможете відредагувати команду та вибрати: система чи пісочниця.",
     "Appuyez sur « Exécuter » — vous pourrez modifier la commande et choisir : système ou bac à sable.",
     "Pulsa «Ejecutar»: podrás editar el comando y elegir: sistema o sandbox.",
     "Clique em «Executar» — você poderá editar o comando e escolher: sistema ou sandbox.",
     "Klicken Sie auf „Ausführen“ – Sie können den Befehl bearbeiten und wählen: System oder Sandbox.",
     "Paina ”Suorita” — voit muokata komentoa ja valita: järjestelmä tai hiekkalaatikko.",
     "Tekan “Jalankan” — Anda dapat mengedit perintah dan memilih: sistem atau sandbox.",
     "“चलाएँ” दबाएँ — आप कमांड बदल सकते हैं और चुन सकते हैं: सिस्टम या सैंडबॉक्स।",
     "“실행”을 누르세요 — 명령어를 수정한 뒤 시스템 또는 샌드박스 중에서 선택할 수 있습니다.",
     "“Çalıştır”a basın — komutu düzenleyebilir ve sistem veya korumalı alan arasında seçim yapabilirsiniz.",
     "「実行」を押すと、コマンドを編集して、システムかサンドボックスかを選べます。"),
    ("▶ Run", "▶ Виконати", "▶ Exécuter", "▶ Ejecutar", "▶ Executar", "▶ Ausführen", "▶ Suorita",
     "▶ Jalankan", "▶ चलाएँ", "▶ 실행", "▶ Çalıştır", "▶ 実行"),
    ("Nothing here yet. Commands you run will appear here.",
     "Поки що порожньо. Тут з’являтимуться виконані вами команди.",
     "Rien pour l’instant. Les commandes que vous exécutez apparaîtront ici.",
     "Todavía no hay nada. Los comandos que ejecutes aparecerán aquí.",
     "Nada aqui ainda. Os comandos que você executar aparecerão aqui.",
     "Noch nichts vorhanden. Ausgeführte Befehle erscheinen hier.",
     "Täällä ei ole vielä mitään. Suorittamasi komennot näkyvät tässä.",
     "Belum ada apa pun. Perintah yang Anda jalankan akan muncul di sini.",
     "अभी यहाँ कुछ नहीं है। आपके चलाए गए कमांड यहाँ दिखाई देंगे।",
     "아직 비어 있습니다. 실행한 명령어가 여기에 표시됩니다.",
     "Henüz burada bir şey yok. Çalıştırdığınız komutlar burada görünecek.",
     "まだ何もありません。実行したコマンドがここに表示されます。"),
    ("Clear journal", "Очистити журнал", "Effacer le journal", "Borrar historial", "Limpar diário",
     "Protokoll leeren", "Tyhjennä loki", "Hapus jurnal", "जर्नल साफ़ करें", "기록 지우기",
     "Günlüğü temizle", "ログを消去"),
    ("sandbox", "пісочниця", "bac à sable", "sandbox", "sandbox", "Sandbox", "hiekkalaatikko", "sandbox",
     "सैंडबॉक्स", "샌드박스", "korumalı alan", "サンドボックス"),
    ("system", "система", "système", "sistema", "sistema", "System", "järjestelmä", "sistem",
     "सिस्टम", "시스템", "sistem", "システム"),
    ("The sandbox will start when you open this tab.",
     "Пісочниця запуститься під час відкриття вкладки.",
     "Le bac à sable démarrera à l’ouverture de cet onglet.",
     "El sandbox se iniciará al abrir esta pestaña.",
     "O sandbox será iniciado ao abrir esta aba.",
     "Die Sandbox startet, sobald Sie diesen Tab öffnen.",
     "Hiekkalaatikko käynnistyy, kun avaat tämän välilehden.",
     "Sandbox akan dimulai saat Anda membuka tab ini.",
     "इस टैब को खोलने पर सैंडबॉक्स शुरू हो जाएगा।",
     "이 탭을 열면 샌드박스가 시작됩니다.",
     "Bu sekmeyi açtığınızda korumalı alan başlayacak.",
     "このタブを開くとサンドボックスが起動します。"),
    ("↻ New session", "↻ Нова сесія", "↻ Nouvelle session", "↻ Nueva sesión", "↻ Nova sessão",
     "↻ Neue Sitzung", "↻ Uusi istunto", "↻ Sesi baru", "↻ नया सत्र", "↻ 새 세션", "↻ Yeni oturum",
     "↻ 新しいセッション"),
    ("Copy/paste: Ctrl+Shift+C / Ctrl+Shift+V. This is an isolated environment — "
     "system services (systemctl, ufw) and real disks do not work here.",
     "Копіювати/вставити: Ctrl+Shift+C / Ctrl+Shift+V. Це ізольоване середовище — "
     "системні служби (systemctl, ufw) і реальні диски тут не працюють.",
     "Copier/coller : Ctrl+Shift+C / Ctrl+Shift+V. Il s’agit d’un environnement isolé : "
     "les services système (systemctl, ufw) et les vrais disques n’y fonctionnent pas.",
     "Copiar/pegar: Ctrl+Shift+C / Ctrl+Shift+V. Es un entorno aislado: "
     "los servicios del sistema (systemctl, ufw) y los discos reales no funcionan aquí.",
     "Copiar/colar: Ctrl+Shift+C / Ctrl+Shift+V. Este é um ambiente isolado: "
     "os serviços do sistema (systemctl, ufw) e os discos reais não funcionam aqui.",
     "Kopieren/Einfügen: Strg+Umschalt+C / Strg+Umschalt+V. Dies ist eine isolierte Umgebung – "
     "Systemdienste (systemctl, ufw) und echte Laufwerke funktionieren hier nicht.",
     "Kopioi/liitä: Ctrl+Shift+C / Ctrl+Shift+V. Tämä on eristetty ympäristö — "
     "järjestelmäpalvelut (systemctl, ufw) ja todelliset levyt eivät toimi täällä.",
     "Salin/tempel: Ctrl+Shift+C / Ctrl+Shift+V. Ini adalah lingkungan terisolasi — "
     "layanan sistem (systemctl, ufw) dan disk asli tidak berfungsi di sini.",
     "कॉपी/पेस्ट: Ctrl+Shift+C / Ctrl+Shift+V। यह एक अलग-थलग वातावरण है — "
     "सिस्टम सेवाएँ (systemctl, ufw) और असली डिस्क यहाँ काम नहीं करते।",
     "복사/붙여넣기: Ctrl+Shift+C / Ctrl+Shift+V. 이곳은 격리된 환경이라 "
     "시스템 서비스(systemctl, ufw)와 실제 디스크는 작동하지 않습니다.",
     "Kopyala/yapıştır: Ctrl+Shift+C / Ctrl+Shift+V. Bu yalıtılmış bir ortamdır — "
     "sistem hizmetleri (systemctl, ufw) ve gerçek diskler burada çalışmaz.",
     "コピー/貼り付け：Ctrl+Shift+C / Ctrl+Shift+V。ここは隔離された環境のため、"
     "システムサービス（systemctl、ufw）や実際のディスクは動作しません。"),
    ("⏳ Preparing the sandbox…", "⏳ Готую пісочницю…", "⏳ Préparation du bac à sable…",
     "⏳ Preparando el sandbox…", "⏳ Preparando o sandbox…", "⏳ Sandbox wird vorbereitet…",
     "⏳ Valmistellaan hiekkalaatikkoa…", "⏳ Menyiapkan sandbox…", "⏳ सैंडबॉक्स तैयार किया जा रहा है…",
     "⏳ 샌드박스를 준비하는 중…", "⏳ Korumalı alan hazırlanıyor…", "⏳ サンドボックスを準備中…"),
    ("❌ No podman / docker / bubblewrap found.", "❌ Не знайдено podman / docker / bubblewrap.",
     "❌ Aucun podman / docker / bubblewrap trouvé.", "❌ No se encontró podman / docker / bubblewrap.",
     "❌ Nenhum podman / docker / bubblewrap encontrado.", "❌ Weder podman noch docker noch bubblewrap gefunden.",
     "❌ Podmania / dockeria / bubblewrapia ei löytynyt.", "❌ podman / docker / bubblewrap tidak ditemukan.",
     "❌ podman / docker / bubblewrap नहीं मिला।", "❌ podman / docker / bubblewrap을 찾을 수 없습니다.",
     "❌ podman / docker / bubblewrap bulunamadı.", "❌ podman / docker / bubblewrap が見つかりません。"),
    ("(best option, a full Ubuntu)", "(найкращий варіант, повноцінна Ubuntu)",
     "(meilleure option, un Ubuntu complet)", "(la mejor opción, un Ubuntu completo)",
     "(melhor opção, um Ubuntu completo)", "(beste Option, ein vollständiges Ubuntu)",
     "(paras vaihtoehto, täysi Ubuntu)", "(pilihan terbaik, Ubuntu lengkap)",
     "(सबसे अच्छा विकल्प, पूरा Ubuntu)", "(가장 좋은 선택, 완전한 Ubuntu)",
     "(en iyi seçenek, tam bir Ubuntu)", "（最良の選択肢、完全な Ubuntu）"),
    ("To use the sandbox, install one of the engines:", "Для пісочниці встановіть один із рушіїв:",
     "Pour utiliser le bac à sable, installez l’un des moteurs :",
     "Para usar el sandbox, instala uno de los motores:",
     "Para usar o sandbox, instale um dos motores:",
     "Um die Sandbox zu nutzen, installieren Sie eine der Engines:",
     "Hiekkalaatikon käyttämiseksi asenna jokin moottoreista:",
     "Untuk menggunakan sandbox, pasang salah satu mesin berikut:",
     "सैंडबॉक्स इस्तेमाल करने के लिए इनमें से कोई एक इंजन इंस्टॉल करें:",
     "샌드박스를 사용하려면 다음 엔진 중 하나를 설치하세요:",
     "Korumalı alanı kullanmak için motorlardan birini kurun:",
     "サンドボックスを使うには、次のいずれかのエンジンをインストールしてください："),
    ("and press “New session”.", "і натисніть «Нова сесія».", "puis appuyez sur « Nouvelle session ».",
     "y pulsa «Nueva sesión».", "e clique em «Nova sessão».", "und klicken Sie auf „Neue Sitzung“.",
     "ja paina ”Uusi istunto”.", "lalu tekan “Sesi baru”.", "और “नया सत्र” दबाएँ।",
     "그런 다음 “새 세션”을 누르세요.", "ve “Yeni oturum”a basın.", "その後「新しいセッション」を押してください。"),
    ("🧪 bubblewrap mode (light isolation, no apt install)",
     "🧪 Режим bubblewrap (легка ізоляція, без apt install)",
     "🧪 Mode bubblewrap (isolation légère, sans apt install)",
     "🧪 Modo bubblewrap (aislamiento ligero, sin apt install)",
     "🧪 Modo bubblewrap (isolamento leve, sem apt install)",
     "🧪 bubblewrap-Modus (leichte Isolierung, ohne apt install)",
     "🧪 bubblewrap-tila (kevyt eristys, ei apt install -asennusta)",
     "🧪 Mode bubblewrap (isolasi ringan, tanpa apt install)",
     "🧪 bubblewrap मोड (हल्का आइसोलेशन, apt install के बिना)",
     "🧪 bubblewrap 모드 (가벼운 격리, apt install 불필요)",
     "🧪 bubblewrap modu (hafif yalıtım, apt install gerekmez)",
     "🧪 bubblewrap モード（軽量な隔離、apt install 不要）"),
    ("· zsh not found, using bash", "· zsh не знайдено, використовується bash",
     "· zsh introuvable, utilisation de bash", "· zsh no encontrado, se usa bash",
     "· zsh não encontrado, usando bash", "· zsh nicht gefunden, bash wird verwendet",
     "· zsh ei löytynyt, käytetään bashia", "· zsh tidak ditemukan, memakai bash",
     "· zsh नहीं मिला, bash इस्तेमाल हो रहा है", "· zsh를 찾을 수 없어 bash를 사용합니다",
     "· zsh bulunamadı, bash kullanılıyor", "· zsh が見つからないため bash を使用します"),
    ("⏳ First run: building the sandbox image (internet required, 2–6 minutes)…",
     "⏳ Перший запуск: збираю образ пісочниці (потрібен інтернет, 2–6 хвилин)…",
     "⏳ Premier lancement : construction de l’image du bac à sable (Internet requis, 2 à 6 minutes)…",
     "⏳ Primera ejecución: creando la imagen del sandbox (requiere internet, 2–6 minutos)…",
     "⏳ Primeira execução: criando a imagem do sandbox (requer internet, 2–6 minutos)…",
     "⏳ Erster Start: Sandbox-Image wird erstellt (Internet erforderlich, 2–6 Minuten)…",
     "⏳ Ensimmäinen käynnistys: rakennetaan hiekkalaatikon levykuvaa (vaatii internetin, 2–6 minuuttia)…",
     "⏳ Pertama kali dijalankan: membangun image sandbox (perlu internet, 2–6 menit)…",
     "⏳ पहली बार चलाना: सैंडबॉक्स इमेज बनाई जा रही है (इंटरनेट ज़रूरी, 2–6 मिनट)…",
     "⏳ 최초 실행: 샌드박스 이미지를 빌드하는 중 (인터넷 필요, 2~6분)…",
     "⏳ İlk çalıştırma: korumalı alan imajı oluşturuluyor (internet gerekir, 2–6 dakika)…",
     "⏳ 初回起動：サンドボックスのイメージをビルド中（インターネット接続が必要、2〜6 分）…"),
    ("❌ Failed to build the image.", "❌ Не вдалося зібрати образ.", "❌ Échec de la construction de l’image.",
     "❌ No se pudo crear la imagen.", "❌ Falha ao criar a imagem.", "❌ Image konnte nicht erstellt werden.",
     "❌ Levykuvan rakentaminen epäonnistui.", "❌ Gagal membangun image.", "❌ इमेज बनाने में विफल।",
     "❌ 이미지를 빌드하지 못했습니다.", "❌ İmaj oluşturulamadı.", "❌ イメージのビルドに失敗しました。"),
    ("Press any key…", "Натисніть будь-яку клавішу…", "Appuyez sur une touche…", "Pulsa cualquier tecla…",
     "Pressione qualquer tecla…", "Beliebige Taste drücken…", "Paina mitä tahansa näppäintä…",
     "Tekan tombol apa saja…", "कोई भी कुंजी दबाएँ…", "아무 키나 누르세요…", "Bir tuşa basın…",
     "何かキーを押してください…"),
    ("🧪 Ubuntu 24.04 container via {eng} · changes disappear after the session",
     "🧪 Контейнер Ubuntu 24.04 через {eng} · зміни зникають після сесії",
     "🧪 Conteneur Ubuntu 24.04 via {eng} · les modifications disparaissent après la session",
     "🧪 Contenedor Ubuntu 24.04 mediante {eng} · los cambios desaparecen al terminar la sesión",
     "🧪 Contêiner Ubuntu 24.04 via {eng} · as alterações desaparecem após a sessão",
     "🧪 Ubuntu-24.04-Container über {eng} · Änderungen verschwinden nach der Sitzung",
     "🧪 Ubuntu 24.04 -kontti ({eng}) · muutokset katoavat istunnon jälkeen",
     "🧪 Kontainer Ubuntu 24.04 melalui {eng} · perubahan hilang setelah sesi berakhir",
     "🧪 {eng} के ज़रिए Ubuntu 24.04 कंटेनर · सत्र के बाद बदलाव मिट जाते हैं",
     "🧪 {eng}로 실행되는 Ubuntu 24.04 컨테이너 · 세션이 끝나면 변경 사항이 사라집니다",
     "🧪 {eng} üzerinden Ubuntu 24.04 kapsayıcısı · değişiklikler oturumdan sonra kaybolur",
     "🧪 {eng} 経由の Ubuntu 24.04 コンテナ · セッション終了後に変更は消えます"),
    ("[Session ended — press “↻ New session”]", "[Сесію завершено — натисніть «↻ Нова сесія»]",
     "[Session terminée — appuyez sur « ↻ Nouvelle session »]",
     "[Sesión finalizada — pulsa «↻ Nueva sesión»]",
     "[Sessão encerrada — clique em «↻ Nova sessão»]",
     "[Sitzung beendet – klicken Sie auf „↻ Neue Sitzung“]",
     "[Istunto päättyi — paina ”↻ Uusi istunto”]",
     "[Sesi berakhir — tekan “↻ Sesi baru”]",
     "[सत्र समाप्त — “↻ नया सत्र” दबाएँ]",
     "[세션이 종료되었습니다 — “↻ 새 세션”을 누르세요]",
     "[Oturum sona erdi — “↻ Yeni oturum”a basın]",
     "[セッションが終了しました — 「↻ 新しいセッション」を押してください]"),
    ("Run command", "Виконати команду", "Exécuter la commande", "Ejecutar comando", "Executar comando",
     "Befehl ausführen", "Suorita komento", "Jalankan perintah", "कमांड चलाएँ", "명령어 실행",
     "Komutu çalıştır", "コマンドを実行"),
    ("Where to run the command?", "Де виконати команду?", "Où exécuter la commande ?",
     "¿Dónde ejecutar el comando?", "Onde executar o comando?", "Wo soll der Befehl ausgeführt werden?",
     "Missä komento suoritetaan?", "Di mana perintah akan dijalankan?", "कमांड कहाँ चलानी है?",
     "명령어를 어디에서 실행할까요?", "Komut nerede çalıştırılsın?", "コマンドをどこで実行しますか？"),
    ("✏ Replace the parts in <angle brackets> with your own value.",
     "✏ Замініть частини в <кутових дужках> на своє значення.",
     "✏ Remplacez les parties entre <chevrons> par votre propre valeur.",
     "✏ Sustituye las partes entre <corchetes angulares> por tu propio valor.",
     "✏ Substitua as partes entre <colchetes angulares> pelo seu próprio valor.",
     "✏ Ersetzen Sie die Teile in <spitzen Klammern> durch Ihren eigenen Wert.",
     "✏ Korvaa <kulmasulkeissa> olevat osat omalla arvollasi.",
     "✏ Ganti bagian dalam <tanda kurung sudut> dengan nilai Anda sendiri.",
     "✏ <कोण कोष्ठक> वाले हिस्सों को अपने मान से बदलें।",
     "✏ <꺾쇠 괄호> 안의 부분을 원하는 값으로 바꾸세요.",
     "✏ <Açılı parantez> içindeki kısımları kendi değerinizle değiştirin.",
     "✏ <山かっこ> の部分を自分の値に置き換えてください。"),
    ("⚠ Dangerous command! On the real system it can irreversibly delete data "
     "or shut the computer down. For experiments, use the sandbox.",
     "⚠ Небезпечна команда! У системі вона може безповоротно видалити дані або вимкнути комп’ютер. "
     "Для дослідів краще пісочниця.",
     "⚠ Commande dangereuse ! Sur le vrai système, elle peut supprimer des données de façon irréversible "
     "ou éteindre l’ordinateur. Pour expérimenter, utilisez le bac à sable.",
     "⚠ ¡Comando peligroso! En el sistema real puede borrar datos de forma irreversible "
     "o apagar el equipo. Para experimentar, usa el sandbox.",
     "⚠ Comando perigoso! No sistema real, ele pode apagar dados de forma irreversível "
     "ou desligar o computador. Para experimentar, use o sandbox.",
     "⚠ Gefährlicher Befehl! Im echten System kann er Daten unwiderruflich löschen "
     "oder den Computer herunterfahren. Zum Ausprobieren nutzen Sie die Sandbox.",
     "⚠ Vaarallinen komento! Oikeassa järjestelmässä se voi poistaa tietoja peruuttamattomasti "
     "tai sammuttaa tietokoneen. Kokeiluihin käytä hiekkalaatikkoa.",
     "⚠ Perintah berbahaya! Pada sistem asli, perintah ini dapat menghapus data secara permanen "
     "atau mematikan komputer. Untuk bereksperimen, gunakan sandbox.",
     "⚠ ख़तरनाक कमांड! असली सिस्टम पर यह डेटा हमेशा के लिए मिटा सकती है "
     "या कंप्यूटर बंद कर सकती है। प्रयोग के लिए सैंडबॉक्स इस्तेमाल करें।",
     "⚠ 위험한 명령어입니다! 실제 시스템에서는 데이터를 영구적으로 삭제하거나 "
     "컴퓨터를 종료할 수 있습니다. 실험은 샌드박스에서 하세요.",
     "⚠ Tehlikeli komut! Gerçek sistemde verileri geri döndürülemez biçimde silebilir "
     "veya bilgisayarı kapatabilir. Denemeler için korumalı alanı kullanın.",
     "⚠ 危険なコマンドです！実際のシステムでは、データが完全に削除されたり、"
     "コンピューターがシャットダウンされたりする可能性があります。試すときはサンドボックスを使ってください。"),
    ("Cancel", "Скасувати", "Annuler", "Cancelar", "Cancelar", "Abbrechen", "Peruuta", "Batal", "रद्द करें",
     "취소", "İptal", "キャンセル"),
    ("🧪 In sandbox", "🧪 У пісочниці", "🧪 Dans le bac à sable", "🧪 En el sandbox", "🧪 No sandbox",
     "🧪 In der Sandbox", "🧪 Hiekkalaatikossa", "🧪 Di sandbox", "🧪 सैंडबॉक्स में", "🧪 샌드박스에서",
     "🧪 Korumalı alanda", "🧪 サンドボックスで"),
    ("🖥 On system", "🖥 У системі", "🖥 Sur le système", "🖥 En el sistema", "🖥 No sistema",
     "🖥 Im System", "🖥 Järjestelmässä", "🖥 Di sistem", "🖥 सिस्टम पर", "🖥 시스템에서",
     "🖥 Sistemde", "🖥 システムで"),
    ("⚠ First replace the <bracketed fields> with real values.",
     "⚠ Спочатку замініть <поля в дужках> на реальні значення.",
     "⚠ Remplacez d’abord les <champs entre chevrons> par de vraies valeurs.",
     "⚠ Primero sustituye los <campos entre corchetes> por valores reales.",
     "⚠ Primeiro substitua os <campos entre colchetes> por valores reais.",
     "⚠ Ersetzen Sie zuerst die <Felder in Klammern> durch echte Werte.",
     "⚠ Korvaa ensin <sulkeissa> olevat kentät oikeilla arvoilla.",
     "⚠ Ganti dulu <kolom dalam tanda kurung> dengan nilai sebenarnya.",
     "⚠ पहले <कोष्ठक वाले फ़ील्ड> को असली मानों से बदलें।",
     "⚠ 먼저 <괄호 안의 항목>을 실제 값으로 바꾸세요.",
     "⚠ Önce <parantez içindeki alanları> gerçek değerlerle değiştirin.",
     "⚠ 先に <かっこ内の項目> を実際の値に置き換えてください。"),
    ("System — {cmd}", "Система — {cmd}", "Système — {cmd}", "Sistema — {cmd}", "Sistema — {cmd}",
     "System — {cmd}", "Järjestelmä — {cmd}", "Sistem — {cmd}", "सिस्टम — {cmd}", "시스템 — {cmd}",
     "Sistem — {cmd}", "システム — {cmd}"),
    ("── Finished (exit code", "── Завершено (код", "── Terminé (code de sortie", "── Finalizado (código de salida",
     "── Concluído (código de saída", "── Beendet (Exit-Code", "── Valmis (poistumiskoodi",
     "── Selesai (kode keluar", "── समाप्त (एग्ज़िट कोड", "── 완료 (종료 코드", "── Tamamlandı (çıkış kodu",
     "── 完了 (終了コード"),
    ("Press any key to close…", "Натисніть будь-яку клавішу, щоб закрити…", "Appuyez sur une touche pour fermer…",
     "Pulsa cualquier tecla para cerrar…", "Pressione qualquer tecla para fechar…",
     "Beliebige Taste zum Schließen drücken…", "Sulje painamalla mitä tahansa näppäintä…",
     "Tekan tombol apa saja untuk menutup…", "बंद करने के लिए कोई भी कुंजी दबाएँ…",
     "닫으려면 아무 키나 누르세요…", "Kapatmak için bir tuşa basın…", "閉じるには何かキーを押してください…"),
    ("⌨ Shortcuts", "⌨ Гарячі клавіші", "⌨ Raccourcis", "⌨ Atajos", "⌨ Atalhos", "⌨ Tastenkürzel",
     "⌨ Pikanäppäimet", "⌨ Pintasan", "⌨ शॉर्टकट", "⌨ 단축키", "⌨ Kısayollar", "⌨ ショートカット"),
    ("📦 Commands", "📦 Команди", "📦 Commandes", "📦 Comandos", "📦 Comandos", "📦 Befehle",
     "📦 Komennot", "📦 Perintah", "📦 कमांड", "📦 명령어", "📦 Komutlar", "📦 コマンド"),
    ("🧪 Sandbox", "🧪 Пісочниця", "🧪 Bac à sable", "🧪 Sandbox", "🧪 Sandbox", "🧪 Sandbox",
     "🧪 Hiekkalaatikko", "🧪 Sandbox", "🧪 सैंडबॉक्स", "🧪 샌드박스", "🧪 Korumalı alan", "🧪 サンドボックス"),
    ("📜 Journal", "📜 Журнал", "📜 Journal", "📜 Historial", "📜 Diário", "📜 Protokoll",
     "📜 Loki", "📜 Jurnal", "📜 जर्नल", "📜 기록", "📜 Günlük", "📜 ログ"),
    ("A helper for newcomers to PixiumOS. Shows useful keyboard shortcuts of your system, "
     "explains popular commands in plain words, and provides a safe sandbox terminal "
     "where you can try anything.",
     "Помічник для новачків у PixiumOS. Показує корисні гарячі клавіші вашої системи, "
     "пояснює популярні команди простими словами та надає безпечний термінал-пісочницю, "
     "де можна пробувати що завгодно.",
     "Un assistant pour les débutants sous PixiumOS. Il affiche les raccourcis clavier utiles de votre système, "
     "explique les commandes courantes avec des mots simples et propose un terminal bac à sable sécurisé "
     "où vous pouvez tout essayer.",
     "Un asistente para quienes empiezan en PixiumOS. Muestra los atajos de teclado útiles de tu sistema, "
     "explica los comandos más populares con palabras sencillas y ofrece una terminal sandbox segura "
     "donde puedes probar lo que quieras.",
     "Um assistente para iniciantes no PixiumOS. Mostra os atalhos de teclado úteis do seu sistema, "
     "explica os comandos populares em palavras simples e oferece um terminal sandbox seguro "
     "onde você pode testar o que quiser.",
     "Ein Helfer für Einsteiger in PixiumOS. Er zeigt nützliche Tastenkürzel Ihres Systems, "
     "erklärt gängige Befehle in einfachen Worten und bietet ein sicheres Sandbox-Terminal, "
     "in dem Sie alles ausprobieren können.",
     "Apuri PixiumOS:n aloittelijoille. Näyttää järjestelmäsi hyödylliset pikanäppäimet, "
     "selittää suosittuja komentoja yksinkertaisin sanoin ja tarjoaa turvallisen hiekkalaatikkopäätteen, "
     "jossa voit kokeilla mitä tahansa.",
     "Asisten untuk pemula di PixiumOS. Menampilkan pintasan keyboard yang berguna di sistem Anda, "
     "menjelaskan perintah populer dengan kata-kata sederhana, dan menyediakan terminal sandbox yang aman "
     "tempat Anda bebas mencoba apa saja.",
     "PixiumOS के नए उपयोगकर्ताओं के लिए सहायक। यह आपके सिस्टम के उपयोगी कीबोर्ड शॉर्टकट दिखाता है, "
     "लोकप्रिय कमांड आसान शब्दों में समझाता है और एक सुरक्षित सैंडबॉक्स टर्मिनल देता है, "
     "जहाँ आप कुछ भी आज़मा सकते हैं।",
     "PixiumOS 입문자를 위한 도우미입니다. 시스템의 유용한 키보드 단축키를 보여 주고, "
     "자주 쓰는 명령어를 쉬운 말로 설명하며, 무엇이든 시도해 볼 수 있는 안전한 샌드박스 터미널을 제공합니다.",
     "PixiumOS 初心者のためのヘルパーです。システムの便利なキーボードショートカットを表示し、"
     "よく使うコマンドをやさしい言葉で説明し、何でも試せる安全なサンドボックス端末を提供します。"),
    ("command: {cmd}", "команда: {cmd}", "commande : {cmd}", "comando: {cmd}", "comando: {cmd}",
     "Befehl: {cmd}", "komento: {cmd}", "perintah: {cmd}", "कमांड: {cmd}", "명령어: {cmd}",
     "komut: {cmd}", "コマンド：{cmd}"),
    ("🧪 EasyHelper sandbox", "🧪 Пісочниця EasyHelper", "🧪 Bac à sable EasyHelper", "🧪 Sandbox de EasyHelper",
     "🧪 Sandbox do EasyHelper", "🧪 EasyHelper-Sandbox", "🧪 EasyHelperin hiekkalaatikko",
     "🧪 Sandbox EasyHelper", "🧪 EasyHelper सैंडबॉक्स", "🧪 EasyHelper 샌드박스",
     "🧪 EasyHelper korumalı alanı", "🧪 EasyHelper サンドボックス"),
    ("— this is not your system, break whatever you like.",
     "— це не ваша система, ламайте що завгодно.",
     "— ce n’est pas votre système, cassez ce que vous voulez.",
     "— este no es tu sistema, rompe lo que quieras.",
     "— este não é o seu sistema, quebre o que quiser.",
     "— das ist nicht Ihr System, machen Sie kaputt, was Sie wollen.",
     "— tämä ei ole sinun järjestelmäsi, rikkoa saa mitä vain.",
     "— ini bukan sistem Anda, rusak saja sesuka hati.",
     "— यह आपका सिस्टम नहीं है, जो चाहें तोड़ें।",
     "— 여기는 실제 시스템이 아니니 마음껏 망가뜨려도 됩니다.",
     "— bu sizin sisteminiz değil, canınız ne isterse bozun.",
     "— ここはあなたのシステムではないので、好きなだけ壊してかまいません。"),
    ("→ accepts the suggestion, ↑/↓ — history, Tab — completion",
     "→ приймає підказку, ↑/↓ — історія, Tab — доповнення",
     "→ accepte la suggestion, ↑/↓ — historique, Tab — complétion",
     "→ acepta la sugerencia, ↑/↓ — historial, Tab — autocompletar",
     "→ aceita a sugestão, ↑/↓ — histórico, Tab — autocompletar",
     "→ übernimmt den Vorschlag, ↑/↓ — Verlauf, Tab — Vervollständigung",
     "→ hyväksyy ehdotuksen, ↑/↓ — historia, Tab — täydennys",
     "→ menerima saran, ↑/↓ — riwayat, Tab — pelengkapan",
     "→ सुझाव स्वीकारता है, ↑/↓ — इतिहास, Tab — स्वतः पूर्ण",
     "→ 제안 수락, ↑/↓ — 기록, Tab — 자동 완성",
     "→ öneriyi kabul eder, ↑/↓ — geçmiş, Tab — tamamlama",
     "→ 候補を採用、↑/↓ — 履歴、Tab — 補完"),
])
 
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

# ======================================================================
# Tweaks (integrated from pixeltweak.py, backed by pixeltweak_core)
# ======================================================================
# ══════════════════════════════════════════════════════════════════════
#  ЧАСТЬ 1. Словарь переводов
# ══════════════════════════════════════════════════════════════════════
 
_pt_LANGS = [
    ("ru", "Русский"),
    ("uk", "Українська"),
    ("en", "English"),
    ("fr", "Français"),
    ("es", "Español"),
    ("pt", "Português"),
    ("de", "Deutsch"),
    ("fi", "Suomi"),
    ("id", "Bahasa Indonesia"),
    ("zh", "简体中文"),
    ("hi", "हिन्दी"),
    ("ko", "한국어"),
    ("tr", "Türkçe"),
    ("ja", "日本語"),
]
CODES = [c for c, _n in _pt_LANGS]
 
# Английские названия — для второй колонки в окне выбора языка
LANG_EN = {
    "ru": "Russian",
    "uk": "Ukrainian",
    "en": "",
    "fr": "French",
    "es": "Spanish",
    "pt": "Portuguese",
    "de": "German",
    "fi": "Finnish",
    "id": "Indonesian",
    "zh": "Chinese (Mandarin)",
    "hi": "Hindi",
    "ko": "Korean",
    "tr": "Turkish",
    "ja": "Japanese",
}
 
_RAW = [
    # ── общие элементы ───────────────────────────────────────────────
    ("Поиск языка…", "Пошук мови…", "Search language…", "Rechercher une langue…", "Buscar idioma…",
     "Pesquisar idioma…", "Sprache suchen…", "Hae kieltä…", "Cari bahasa…", "搜索语言…", "भाषा खोजें…",
     "언어 검색…", "Dil ara…", "言語を検索…"),
    ("Текущее состояние", "Поточний стан", "Current status", "État actuel", "Estado actual", "Estado atual",
     "Aktueller Status", "Nykytila", "Status saat ini", "当前状态", "वर्तमान स्थिति", "현재 상태",
     "Mevcut durum", "現在の状態"),
    ("Перечитать live-статус", "Перечитати live-статус", "Re-read live status", "Relire l'état en direct",
     "Releer el estado en vivo", "Reler o estado em tempo real", "Live-Status neu einlesen",
     "Lue live-tila uudelleen", "Baca ulang status langsung", "重新读取实时状态",
     "लाइव स्थिति दोबारा पढ़ें", "실시간 상태 다시 읽기", "Canlı durumu yeniden oku", "ライブ状態を再読み込み"),
    ("↻ Обновить", "↻ Оновити", "↻ Refresh", "↻ Actualiser", "↻ Actualizar", "↻ Atualizar", "↻ Aktualisieren",
     "↻ Päivitä", "↻ Segarkan", "↻ 刷新", "↻ रीफ़्रेश", "↻ 새로고침", "↻ Yenile", "↻ 更新"),
    ("Статус обновлён", "Статус оновлено", "Status updated", "État actualisé", "Estado actualizado",
     "Estado atualizado", "Status aktualisiert", "Tila päivitetty", "Status diperbarui", "状态已更新",
     "स्थिति अपडेट हुई", "상태를 새로 고쳤습니다", "Durum güncellendi", "状態を更新しました"),
    ("Применить настройки", "Застосувати налаштування", "Apply settings", "Appliquer les réglages",
     "Aplicar ajustes", "Aplicar configurações", "Einstellungen anwenden", "Ota asetukset käyttöön",
     "Terapkan pengaturan", "应用设置", "सेटिंग्स लागू करें", "설정 적용", "Ayarları uygula", "設定を適用"),
    ("Сохранить", "Зберегти", "Save", "Enregistrer", "Guardar", "Salvar", "Speichern", "Tallenna", "Simpan",
     "保存", "सहेजें", "저장", "Kaydet", "保存"),
    ("Применить", "Застосувати", "Apply", "Appliquer", "Aplicar", "Aplicar", "Anwenden", "Käytä", "Terapkan",
     "应用", "लागू करें", "적용", "Uygula", "適用"),
    ("Откатить «{}»", "Відкотити «{}»", "Roll back “{}”", "Restaurer « {} »", "Revertir «{}»",
     "Reverter «{}»", "„{}“ zurücksetzen", "Palauta «{}»", "Kembalikan «{}»", "回滚「{}」", "«{}» वापस लाएँ",
     "「{}」 되돌리기", "«{}» geri al", "「{}」を元に戻す"),
    ("↩ Откатить", "↩ Відкотити", "↩ Roll back", "↩ Restaurer", "↩ Revertir", "↩ Reverter", "↩ Zurücksetzen",
     "↩ Palauta", "↩ Kembalikan", "↩ 回滚", "↩ वापस लाएँ", "↩ 되돌리기", "↩ Geri al", "↩ 元に戻す"),
    ("Откатить настройки «{}»?", "Відкотити налаштування «{}»?", "Roll back the “{}” settings?",
     "Restaurer les réglages de « {} » ?", "¿Revertir los ajustes de «{}»?",
     "Reverter as configurações de «{}»?", "Einstellungen „{}“ zurücksetzen?",
     "Palautetaanko «{}»-asetukset?", "Kembalikan pengaturan «{}»?", "要回滚「{}」的设置吗？",
     "«{}» की सेटिंग्स वापस लाएँ?", "「{}」 설정을 되돌릴까요?", "«{}» ayarları geri alınsın mı?",
     "「{}」の設定を元に戻しますか？"),
    ("«Предыдущая» — то, что было до последнего сохранения.",
     "«Попередня» — те, що було до останнього збереження.",
     "“Previous” is what you had before the last save.",
     "« Précédente » : l'état avant la dernière sauvegarde.",
     "«Anterior»: lo que había antes del último guardado.",
     "«Anterior»: o que havia antes do último salvamento.",
     "„Vorherige“ ist der Stand vor dem letzten Speichern.",
     "«Edellinen» on tila ennen viimeisintä tallennusta.",
     "«Sebelumnya» adalah kondisi sebelum penyimpanan terakhir.",
     "「上一个」是上次保存之前的状态。",
     "«पिछला» — पिछली बार सहेजने से पहले की स्थिति।",
     "「이전」은 마지막 저장 이전의 상태입니다.",
     "«Önceki», son kaydetmeden önceki durumdur.",
     "「前回」は直前の保存より前の状態です。"),
    ("«Исходная» — самая первая версия до PixelTweak (если файла раньше не было, он будет удалён).",
     "«Початкова» — найперша версія до PixelTweak (якщо файла раніше не було, його буде видалено).",
     "“Original” is the very first version from before PixelTweak (if the file didn't exist before, it will be deleted).",
     "« D'origine » : la toute première version, avant PixelTweak (si le fichier n'existait pas, il sera supprimé).",
     "«Original»: la primera versión, anterior a PixelTweak (si el archivo no existía, se eliminará).",
     "«Original»: a primeira versão, anterior ao PixelTweak (se o arquivo não existia, ele será excluído).",
     "„Ursprünglich“ ist die allererste Version vor PixelTweak (existierte die Datei vorher nicht, wird sie gelöscht).",
     "«Alkuperäinen» on aivan ensimmäinen versio ennen PixelTweakia (jos tiedostoa ei ollut, se poistetaan).",
     "«Asli» adalah versi paling awal sebelum PixelTweak (jika berkas sebelumnya tidak ada, berkas akan dihapus).",
     "「原始」是使用 PixelTweak 之前的最初版本（如果之前没有该文件，则会将其删除）。",
     "«मूल» — PixelTweak से पहले का सबसे पहला संस्करण (यदि फ़ाइल पहले नहीं थी, तो उसे हटा दिया जाएगा)।",
     "「원본」은 PixelTweak 이전의 가장 처음 버전입니다(이전에 파일이 없었다면 삭제됩니다).",
     "«Orijinal», PixelTweak öncesindeki en ilk sürümdür (dosya daha önce yoksa silinir).",
     "「元の状態」は PixelTweak 導入前の最初のバージョンです（以前ファイルがなかった場合は削除されます）。"),
    ("Предыдущую", "Попередню", "Previous", "Précédente", "Anterior", "Anterior", "Vorherige", "Edellinen",
     "Sebelumnya", "上一个", "पिछला", "이전", "Önceki", "前回"),
    ("Исходную", "Початкову", "Original", "D'origine", "Original", "Original", "Ursprüngliche", "Alkuperäinen",
     "Asli", "原始", "मूल", "원본", "Orijinal", "元の状態"),
    ("Отмена", "Скасувати", "Cancel", "Annuler", "Cancelar", "Cancelar", "Abbrechen", "Peruuta", "Batal",
     "取消", "रद्द करें", "취소", "İptal", "キャンセル"),
    ("Закрыть", "Закрити", "Close", "Fermer", "Cerrar", "Fechar", "Schließen", "Sulje", "Tutup", "关闭",
     "बंद करें", "닫기", "Kapat", "閉じる"),
    ("Журнал", "Журнал", "Log", "Journal", "Registro", "Registro", "Protokoll", "Loki", "Log", "日志",
     "लॉग", "로그", "Günlük", "ログ"),
    ("Отменить", "Скасувати", "Cancel", "Annuler", "Cancelar", "Cancelar", "Abbrechen", "Peruuta", "Batalkan",
     "取消", "रद्द करें", "취소", "İptal et", "中止"),
    ("Журнал PixelTweak", "Журнал PixelTweak", "PixelTweak log", "Journal de PixelTweak",
     "Registro de PixelTweak", "Registro do PixelTweak", "PixelTweak-Protokoll", "PixelTweak-loki",
     "Log PixelTweak", "PixelTweak 日志", "PixelTweak लॉग", "PixelTweak 로그", "PixelTweak günlüğü",
     "PixelTweak ログ"),
    ("Подробности", "Подробиці", "Details", "Détails", "Detalles", "Detalhes", "Details", "Tiedot", "Detail",
     "详情", "विवरण", "자세히", "Ayrıntılar", "詳細"),
    ("Удалить помощник", "Видалити помічник", "Remove helper", "Supprimer l'assistant",
     "Eliminar el asistente", "Remover o auxiliar", "Helfer entfernen", "Poista apuohjelma", "Hapus helper",
     "移除辅助程序", "हेल्पर हटाएँ", "도우미 제거", "Yardımcıyı kaldır", "ヘルパーを削除"),
    ("Удалить системный помощник?", "Видалити системний помічник?", "Remove the system helper?",
     "Supprimer l'assistant système ?", "¿Eliminar el asistente del sistema?",
     "Remover o auxiliar do sistema?", "Systemhelfer entfernen?", "Poistetaanko järjestelmän apuohjelma?",
     "Hapus helper sistem?", "要移除系统辅助程序吗？", "सिस्टम हेल्पर हटाएँ?", "시스템 도우미를 제거할까요?",
     "Sistem yardımcısı kaldırılsın mı?", "システムヘルパーを削除しますか？"),
    ("Будут удалены /usr/libexec/pixeltweak-helper и polkit-правило.",
     "Буде видалено /usr/libexec/pixeltweak-helper і правило polkit.",
     "/usr/libexec/pixeltweak-helper and the polkit rule will be removed.",
     "/usr/libexec/pixeltweak-helper et la règle polkit seront supprimés.",
     "Se eliminarán /usr/libexec/pixeltweak-helper y la regla de polkit.",
     "/usr/libexec/pixeltweak-helper e a regra do polkit serão removidos.",
     "/usr/libexec/pixeltweak-helper und die polkit-Regel werden entfernt.",
     "/usr/libexec/pixeltweak-helper ja polkit-sääntö poistetaan.",
     "/usr/libexec/pixeltweak-helper dan aturan polkit akan dihapus.",
     "将删除 /usr/libexec/pixeltweak-helper 和 polkit 规则。",
     "/usr/libexec/pixeltweak-helper और polkit नियम हटा दिए जाएँगे।",
     "/usr/libexec/pixeltweak-helper와 polkit 규칙이 삭제됩니다.",
     "/usr/libexec/pixeltweak-helper ve polkit kuralı kaldırılacak.",
     "/usr/libexec/pixeltweak-helper と polkit ルールが削除されます。"),
    ("Настройки, сервисы и бэкапы останутся.", "Налаштування, сервіси та резервні копії залишаться.",
     "Settings, services and backups will remain.", "Les réglages, services et sauvegardes seront conservés.",
     "Los ajustes, servicios y copias de seguridad se conservarán.",
     "As configurações, serviços e backups serão mantidos.",
     "Einstellungen, Dienste und Backups bleiben erhalten.",
     "Asetukset, palvelut ja varmuuskopiot säilyvät.", "Pengaturan, layanan, dan cadangan tetap ada.",
     "设置、服务和备份将保留。", "सेटिंग्स, सेवाएँ और बैकअप बने रहेंगे।",
     "설정, 서비스, 백업은 그대로 유지됩니다.", "Ayarlar, hizmetler ve yedekler korunur.",
     "設定、サービス、バックアップはそのまま残ります。"),
    ("При следующем действии программа предложит установить помощник заново.",
     "Під час наступної дії програма запропонує встановити помічник знову.",
     "On your next action the app will offer to install the helper again.",
     "Lors de la prochaine action, l'application proposera de réinstaller l'assistant.",
     "En la siguiente acción, la aplicación ofrecerá instalar el asistente de nuevo.",
     "Na próxima ação, o aplicativo oferecerá instalar o auxiliar novamente.",
     "Bei der nächsten Aktion bietet die Anwendung an, den Helfer erneut zu installieren.",
     "Seuraavan toiminnon yhteydessä sovellus tarjoutuu asentamaan apuohjelman uudelleen.",
     "Pada tindakan berikutnya, aplikasi akan menawarkan untuk memasang helper lagi.",
     "下次执行操作时，程序会提示重新安装辅助程序。",
     "अगली कार्रवाई पर ऐप हेल्पर को फिर से इंस्टॉल करने का सुझाव देगा।",
     "다음 작업 시 앱이 도우미를 다시 설치하도록 안내합니다.",
     "Bir sonraki işlemde uygulama yardımcıyı yeniden kurmayı önerecektir.",
     "次の操作時に、ヘルパーの再インストールを案内します。"),
    ("Удалить", "Видалити", "Delete", "Supprimer", "Eliminar", "Excluir", "Löschen", "Poista", "Hapus",
     "删除", "हटाएँ", "삭제", "Sil", "削除"),
    ("Системный помощник и polkit-правило удалены", "Системний помічник і правило polkit видалено",
     "System helper and polkit rule removed", "Assistant système et règle polkit supprimés",
     "Asistente del sistema y regla de polkit eliminados", "Auxiliar do sistema e regra do polkit removidos",
     "Systemhelfer und polkit-Regel entfernt", "Järjestelmän apuohjelma ja polkit-sääntö poistettu",
     "Helper sistem dan aturan polkit dihapus", "已移除系统辅助程序和 polkit 规则",
     "सिस्टम हेल्पर और polkit नियम हटा दिए गए", "시스템 도우미와 polkit 규칙을 제거했습니다",
     "Sistem yardımcısı ve polkit kuralı kaldırıldı", "システムヘルパーと polkit ルールを削除しました"),
    ("Удаление помощника", "Видалення помічника", "Removing the helper", "Suppression de l'assistant",
     "Eliminación del asistente", "Remoção do auxiliar", "Entfernen des Helfers", "Apuohjelman poisto",
     "Penghapusan helper", "移除辅助程序", "हेल्पर हटाना", "도우미 제거", "Yardımcının kaldırılması",
     "ヘルパーの削除"),
 
    # ── установка помощника ──────────────────────────────────────────
    ("Одноразовая установка помощника", "Одноразове встановлення помічника", "One-time helper installation",
     "Installation unique de l'assistant", "Instalación única del asistente", "Instalação única do auxiliar",
     "Einmalige Installation des Helfers", "Apuohjelman kertaluonteinen asennus",
     "Pemasangan helper satu kali", "一次性安装辅助程序", "हेल्पर की एकबारगी स्थापना", "도우미 1회 설치",
     "Yardımcının tek seferlik kurulumu", "ヘルパーの初回インストール"),
    ("Установить", "Встановити", "Install", "Installer", "Instalar", "Instalar", "Installieren", "Asenna",
     "Pasang", "安装", "इंस्टॉल करें", "설치", "Kur", "インストール"),
    ("Чтобы менять системные настройки, PixelTweak один раз устанавливает небольшой системный помощник ({}) и правило polkit.",
     "Щоб змінювати системні налаштування, PixelTweak один раз встановлює невеликий системний помічник ({}) і правило polkit.",
     "To change system settings, PixelTweak installs a small system helper ({}) and a polkit rule, once.",
     "Pour modifier les réglages système, PixelTweak installe une seule fois un petit assistant système ({}) et une règle polkit.",
     "Para cambiar los ajustes del sistema, PixelTweak instala una sola vez un pequeño asistente del sistema ({}) y una regla de polkit.",
     "Para alterar as configurações do sistema, o PixelTweak instala uma única vez um pequeno auxiliar do sistema ({}) e uma regra do polkit.",
     "Um Systemeinstellungen zu ändern, installiert PixelTweak einmalig einen kleinen Systemhelfer ({}) und eine polkit-Regel.",
     "Järjestelmäasetusten muuttamiseksi PixelTweak asentaa kerran pienen järjestelmän apuohjelman ({}) ja polkit-säännön.",
     "Untuk mengubah pengaturan sistem, PixelTweak memasang sekali sebuah helper sistem kecil ({}) dan aturan polkit.",
     "为了更改系统设置，PixelTweak 会一次性安装一个小型系统辅助程序（{}）和一条 polkit 规则。",
     "सिस्टम सेटिंग्स बदलने के लिए PixelTweak एक बार एक छोटा सिस्टम हेल्पर ({}) और polkit नियम इंस्टॉल करता है।",
     "시스템 설정을 변경하기 위해 PixelTweak는 작은 시스템 도우미({})와 polkit 규칙을 한 번 설치합니다.",
     "Sistem ayarlarını değiştirmek için PixelTweak, küçük bir sistem yardımcısını ({}) ve bir polkit kuralını bir kez kurar.",
     "システム設定を変更するため、PixelTweak は小さなシステムヘルパー（{}）と polkit ルールを一度だけインストールします。"),
    ("Помощник умеет только заранее разрешённые операции (файлы настроек и несколько команд systemctl/sysctl).",
     "Помічник вміє виконувати лише заздалегідь дозволені операції (файли налаштувань і кілька команд systemctl/sysctl).",
     "The helper can only perform pre-approved operations (settings files and a few systemctl/sysctl commands).",
     "L'assistant ne peut effectuer que des opérations préalablement autorisées (fichiers de réglages et quelques commandes systemctl/sysctl).",
     "El asistente solo puede realizar operaciones permitidas de antemano (archivos de ajustes y algunos comandos systemctl/sysctl).",
     "O auxiliar só pode executar operações previamente permitidas (arquivos de configuração e alguns comandos systemctl/sysctl).",
     "Der Helfer beherrscht nur vorab erlaubte Operationen (Einstellungsdateien und einige systemctl/sysctl-Befehle).",
     "Apuohjelma osaa tehdä vain etukäteen sallittuja toimintoja (asetustiedostot ja muutama systemctl/sysctl-komento).",
     "Helper hanya dapat melakukan operasi yang telah diizinkan sebelumnya (berkas pengaturan dan beberapa perintah systemctl/sysctl).",
     "辅助程序只能执行预先允许的操作（设置文件和少数 systemctl/sysctl 命令）。",
     "हेल्पर केवल पहले से अनुमत कार्य कर सकता है (सेटिंग्स फ़ाइलें और कुछ systemctl/sysctl कमांड)।",
     "도우미는 미리 허용된 작업(설정 파일과 일부 systemctl/sysctl 명령)만 수행할 수 있습니다.",
     "Yardımcı yalnızca önceden izin verilen işlemleri yapabilir (ayar dosyaları ve birkaç systemctl/sysctl komutu).",
     "ヘルパーは、あらかじめ許可された操作（設定ファイルと一部の systemctl/sysctl コマンド）のみ実行できます。"),
    ("Сейчас система спросит пароль для установки — в этом окне будет упомянут python3, это нормально.",
     "Зараз система запитає пароль для встановлення — у цьому вікні буде згадано python3, це нормально.",
     "The system will now ask for your password to install it — this prompt will mention python3, which is normal.",
     "Le système va maintenant demander votre mot de passe pour l'installation — cette fenêtre mentionnera python3, c'est normal.",
     "Ahora el sistema pedirá su contraseña para instalarlo; en esa ventana aparecerá python3, es normal.",
     "Agora o sistema pedirá sua senha para instalar — nessa janela aparecerá python3, o que é normal.",
     "Das System fragt jetzt nach dem Passwort für die Installation – in diesem Fenster wird python3 erwähnt, das ist normal.",
     "Järjestelmä pyytää nyt salasanaa asennusta varten – tässä ikkunassa mainitaan python3, se on normaalia.",
     "Sistem akan meminta kata sandi untuk pemasangan — jendela ini akan menyebut python3, itu normal.",
     "系统现在会要求输入密码以进行安装——该窗口中会提到 python3，这是正常的。",
     "अब सिस्टम इंस्टॉल करने के लिए पासवर्ड माँगेगा — इस विंडो में python3 का उल्लेख होगा, यह सामान्य है।",
     "이제 시스템이 설치를 위한 비밀번호를 요청합니다. 이 창에는 python3가 표시되는데, 정상입니다.",
     "Sistem şimdi kurulum için parolanızı soracak — bu pencerede python3 geçecek, bu normaldir.",
     "これからシステムがインストール用のパスワードを求めます。このウィンドウには python3 と表示されますが、問題ありません。"),
    ("Дальше окно пароля будет называться «PixelTweak хочет изменить настройки производительности».",
     "Далі вікно пароля називатиметься «PixelTweak хоче змінити налаштування продуктивності».",
     "After that, the password prompt will read “PixelTweak wants to change system performance settings”.",
     "Ensuite, la fenêtre de mot de passe s'intitulera « PixelTweak souhaite modifier les réglages de performances ».",
     "Después, la ventana de contraseña mostrará «PixelTweak quiere cambiar los ajustes de rendimiento».",
     "Depois disso, a janela de senha exibirá «O PixelTweak quer alterar as configurações de desempenho».",
     "Danach lautet der Passwortdialog „PixelTweak möchte die Leistungseinstellungen ändern“.",
     "Jatkossa salasanaikkunan otsikkona on ”PixelTweak haluaa muuttaa suorituskykyasetuksia”.",
     "Selanjutnya, jendela kata sandi akan berjudul «PixelTweak ingin mengubah pengaturan kinerja».",
     "之后密码窗口将显示为「PixelTweak 想要更改性能设置」。",
     "इसके बाद पासवर्ड विंडो का शीर्षक होगा «PixelTweak प्रदर्शन सेटिंग्स बदलना चाहता है»।",
     "이후 비밀번호 창에는 「PixelTweak이(가) 성능 설정을 변경하려고 합니다」라고 표시됩니다.",
     "Bundan sonra parola penceresinde «PixelTweak performans ayarlarını değiştirmek istiyor» yazacak.",
     "以降、パスワード画面には「PixelTweak がパフォーマンス設定の変更を求めています」と表示されます。"),
    ("Помощник установлен", "Помічник встановлено", "Helper installed", "Assistant installé",
     "Asistente instalado", "Auxiliar instalado", "Helfer installiert", "Apuohjelma asennettu",
     "Helper terpasang", "辅助程序已安装", "हेल्पर इंस्टॉल हो गया", "도우미가 설치되었습니다",
     "Yardımcı kuruldu", "ヘルパーをインストールしました"),
    ("Установка отменена", "Встановлення скасовано", "Installation cancelled", "Installation annulée",
     "Instalación cancelada", "Instalação cancelada", "Installation abgebrochen", "Asennus peruttu",
     "Pemasangan dibatalkan", "安装已取消", "इंस्टॉलेशन रद्द किया गया", "설치가 취소되었습니다",
     "Kurulum iptal edildi", "インストールをキャンセルしました"),
    ("Не удалось установить помощник: {}", "Не вдалося встановити помічник: {}",
     "Could not install the helper: {}", "Impossible d'installer l'assistant : {}",
     "No se pudo instalar el asistente: {}", "Não foi possível instalar o auxiliar: {}",
     "Helfer konnte nicht installiert werden: {}", "Apuohjelman asennus epäonnistui: {}",
     "Gagal memasang helper: {}", "无法安装辅助程序：{}", "हेल्पर इंस्टॉल नहीं हो सका: {}",
     "도우미를 설치하지 못했습니다: {}", "Yardımcı kurulamadı: {}", "ヘルパーをインストールできませんでした: {}"),
    ("Установка помощника: {}", "Встановлення помічника: {}", "Helper installation: {}",
     "Installation de l'assistant : {}", "Instalación del asistente: {}", "Instalação do auxiliar: {}",
     "Installation des Helfers: {}", "Apuohjelman asennus: {}", "Pemasangan helper: {}", "安装辅助程序：{}",
     "हेल्पर इंस्टॉलेशन: {}", "도우미 설치: {}", "Yardımcı kurulumu: {}", "ヘルパーのインストール: {}"),
    ("Подождите: другая операция ещё выполняется", "Зачекайте: інша операція ще виконується",
     "Please wait: another operation is still running", "Veuillez patienter : une autre opération est en cours",
     "Espere: otra operación sigue en curso", "Aguarde: outra operação ainda está em andamento",
     "Bitte warten: Ein anderer Vorgang läuft noch", "Odota: toinen toiminto on vielä käynnissä",
     "Harap tunggu: operasi lain masih berjalan", "请稍候：另一项操作仍在进行",
     "कृपया प्रतीक्षा करें: दूसरी प्रक्रिया अभी चल रही है", "잠시 기다려 주세요: 다른 작업이 아직 진행 중입니다",
     "Lütfen bekleyin: başka bir işlem hâlâ sürüyor", "お待ちください: 別の処理が実行中です"),
    ("Запрос отменён. Если пароль уже был введён, часть шагов могла выполниться — см. журнал",
     "Запит скасовано. Якщо пароль уже було введено, частина кроків могла виконатися — див. журнал",
     "Request cancelled. If the password was already entered, some steps may have run — see the log",
     "Demande annulée. Si le mot de passe a déjà été saisi, certaines étapes ont pu s'exécuter — voir le journal",
     "Solicitud cancelada. Si ya se introdujo la contraseña, es posible que se hayan ejecutado algunos pasos; consulte el registro",
     "Solicitação cancelada. Se a senha já foi digitada, algumas etapas podem ter sido executadas — veja o registro",
     "Anfrage abgebrochen. Wurde das Passwort bereits eingegeben, wurden eventuell einige Schritte ausgeführt – siehe Protokoll",
     "Pyyntö peruttu. Jos salasana ehdittiin jo antaa, osa vaiheista on voinut suorittua – katso loki",
     "Permintaan dibatalkan. Jika kata sandi sudah dimasukkan, sebagian langkah mungkin telah dijalankan — lihat log",
     "请求已取消。如果密码已输入，部分步骤可能已执行——请查看日志",
     "अनुरोध रद्द किया गया। यदि पासवर्ड पहले ही दर्ज हो चुका था, तो कुछ चरण पूरे हो चुके हो सकते हैं — लॉग देखें",
     "요청이 취소되었습니다. 비밀번호를 이미 입력했다면 일부 단계가 실행되었을 수 있습니다 — 로그를 확인하세요",
     "İstek iptal edildi. Parola zaten girildiyse bazı adımlar çalışmış olabilir — günlüğe bakın",
     "リクエストを取り消しました。パスワード入力済みの場合、一部の手順が実行された可能性があります — ログを確認してください"),
    ("отменено (пароль не введён)", "скасовано (пароль не введено)", "cancelled (password not entered)",
     "annulé (mot de passe non saisi)", "cancelado (contraseña no introducida)",
     "cancelado (senha não digitada)", "abgebrochen (Passwort nicht eingegeben)",
     "peruttu (salasanaa ei annettu)", "dibatalkan (kata sandi tidak dimasukkan)", "已取消（未输入密码）",
     "रद्द (पासवर्ड दर्ज नहीं किया गया)", "취소됨(비밀번호 미입력)", "iptal edildi (parola girilmedi)",
     "キャンセルされました（パスワード未入力）"),
    ("неизвестная ошибка", "невідома помилка", "unknown error", "erreur inconnue", "error desconocido",
     "erro desconhecido", "unbekannter Fehler", "tuntematon virhe", "kesalahan tidak diketahui", "未知错误",
     "अज्ञात त्रुटि", "알 수 없는 오류", "bilinmeyen hata", "不明なエラー"),
    ("выполнено {} из {}", "виконано {} з {}", "completed {} of {}", "{} sur {} effectués",
     "completados {} de {}", "concluídos {} de {}", "{} von {} ausgeführt", "suoritettu {} / {}",
     "selesai {} dari {}", "已完成 {}/{}", "{}/{} पूरे", "{}/{} 완료", "{}/{} tamamlandı", "{}/{} 完了"),
    ("не удалось: {}", "не вдалося: {}", "failed: {}", "échec : {}", "falló: {}", "falhou: {}",
     "fehlgeschlagen: {}", "epäonnistui: {}", "gagal: {}", "失败：{}", "विफल: {}", "실패: {}",
     "başarısız: {}", "失敗: {}"),
    ("pkexec не найден", "pkexec не знайдено", "pkexec not found", "pkexec introuvable",
     "pkexec no encontrado", "pkexec não encontrado", "pkexec nicht gefunden", "pkexec ei löytynyt",
     "pkexec tidak ditemukan", "未找到 pkexec", "pkexec नहीं मिला", "pkexec를 찾을 수 없습니다",
     "pkexec bulunamadı", "pkexec が見つかりません"),
    ("откат", "відкат", "rollback", "restauration", "reversión", "reversão", "Zurücksetzen", "palautus",
     "pengembalian", "回滚", "वापसी", "되돌리기", "geri alma", "元に戻す"),
    ("сброс", "скидання", "reset", "réinitialisation", "restablecimiento", "redefinição", "Zurücksetzen",
     "nollaus", "penyetelan ulang", "重置", "रीसेट", "초기화", "sıfırlama", "リセット"),
    ("удаление", "видалення", "removal", "suppression", "eliminación", "remoção", "Entfernen", "poisto",
     "penghapusan", "删除", "हटाना", "삭제", "kaldırma", "削除"),
    ("Сначала", "Спочатку", "First", "D'abord", "Primero", "Primeiro", "Zuerst", "Ensin", "Pertama", "请先",
     "पहले", "먼저", "Önce", "まず"),
    ("{}: откат выполнен (перезапустите PixelTweak, чтобы обновить поля)",
     "{}: відкат виконано (перезапустіть PixelTweak, щоб оновити поля)",
     "{}: rolled back (restart PixelTweak to refresh the fields)",
     "{} : restauration effectuée (redémarrez PixelTweak pour actualiser les champs)",
     "{}: reversión realizada (reinicie PixelTweak para actualizar los campos)",
     "{}: reversão feita (reinicie o PixelTweak para atualizar os campos)",
     "{}: Zurücksetzen durchgeführt (PixelTweak neu starten, um die Felder zu aktualisieren)",
     "{}: palautus tehty (käynnistä PixelTweak uudelleen päivittääksesi kentät)",
     "{}: pengembalian selesai (mulai ulang PixelTweak untuk menyegarkan kolom)",
     "{}：已回滚（重启 PixelTweak 以刷新字段）",
     "{}: वापसी हो गई (फ़ील्ड अपडेट करने के लिए PixelTweak फिर से चलाएँ)",
     "{}: 되돌리기 완료(입력란을 갱신하려면 PixelTweak를 다시 시작하세요)",
     "{}: geri alındı (alanları yenilemek için PixelTweak'i yeniden başlatın)",
     "{}: 元に戻しました（入力欄を更新するには PixelTweak を再起動してください）"),
 
    # ── ZRAM ─────────────────────────────────────────────────────────
    ("ZRAM-генератор", "ZRAM-генератор", "ZRAM generator", "Générateur ZRAM", "Generador de ZRAM",
     "Gerador de ZRAM", "ZRAM-Generator", "ZRAM-generaattori", "Generator ZRAM", "ZRAM 生成器",
     "ZRAM जनरेटर", "ZRAM 생성기", "ZRAM üretici", "ZRAM ジェネレーター"),
    ("Размер в MiB (например: ram / 2 или 4096)", "Розмір у MiB (наприклад: ram / 2 або 4096)",
     "Size in MiB (for example: ram / 2 or 4096)", "Taille en MiB (par ex. : ram / 2 ou 4096)",
     "Tamaño en MiB (por ejemplo: ram / 2 o 4096)", "Tamanho em MiB (por exemplo: ram / 2 ou 4096)",
     "Größe in MiB (z. B.: ram / 2 oder 4096)", "Koko MiB:nä (esim. ram / 2 tai 4096)",
     "Ukuran dalam MiB (mis.: ram / 2 atau 4096)", "大小（MiB，例如：ram / 2 或 4096）",
     "आकार MiB में (उदा.: ram / 2 या 4096)", "크기(MiB, 예: ram / 2 또는 4096)",
     "MiB cinsinden boyut (örn. ram / 2 veya 4096)", "サイズ（MiB、例: ram / 2 または 4096）"),
    ("Алгоритм сжатия (из ядра)", "Алгоритм стиснення (з ядра)", "Compression algorithm (from the kernel)",
     "Algorithme de compression (du noyau)", "Algoritmo de compresión (del kernel)",
     "Algoritmo de compressão (do kernel)", "Kompressionsalgorithmus (vom Kernel)",
     "Pakkausalgoritmi (ytimestä)", "Algoritma kompresi (dari kernel)", "压缩算法（来自内核）",
     "संपीड़न एल्गोरिदम (कर्नेल से)", "압축 알고리즘(커널 제공)", "Sıkıştırma algoritması (çekirdekten)",
     "圧縮アルゴリズム（カーネルから）"),
    ("Swap активен", "Swap активний", "Swap active", "Swap actif", "Swap activo", "Swap ativo", "Swap aktiv",
     "Swap aktiivinen", "Swap aktif", "Swap 已启用", "Swap सक्रिय", "Swap 활성", "Swap etkin", "Swap 有効"),
    ("занято {} MB", "зайнято {} MB", "in use: {} MB", "utilisé : {} MB", "en uso: {} MB", "em uso: {} MB",
     "belegt: {} MB", "käytössä: {} MB", "terpakai: {} MB", "已用 {} MB", "उपयोग में: {} MB", "사용 중: {} MB",
     "kullanımda: {} MB", "使用中: {} MB"),
    ("управляется не zram-generator (настройки ниже не повлияют)",
     "керується не zram-generator (налаштування нижче не подіють)",
     "not managed by zram-generator (settings below will have no effect)",
     "non géré par zram-generator (les réglages ci-dessous sont sans effet)",
     "no lo gestiona zram-generator (los ajustes de abajo no tendrán efecto)",
     "não é gerenciado pelo zram-generator (as configurações abaixo não terão efeito)",
     "nicht von zram-generator verwaltet (die Einstellungen unten haben keine Wirkung)",
     "ei zram-generatorin hallinnassa (alla olevat asetukset eivät vaikuta)",
     "tidak dikelola oleh zram-generator (pengaturan di bawah tidak berpengaruh)",
     "并非由 zram-generator 管理（下方设置不会生效）",
     "zram-generator द्वारा प्रबंधित नहीं (नीचे की सेटिंग्स का असर नहीं होगा)",
     "zram-generator가 관리하지 않음(아래 설정은 적용되지 않음)",
     "zram-generator tarafından yönetilmiyor (aşağıdaki ayarlar etkili olmaz)",
     "zram-generator の管理外（下の設定は反映されません）"),
    ("Устройство zram0 есть, но swap не включён", "Пристрій zram0 є, але swap не ввімкнено",
     "The zram0 device exists, but swap is not enabled",
     "Le périphérique zram0 existe, mais le swap n'est pas activé",
     "El dispositivo zram0 existe, pero el swap no está activado",
     "O dispositivo zram0 existe, mas o swap não está ativado",
     "Das Gerät zram0 ist vorhanden, aber Swap ist nicht aktiviert",
     "zram0-laite on olemassa, mutta swap ei ole käytössä",
     "Perangkat zram0 ada, tetapi swap tidak diaktifkan", "存在 zram0 设备，但未启用 swap",
     "zram0 डिवाइस मौजूद है, लेकिन swap चालू नहीं है", "zram0 장치는 있지만 swap이 켜져 있지 않습니다",
     "zram0 aygıtı var, ancak swap etkin değil", "zram0 デバイスはありますが、swap は有効ではありません"),
    ("ZRAM не активен", "ZRAM не активний", "ZRAM is not active", "ZRAM inactif", "ZRAM no está activo",
     "ZRAM não está ativo", "ZRAM ist nicht aktiv", "ZRAM ei ole aktiivinen", "ZRAM tidak aktif",
     "ZRAM 未启用", "ZRAM सक्रिय नहीं है", "ZRAM이 활성화되어 있지 않습니다", "ZRAM etkin değil",
     "ZRAM は無効です"),
    ("не установлен systemd-zram-generator", "systemd-zram-generator не встановлено",
     "systemd-zram-generator is not installed", "systemd-zram-generator n'est pas installé",
     "systemd-zram-generator no está instalado", "systemd-zram-generator não está instalado",
     "systemd-zram-generator ist nicht installiert", "systemd-zram-generator ei ole asennettu",
     "systemd-zram-generator belum terpasang", "未安装 systemd-zram-generator",
     "systemd-zram-generator इंस्टॉल नहीं है", "systemd-zram-generator가 설치되어 있지 않습니다",
     "systemd-zram-generator kurulu değil", "systemd-zram-generator がインストールされていません"),
    ("ZRAM: неверный размер — {}", "ZRAM: неправильний розмір — {}", "ZRAM: invalid size — {}",
     "ZRAM : taille invalide — {}", "ZRAM: tamaño no válido — {}", "ZRAM: tamanho inválido — {}",
     "ZRAM: ungültige Größe — {}", "ZRAM: virheellinen koko — {}", "ZRAM: ukuran tidak valid — {}",
     "ZRAM：大小无效 — {}", "ZRAM: अमान्य आकार — {}", "ZRAM: 잘못된 크기 — {}", "ZRAM: geçersiz boyut — {}",
     "ZRAM: サイズが不正です — {}"),
    ("ZRAM: {} MiB вне разумных пределов (64 MiB … 4×RAM)",
     "ZRAM: {} MiB поза розумними межами (64 MiB … 4×RAM)",
     "ZRAM: {} MiB is outside reasonable limits (64 MiB … 4×RAM)",
     "ZRAM : {} MiB hors des limites raisonnables (64 MiB … 4×RAM)",
     "ZRAM: {} MiB está fuera de los límites razonables (64 MiB … 4×RAM)",
     "ZRAM: {} MiB está fora dos limites razoáveis (64 MiB … 4×RAM)",
     "ZRAM: {} MiB liegt außerhalb sinnvoller Grenzen (64 MiB … 4×RAM)",
     "ZRAM: {} MiB on kohtuullisten rajojen ulkopuolella (64 MiB … 4×RAM)",
     "ZRAM: {} MiB di luar batas wajar (64 MiB … 4×RAM)",
     "ZRAM：{} MiB 超出合理范围（64 MiB … 4×RAM）",
     "ZRAM: {} MiB उचित सीमा से बाहर है (64 MiB … 4×RAM)",
     "ZRAM: {} MiB은(는) 합리적인 범위를 벗어났습니다(64 MiB … 4×RAM)",
     "ZRAM: {} MiB makul sınırların dışında (64 MiB … 4×RAM)",
     "ZRAM: {} MiB は妥当な範囲外です（64 MiB … 4×RAM）"),
    ("ZRAM: сохранено, применится после перезагрузки", "ZRAM: збережено, застосується після перезавантаження",
     "ZRAM: saved, will apply after reboot", "ZRAM : enregistré, sera appliqué après le redémarrage",
     "ZRAM: guardado, se aplicará tras reiniciar", "ZRAM: salvo, será aplicado após reiniciar",
     "ZRAM: gespeichert, wird nach dem Neustart angewendet",
     "ZRAM: tallennettu, otetaan käyttöön uudelleenkäynnistyksen jälkeen",
     "ZRAM: tersimpan, akan diterapkan setelah reboot", "ZRAM：已保存，重启后生效",
     "ZRAM: सहेजा गया, रीबूट के बाद लागू होगा", "ZRAM: 저장됨, 재부팅 후 적용됩니다",
     "ZRAM: kaydedildi, yeniden başlatmadan sonra uygulanacak", "ZRAM: 保存しました。再起動後に適用されます"),
    ("ZRAM: применено ({} MiB, {})", "ZRAM: застосовано ({} MiB, {})", "ZRAM: applied ({} MiB, {})",
     "ZRAM : appliqué ({} MiB, {})", "ZRAM: aplicado ({} MiB, {})", "ZRAM: aplicado ({} MiB, {})",
     "ZRAM: angewendet ({} MiB, {})", "ZRAM: otettu käyttöön ({} MiB, {})", "ZRAM: diterapkan ({} MiB, {})",
     "ZRAM：已应用（{} MiB，{}）", "ZRAM: लागू किया गया ({} MiB, {})", "ZRAM: 적용됨({} MiB, {})",
     "ZRAM: uygulandı ({} MiB, {})", "ZRAM: 適用しました（{} MiB、{}）"),
    ("Перезапустить ZRAM?", "Перезапустити ZRAM?", "Restart ZRAM?", "Redémarrer ZRAM ?", "¿Reiniciar ZRAM?",
     "Reiniciar o ZRAM?", "ZRAM neu starten?", "Käynnistetäänkö ZRAM uudelleen?", "Mulai ulang ZRAM?",
     "要重启 ZRAM 吗？", "ZRAM पुनः चालू करें?", "ZRAM을 다시 시작할까요?", "ZRAM yeniden başlatılsın mı?",
     "ZRAM を再起動しますか？"),
    ("Сейчас в ZRAM занято {} MB, свободно RAM ≈ {} MB.",
     "Зараз у ZRAM зайнято {} MB, вільної RAM ≈ {} MB.",
     "Currently {} MB is used in ZRAM; free RAM is ≈ {} MB.",
     "Actuellement, {} MB sont utilisés dans ZRAM ; RAM libre ≈ {} MB.",
     "Ahora hay {} MB en uso en ZRAM; RAM libre ≈ {} MB.",
     "Agora há {} MB em uso no ZRAM; RAM livre ≈ {} MB.",
     "Derzeit sind {} MB in ZRAM belegt, freier RAM ≈ {} MB.",
     "ZRAMissa on tällä hetkellä käytössä {} MB, vapaata RAMia ≈ {} MB.",
     "Saat ini ZRAM terpakai {} MB, RAM bebas ≈ {} MB.",
     "ZRAM 当前已用 {} MB，可用 RAM ≈ {} MB。",
     "अभी ZRAM में {} MB उपयोग में है, खाली RAM ≈ {} MB है।",
     "현재 ZRAM 사용량은 {} MB, 여유 RAM은 약 {} MB입니다.",
     "Şu anda ZRAM'de {} MB kullanımda, boş RAM ≈ {} MB.",
     "現在 ZRAM は {} MB 使用中で、空き RAM は約 {} MB です。"),
    ("Для применения ZRAM-swap временно отключается: данные из него возвращаются в память.",
     "Для застосування ZRAM-swap тимчасово вимикається: дані з нього повертаються в пам'ять.",
     "To apply the change, ZRAM swap is temporarily turned off: its data is moved back into memory.",
     "Pour appliquer le changement, le swap ZRAM est temporairement désactivé : ses données retournent en mémoire.",
     "Para aplicar el cambio, el swap de ZRAM se desactiva temporalmente: sus datos vuelven a la memoria.",
     "Para aplicar a alteração, o swap do ZRAM é desativado temporariamente: seus dados voltam para a memória.",
     "Zum Anwenden wird der ZRAM-Swap vorübergehend deaktiviert: Seine Daten werden zurück in den Speicher verschoben.",
     "Käyttöönottoa varten ZRAM-swap poistetaan hetkeksi käytöstä: sen data siirretään takaisin muistiin.",
     "Untuk menerapkan perubahan, swap ZRAM dinonaktifkan sementara: datanya dikembalikan ke memori.",
     "应用时会暂时停用 ZRAM swap：其中的数据会回到内存。",
     "लागू करने के लिए ZRAM swap अस्थायी रूप से बंद किया जाता है: उसका डेटा वापस मेमोरी में चला जाता है।",
     "적용하려면 ZRAM swap을 일시적으로 끕니다. 그 안의 데이터는 메모리로 되돌아갑니다.",
     "Uygulamak için ZRAM swap geçici olarak kapatılır: içindeki veriler belleğe geri döner.",
     "適用のため ZRAM swap を一時的に無効にします。その中のデータはメモリに戻されます。"),
    ("Памяти достаточно — можно применить сейчас.", "Пам'яті достатньо — можна застосувати зараз.",
     "There is enough memory — you can apply it now.",
     "La mémoire est suffisante — vous pouvez l'appliquer maintenant.",
     "Hay memoria suficiente: puede aplicarlo ahora.", "Há memória suficiente — você pode aplicar agora.",
     "Der Speicher reicht aus – Sie können jetzt anwenden.",
     "Muistia on riittävästi – voit ottaa muutoksen käyttöön heti.",
     "Memori cukup — bisa diterapkan sekarang.", "内存充足——可以立即应用。",
     "मेमोरी पर्याप्त है — अभी लागू किया जा सकता है।", "메모리가 충분하므로 지금 적용할 수 있습니다.",
     "Bellek yeterli — şimdi uygulayabilirsiniz.", "メモリは十分です。今すぐ適用できます。"),
    ("Свободной RAM не хватает для безопасного перезапуска (нужно ≈ {} MB), иначе система может убить процессы.",
     "Вільної RAM не вистачає для безпечного перезапуску (потрібно ≈ {} MB), інакше система може вбити процеси.",
     "There isn't enough free RAM for a safe restart (≈ {} MB needed); otherwise the system may kill processes.",
     "Pas assez de RAM libre pour un redémarrage sûr (≈ {} MB nécessaires), sinon le système risque de tuer des processus.",
     "No hay suficiente RAM libre para reiniciar con seguridad (se necesitan ≈ {} MB); de lo contrario el sistema podría matar procesos.",
     "Não há RAM livre suficiente para reiniciar com segurança (necessário ≈ {} MB); caso contrário o sistema pode encerrar processos.",
     "Nicht genug freier RAM für einen sicheren Neustart (≈ {} MB nötig), sonst könnte das System Prozesse beenden.",
     "Vapaata RAMia ei riitä turvalliseen uudelleenkäynnistykseen (tarvitaan ≈ {} MB), muuten järjestelmä voi tappaa prosesseja.",
     "RAM bebas tidak cukup untuk memulai ulang dengan aman (perlu ≈ {} MB); jika tidak, sistem bisa menghentikan proses.",
     "可用 RAM 不足以安全重启（需要约 {} MB），否则系统可能会终止进程。",
     "सुरक्षित पुनः आरंभ के लिए खाली RAM पर्याप्त नहीं है (≈ {} MB चाहिए), वरना सिस्टम प्रक्रियाएँ बंद कर सकता है।",
     "안전하게 다시 시작하기에 여유 RAM이 부족합니다(약 {} MB 필요). 그렇지 않으면 시스템이 프로세스를 종료할 수 있습니다.",
     "Güvenli yeniden başlatma için boş RAM yetersiz (≈ {} MB gerekli), aksi halde sistem işlemleri sonlandırabilir.",
     "安全に再起動するには空き RAM が足りません（約 {} MB が必要です）。足りないと、システムがプロセスを強制終了する可能性があります。"),
    ("Настройка применится после перезагрузки.", "Налаштування застосується після перезавантаження.",
     "The setting will apply after a reboot.", "Le réglage sera appliqué après le redémarrage.",
     "El ajuste se aplicará tras reiniciar.", "A configuração será aplicada após reiniciar.",
     "Die Einstellung wird nach dem Neustart angewendet.",
     "Asetus otetaan käyttöön uudelleenkäynnistyksen jälkeen.",
     "Pengaturan akan diterapkan setelah reboot.", "该设置将在重启后生效。",
     "सेटिंग रीबूट के बाद लागू होगी।", "설정은 재부팅 후 적용됩니다.",
     "Ayar yeniden başlatmadan sonra uygulanacak.", "設定は再起動後に適用されます。"),
    ("Только сохранить", "Лише зберегти", "Save only", "Enregistrer seulement", "Solo guardar",
     "Apenas salvar", "Nur speichern", "Vain tallenna", "Simpan saja", "仅保存", "केवल सहेजें", "저장만",
     "Yalnızca kaydet", "保存のみ"),
    ("Применить сейчас", "Застосувати зараз", "Apply now", "Appliquer maintenant", "Aplicar ahora",
     "Aplicar agora", "Jetzt anwenden", "Käytä nyt", "Terapkan sekarang", "立即应用", "अभी लागू करें",
     "지금 적용", "Şimdi uygula", "今すぐ適用"),
    ("ZRAM: откат выполнен и применён", "ZRAM: відкат виконано та застосовано",
     "ZRAM: rolled back and applied", "ZRAM : restauration effectuée et appliquée",
     "ZRAM: reversión realizada y aplicada", "ZRAM: reversão feita e aplicada",
     "ZRAM: Zurücksetzen durchgeführt und angewendet", "ZRAM: palautus tehty ja otettu käyttöön",
     "ZRAM: pengembalian selesai dan diterapkan", "ZRAM：已回滚并应用",
     "ZRAM: वापसी हो गई और लागू की गई", "ZRAM: 되돌리기 완료 및 적용됨", "ZRAM: geri alındı ve uygulandı",
     "ZRAM: 元に戻して適用しました"),
    ("ZRAM: конфиг откачен, размер обновится после перезагрузки (мало свободной RAM)",
     "ZRAM: конфіг відкочено, розмір оновиться після перезавантаження (мало вільної RAM)",
     "ZRAM: config rolled back, size will update after reboot (low free RAM)",
     "ZRAM : configuration restaurée, la taille sera mise à jour après le redémarrage (peu de RAM libre)",
     "ZRAM: configuración revertida, el tamaño se actualizará tras reiniciar (poca RAM libre)",
     "ZRAM: configuração revertida, o tamanho será atualizado após reiniciar (pouca RAM livre)",
     "ZRAM: Konfiguration zurückgesetzt, Größe wird nach dem Neustart aktualisiert (wenig freier RAM)",
     "ZRAM: asetukset palautettu, koko päivittyy uudelleenkäynnistyksen jälkeen (vähän vapaata RAMia)",
     "ZRAM: konfigurasi dikembalikan, ukuran diperbarui setelah reboot (RAM bebas sedikit)",
     "ZRAM：配置已回滚，大小将在重启后更新（可用 RAM 不足）",
     "ZRAM: कॉन्फ़िग वापस लाई गई, आकार रीबूट के बाद अपडेट होगा (खाली RAM कम है)",
     "ZRAM: 설정을 되돌렸으며 크기는 재부팅 후 갱신됩니다(여유 RAM 부족)",
     "ZRAM: yapılandırma geri alındı, boyut yeniden başlatmadan sonra güncellenecek (boş RAM az)",
     "ZRAM: 設定を元に戻しました。サイズは再起動後に更新されます（空き RAM が少ないため）"),
 
    # ── ядро (sysctl) ────────────────────────────────────────────────
    ("Ядро", "Ядро", "Kernel", "Noyau", "Kernel", "Kernel", "Kernel", "Ydin", "Kernel", "内核", "कर्नेल",
     "커널", "Çekirdek", "カーネル"),
    ("Параметры vm.*", "Параметри vm.*", "vm.* parameters", "Paramètres vm.*", "Parámetros vm.*",
     "Parâmetros vm.*", "vm.*-Parameter", "vm.*-parametrit", "Parameter vm.*", "vm.* 参数", "vm.* पैरामीटर",
     "vm.* 매개변수", "vm.* parametreleri", "vm.* パラメーター"),
    ("в файл попадают только изменённые параметры", "у файл потрапляють лише змінені параметри",
     "only changed parameters are written to the file",
     "seuls les paramètres modifiés sont écrits dans le fichier",
     "solo se escriben en el archivo los parámetros modificados",
     "apenas os parâmetros alterados são gravados no arquivo",
     "nur geänderte Parameter werden in die Datei geschrieben",
     "tiedostoon kirjoitetaan vain muutetut parametrit",
     "hanya parameter yang diubah yang ditulis ke berkas", "仅将修改过的参数写入文件",
     "फ़ाइल में केवल बदले गए पैरामीटर लिखे जाते हैं", "변경된 매개변수만 파일에 기록됩니다",
     "dosyaya yalnızca değiştirilen parametreler yazılır", "変更したパラメーターのみがファイルに書き込まれます"),
    ("в ядре сейчас: {}", "у ядрі зараз: {}", "in kernel now: {}", "dans le noyau actuellement : {}",
     "en el kernel ahora: {}", "no kernel agora: {}", "im Kernel derzeit: {}", "ytimessä nyt: {}",
     "di kernel saat ini: {}", "内核当前值：{}", "कर्नेल में अभी: {}", "현재 커널 값: {}",
     "çekirdekte şu an: {}", "カーネルの現在値: {}"),
    ("задано PixelTweak", "задано PixelTweak", "set by PixelTweak", "défini par PixelTweak",
     "definido por PixelTweak", "definido pelo PixelTweak", "von PixelTweak gesetzt",
     "PixelTweakin asettama", "diatur oleh PixelTweak", "由 PixelTweak 设置", "PixelTweak द्वारा सेट",
     "PixelTweak에서 설정됨", "PixelTweak tarafından ayarlandı", "PixelTweak が設定"),
    ("Применить параметры ядра", "Застосувати параметри ядра", "Apply kernel parameters",
     "Appliquer les paramètres du noyau", "Aplicar parámetros del kernel", "Aplicar parâmetros do kernel",
     "Kernel-Parameter anwenden", "Käytä ytimen parametrit", "Terapkan parameter kernel", "应用内核参数",
     "कर्नेल पैरामीटर लागू करें", "커널 매개변수 적용", "Çekirdek parametrelerini uygula",
     "カーネルパラメーターを適用"),
    ("Ядро: нечего применять — значения совпадают с текущими",
     "Ядро: нічого застосовувати — значення збігаються з поточними",
     "Kernel: nothing to apply — values match the current ones",
     "Noyau : rien à appliquer — les valeurs correspondent aux valeurs actuelles",
     "Kernel: nada que aplicar: los valores coinciden con los actuales",
     "Kernel: nada a aplicar — os valores coincidem com os atuais",
     "Kernel: Nichts anzuwenden – die Werte entsprechen den aktuellen",
     "Ydin: ei mitään otettavaa käyttöön – arvot vastaavat nykyisiä",
     "Kernel: tidak ada yang diterapkan — nilai sama dengan yang sekarang",
     "内核：无需应用——数值与当前相同",
     "कर्नेल: लागू करने के लिए कुछ नहीं — मान वर्तमान मानों जैसे ही हैं",
     "커널: 적용할 것이 없습니다 — 값이 현재와 같습니다",
     "Çekirdek: uygulanacak bir şey yok — değerler mevcutlarla aynı",
     "カーネル: 適用するものはありません — 値は現在と同じです"),
    ("Ядро: dirty_background_ratio не может быть больше dirty_ratio",
     "Ядро: dirty_background_ratio не може бути більшим за dirty_ratio",
     "Kernel: dirty_background_ratio cannot be greater than dirty_ratio",
     "Noyau : dirty_background_ratio ne peut pas dépasser dirty_ratio",
     "Kernel: dirty_background_ratio no puede ser mayor que dirty_ratio",
     "Kernel: dirty_background_ratio não pode ser maior que dirty_ratio",
     "Kernel: dirty_background_ratio darf nicht größer als dirty_ratio sein",
     "Ydin: dirty_background_ratio ei voi olla suurempi kuin dirty_ratio",
     "Kernel: dirty_background_ratio tidak boleh lebih besar dari dirty_ratio",
     "内核：dirty_background_ratio 不能大于 dirty_ratio",
     "कर्नेल: dirty_background_ratio, dirty_ratio से बड़ा नहीं हो सकता",
     "커널: dirty_background_ratio는 dirty_ratio보다 클 수 없습니다",
     "Çekirdek: dirty_background_ratio, dirty_ratio'dan büyük olamaz",
     "カーネル: dirty_background_ratio は dirty_ratio より大きくできません"),
    ("Ядро: применено ({} парам.)", "Ядро: застосовано ({} парам.)", "Kernel: applied ({} params)",
     "Noyau : appliqué ({} param.)", "Kernel: aplicado ({} parám.)", "Kernel: aplicado ({} parâm.)",
     "Kernel: angewendet ({} Param.)", "Ydin: otettu käyttöön ({} param.)", "Kernel: diterapkan ({} param.)",
     "内核：已应用（{} 个参数）", "कर्नेल: लागू किया गया ({} पैरामीटर)", "커널: 적용됨({}개 매개변수)",
     "Çekirdek: uygulandı ({} parametre)", "カーネル: 適用しました（{} 個）"),
 
    # ── EarlyOOM ─────────────────────────────────────────────────────
    ("Защита от OOM", "Захист від OOM", "OOM protection", "Protection contre l'OOM", "Protección contra OOM",
     "Proteção contra OOM", "OOM-Schutz", "OOM-suojaus", "Perlindungan OOM", "OOM 保护", "OOM सुरक्षा",
     "OOM 보호", "OOM koruması", "OOM 保護"),
    ("earlyoom не установлен (sudo apt install earlyoom)", "earlyoom не встановлено (sudo apt install earlyoom)",
     "earlyoom is not installed (sudo apt install earlyoom)",
     "earlyoom n'est pas installé (sudo apt install earlyoom)",
     "earlyoom no está instalado (sudo apt install earlyoom)",
     "earlyoom não está instalado (sudo apt install earlyoom)",
     "earlyoom ist nicht installiert (sudo apt install earlyoom)",
     "earlyoomia ei ole asennettu (sudo apt install earlyoom)",
     "earlyoom belum terpasang (sudo apt install earlyoom)", "未安装 earlyoom（sudo apt install earlyoom）",
     "earlyoom इंस्टॉल नहीं है (sudo apt install earlyoom)",
     "earlyoom이 설치되어 있지 않습니다(sudo apt install earlyoom)",
     "earlyoom kurulu değil (sudo apt install earlyoom)",
     "earlyoom がインストールされていません（sudo apt install earlyoom）"),
    ("Служба активна", "Служба активна", "Service active", "Service actif", "Servicio activo",
     "Serviço ativo", "Dienst aktiv", "Palvelu aktiivinen", "Layanan aktif", "服务运行中", "सेवा सक्रिय",
     "서비스 실행 중", "Hizmet etkin", "サービス稼働中"),
    ("Служба остановлена", "Службу зупинено", "Service stopped", "Service arrêté", "Servicio detenido",
     "Serviço parado", "Dienst gestoppt", "Palvelu pysäytetty", "Layanan dihentikan", "服务已停止",
     "सेवा रुकी हुई है", "서비스 중지됨", "Hizmet durduruldu", "サービス停止中"),
    ("Порог свободной памяти (%) -m", "Поріг вільної пам'яті (%) -m", "Free memory threshold (%) -m",
     "Seuil de mémoire libre (%) -m", "Umbral de memoria libre (%) -m", "Limite de memória livre (%) -m",
     "Schwellenwert freier Speicher (%) -m", "Vapaan muistin raja (%) -m", "Ambang memori bebas (%) -m",
     "可用内存阈值 (%) -m", "खाली मेमोरी सीमा (%) -m", "여유 메모리 임계값(%) -m", "Boş bellek eşiği (%) -m",
     "空きメモリのしきい値 (%) -m"),
    ("если свободно меньше — убиваем процесс", "якщо вільно менше — вбиваємо процес",
     "if free memory drops below this, a process is killed",
     "si la mémoire libre passe en dessous, un processus est tué",
     "si queda menos libre, se mata un proceso", "se houver menos livre, um processo é encerrado",
     "wenn weniger frei ist, wird ein Prozess beendet", "jos vapaata on vähemmän, prosessi tapetaan",
     "jika bebas kurang dari ini, proses dihentikan", "可用量低于此值时终止进程",
     "खाली मेमोरी इससे कम होने पर प्रक्रिया बंद की जाती है", "여유가 이보다 적으면 프로세스를 종료합니다",
     "boş bellek bunun altına düşerse bir işlem sonlandırılır", "空きがこれ未満になるとプロセスを終了します"),
    ("сохраняется «{}»", "зберігається «{}»", "«{}» is kept", "« {} » est conservé", "se conserva «{}»",
     "«{}» é mantido", "„{}“ bleibt erhalten", "«{}» säilytetään", "«{}» dipertahankan", "保留「{}」",
     "«{}» सुरक्षित रखा जाता है", "「{}」 유지됨", "«{}» korunur", "「{}」を保持"),
    ("Порог свободного swap (%) -S", "Поріг вільного swap (%) -S", "Free swap threshold (%) -S",
     "Seuil de swap libre (%) -S", "Umbral de swap libre (%) -S", "Limite de swap livre (%) -S",
     "Schwellenwert freier Swap (%) -S", "Vapaan swapin raja (%) -S", "Ambang swap bebas (%) -S",
     "可用 swap 阈值 (%) -S", "खाली swap सीमा (%) -S", "여유 swap 임계값(%) -S", "Boş swap eşiği (%) -S",
     "空き swap のしきい値 (%) -S"),
    ("аналогично для swap", "аналогічно для swap", "same for swap", "idem pour le swap",
     "lo mismo para el swap", "o mesmo para o swap", "entsprechend für Swap", "sama swapille",
     "sama untuk swap", "对 swap 同理", "swap के लिए भी यही", "swap에도 동일하게 적용", "swap için de aynı",
     "swap にも同様"),
    ("Не убивать (regex) --avoid", "Не вбивати (regex) --avoid", "Do not kill (regex) --avoid",
     "Ne pas tuer (regex) --avoid", "No matar (regex) --avoid", "Não encerrar (regex) --avoid",
     "Nicht beenden (Regex) --avoid", "Älä tapa (regex) --avoid", "Jangan hentikan (regex) --avoid",
     "不要终止（正则）--avoid", "न बंद करें (regex) --avoid", "종료하지 않음(정규식) --avoid",
     "Sonlandırma (regex) --avoid", "終了させない (regex) --avoid"),
    ("--avoid: нельзя кавычки, обратный слэш, переводы строк и подстановки команд",
     "--avoid: не можна лапки, зворотний слеш, переноси рядків і підстановки команд",
     "--avoid: quotes, backslashes, line breaks and command substitutions are not allowed",
     "--avoid : guillemets, antislash, sauts de ligne et substitutions de commandes interdits",
     "--avoid: no se permiten comillas, barras invertidas, saltos de línea ni sustituciones de comandos",
     "--avoid: não são permitidas aspas, barra invertida, quebras de linha e substituições de comandos",
     "--avoid: Anführungszeichen, Backslash, Zeilenumbrüche und Befehlsersetzungen sind nicht erlaubt",
     "--avoid: lainausmerkit, kenoviiva, rivinvaihdot ja komentokorvaukset eivät ole sallittuja",
     "--avoid: tanda kutip, backslash, baris baru, dan substitusi perintah tidak diizinkan",
     "--avoid：不允许引号、反斜杠、换行和命令替换",
     "--avoid: उद्धरण चिह्न, बैकस्लैश, नई पंक्तियाँ और कमांड प्रतिस्थापन की अनुमति नहीं है",
     "--avoid: 따옴표, 백슬래시, 줄바꿈, 명령 치환은 사용할 수 없습니다",
     "--avoid: tırnak, ters eğik çizgi, satır sonu ve komut yerine koyma kullanılamaz",
     "--avoid: 引用符、バックスラッシュ、改行、コマンド置換は使用できません"),
    ("earlyoom: в аргументах есть двойная кавычка, запись отменена",
     "earlyoom: в аргументах є подвійна лапка, запис скасовано",
     "earlyoom: the arguments contain a double quote, write cancelled",
     "earlyoom : les arguments contiennent un guillemet double, écriture annulée",
     "earlyoom: los argumentos contienen comillas dobles, escritura cancelada",
     "earlyoom: os argumentos contêm aspas duplas, gravação cancelada",
     "earlyoom: Die Argumente enthalten ein doppeltes Anführungszeichen, Schreiben abgebrochen",
     "earlyoom: argumenteissa on lainausmerkki, kirjoitus peruttu",
     "earlyoom: argumen mengandung tanda kutip ganda, penulisan dibatalkan",
     "earlyoom：参数中含有双引号，已取消写入",
     "earlyoom: आर्गुमेंट में दोहरे उद्धरण चिह्न हैं, लिखना रद्द किया गया",
     "earlyoom: 인수에 큰따옴표가 있어 기록을 취소했습니다",
     "earlyoom: bağımsız değişkenlerde çift tırnak var, yazma iptal edildi",
     "earlyoom: 引数に二重引用符が含まれているため、書き込みを中止しました"),
    ("EarlyOOM: применено и перезапущено", "EarlyOOM: застосовано та перезапущено",
     "EarlyOOM: applied and restarted", "EarlyOOM : appliqué et redémarré",
     "EarlyOOM: aplicado y reiniciado", "EarlyOOM: aplicado e reiniciado",
     "EarlyOOM: angewendet und neu gestartet", "EarlyOOM: otettu käyttöön ja käynnistetty uudelleen",
     "EarlyOOM: diterapkan dan dimulai ulang", "EarlyOOM：已应用并重启",
     "EarlyOOM: लागू किया गया और पुनः आरंभ किया गया", "EarlyOOM: 적용 후 다시 시작했습니다",
     "EarlyOOM: uygulandı ve yeniden başlatıldı", "EarlyOOM: 適用して再起動しました"),
 
    # ── GameMode ─────────────────────────────────────────────────────
    ("Оптимизация для игр", "Оптимізація для ігор", "Game optimization", "Optimisation pour les jeux",
     "Optimización para juegos", "Otimização para jogos", "Spieleoptimierung", "Pelioptimointi",
     "Optimasi untuk game", "游戏优化", "गेम के लिए ऑप्टिमाइज़ेशन", "게임 최적화", "Oyun optimizasyonu",
     "ゲーム最適化"),
    ("записываются только изменённые параметры", "записуються лише змінені параметри",
     "only changed parameters are written", "seuls les paramètres modifiés sont écrits",
     "solo se escriben los parámetros modificados", "apenas os parâmetros alterados são gravados",
     "nur geänderte Parameter werden geschrieben", "vain muutetut parametrit kirjoitetaan",
     "hanya parameter yang diubah yang ditulis", "仅写入修改过的参数",
     "केवल बदले गए पैरामीटर लिखे जाते हैं", "변경된 매개변수만 기록됩니다",
     "yalnızca değiştirilen parametreler yazılır", "変更したパラメーターのみ書き込まれます"),
    ("gamemode не установлен (sudo apt install gamemode)", "gamemode не встановлено (sudo apt install gamemode)",
     "gamemode is not installed (sudo apt install gamemode)",
     "gamemode n'est pas installé (sudo apt install gamemode)",
     "gamemode no está instalado (sudo apt install gamemode)",
     "gamemode não está instalado (sudo apt install gamemode)",
     "gamemode ist nicht installiert (sudo apt install gamemode)",
     "gamemodea ei ole asennettu (sudo apt install gamemode)",
     "gamemode belum terpasang (sudo apt install gamemode)", "未安装 gamemode（sudo apt install gamemode）",
     "gamemode इंस्टॉल नहीं है (sudo apt install gamemode)",
     "gamemode가 설치되어 있지 않습니다(sudo apt install gamemode)",
     "gamemode kurulu değil (sudo apt install gamemode)",
     "gamemode がインストールされていません（sudo apt install gamemode）"),
    ("Демон: {}", "Демон: {}", "Daemon: {}", "Démon : {}", "Demonio: {}", "Daemon: {}", "Daemon: {}",
     "Taustaprosessi: {}", "Daemon: {}", "守护进程：{}", "डेमॉन: {}", "데몬: {}", "Daemon: {}", "デーモン: {}"),
    ("статус неизвестен", "статус невідомий", "status unknown", "état inconnu", "estado desconocido",
     "estado desconhecido", "Status unbekannt", "tila tuntematon", "status tidak diketahui", "状态未知",
     "स्थिति अज्ञात", "상태 알 수 없음", "durum bilinmiyor", "状態不明"),
    ("готов (ожидание игры)", "готовий (очікування гри)", "ready (waiting for a game)",
     "prêt (en attente d'un jeu)", "listo (esperando un juego)", "pronto (aguardando um jogo)",
     "bereit (wartet auf ein Spiel)", "valmis (odottaa peliä)", "siap (menunggu game)", "就绪（等待游戏）",
     "तैयार (गेम की प्रतीक्षा)", "준비됨(게임 대기 중)", "hazır (oyun bekleniyor)", "待機中（ゲーム待ち）"),
    ("активен (игра запущена)", "активний (гру запущено)", "active (game running)", "actif (jeu lancé)",
     "activo (juego en ejecución)", "ativo (jogo em execução)", "aktiv (Spiel läuft)",
     "aktiivinen (peli käynnissä)", "aktif (game berjalan)", "活动中（游戏已运行）",
     "सक्रिय (गेम चल रहा है)", "활성(게임 실행 중)", "etkin (oyun çalışıyor)", "動作中（ゲーム実行中）"),
    ("конфиг найден", "конфіг знайдено", "config found", "configuration trouvée", "configuración encontrada",
     "configuração encontrada", "Konfiguration gefunden", "asetukset löytyivät", "konfigurasi ditemukan",
     "已找到配置", "कॉन्फ़िग मिली", "설정 파일 있음", "yapılandırma bulundu", "設定ファイルあり"),
    ("конфиг не создан (по умолчанию)", "конфіг не створено (типові)", "config not created (defaults)",
     "configuration non créée (valeurs par défaut)", "configuración no creada (valores por defecto)",
     "configuração não criada (padrão)", "Konfiguration nicht erstellt (Standardwerte)",
     "asetuksia ei luotu (oletukset)", "konfigurasi belum dibuat (bawaan)", "未创建配置（使用默认值）",
     "कॉन्फ़िग नहीं बनी (डिफ़ॉल्ट)", "설정 파일 없음(기본값)", "yapılandırma oluşturulmadı (varsayılan)",
     "設定ファイル未作成（デフォルト）"),
    ("renice (0 = не менять)", "renice (0 = не змінювати)", "renice (0 = don't change)",
     "renice (0 = ne pas modifier)", "renice (0 = no cambiar)", "renice (0 = não alterar)",
     "renice (0 = nicht ändern)", "renice (0 = ei muutosta)", "renice (0 = jangan ubah)", "renice（0 = 不更改）",
     "renice (0 = बदलें नहीं)", "renice(0 = 변경 안 함)", "renice (0 = değiştirme)", "renice（0 = 変更しない）"),
    ("1–20: применяется как отрицательный nice (10 → −10); больше — выше приоритет",
     "1–20: застосовується як від'ємний nice (10 → −10); більше — вищий пріоритет",
     "1–20: applied as a negative nice value (10 → −10); higher means higher priority",
     "1–20 : appliqué comme valeur nice négative (10 → −10) ; plus grand = priorité plus élevée",
     "1–20: se aplica como nice negativo (10 → −10); mayor valor, mayor prioridad",
     "1–20: aplicado como nice negativo (10 → −10); maior valor, maior prioridade",
     "1–20: wird als negativer Nice-Wert angewendet (10 → −10); höher bedeutet höhere Priorität",
     "1–20: käytetään negatiivisena nice-arvona (10 → −10); suurempi = korkeampi prioriteetti",
     "1–20: diterapkan sebagai nilai nice negatif (10 → −10); makin besar, prioritas makin tinggi",
     "1–20：作为负的 nice 值应用（10 → −10）；数值越大优先级越高",
     "1–20: ऋणात्मक nice मान के रूप में लागू (10 → −10); बड़ा मान = ऊँची प्राथमिकता",
     "1–20: 음수 nice 값으로 적용됩니다(10 → −10). 클수록 우선순위가 높습니다",
     "1–20: negatif nice değeri olarak uygulanır (10 → −10); büyük değer = yüksek öncelik",
     "1–20: 負の nice 値として適用されます（10 → −10）。大きいほど優先度が高くなります"),
    ("CPU governor во время игры", "CPU governor під час гри", "CPU governor during games",
     "Governor CPU pendant les jeux", "Governor de CPU durante los juegos",
     "Governor da CPU durante os jogos", "CPU-Governor während des Spiels",
     "Suorittimen governor pelin aikana", "Governor CPU saat bermain game", "游戏期间的 CPU governor",
     "गेम के दौरान CPU governor", "게임 중 CPU 거버너", "Oyun sırasında CPU governor",
     "ゲーム中の CPU ガバナー"),
    ("GameMode: изменений нет", "GameMode: змін немає", "GameMode: no changes", "GameMode : aucun changement",
     "GameMode: sin cambios", "GameMode: sem alterações", "GameMode: keine Änderungen",
     "GameMode: ei muutoksia", "GameMode: tidak ada perubahan", "GameMode：无更改",
     "GameMode: कोई बदलाव नहीं", "GameMode: 변경 사항 없음", "GameMode: değişiklik yok", "GameMode: 変更なし"),
    ("GameMode: сохранено", "GameMode: збережено", "GameMode: saved", "GameMode : enregistré",
     "GameMode: guardado", "GameMode: salvo", "GameMode: gespeichert", "GameMode: tallennettu",
     "GameMode: tersimpan", "GameMode：已保存", "GameMode: सहेजा गया", "GameMode: 저장됨",
     "GameMode: kaydedildi", "GameMode: 保存しました"),
 
    # ── CPU ──────────────────────────────────────────────────────────
    ("Управление частотой CPU", "Керування частотою CPU", "CPU frequency control",
     "Contrôle de la fréquence du CPU", "Control de la frecuencia de la CPU",
     "Controle da frequência da CPU", "CPU-Frequenzsteuerung", "Suorittimen taajuuden hallinta",
     "Kontrol frekuensi CPU", "CPU 频率控制", "CPU आवृत्ति नियंत्रण", "CPU 주파수 제어",
     "CPU frekans denetimi", "CPU 周波数の制御"),
    ("Запись напрямую в sysfs (cpupower не нужен)", "Запис напряму в sysfs (cpupower не потрібен)",
     "Writes directly to sysfs (cpupower not needed)", "Écriture directe dans sysfs (cpupower inutile)",
     "Escritura directa en sysfs (no hace falta cpupower)",
     "Gravação direta no sysfs (cpupower não é necessário)", "Schreibt direkt in sysfs (cpupower nicht nötig)",
     "Kirjoittaa suoraan sysfs:ään (cpupower ei tarvita)", "Menulis langsung ke sysfs (tidak perlu cpupower)",
     "直接写入 sysfs（无需 cpupower）", "सीधे sysfs में लिखता है (cpupower की आवश्यकता नहीं)",
     "sysfs에 직접 기록(cpupower 불필요)", "Doğrudan sysfs'e yazar (cpupower gerekmez)",
     "sysfs に直接書き込み（cpupower 不要）"),
    ("сохраняется после перезагрузки", "зберігається після перезавантаження", "persists after reboot",
     "conservé après le redémarrage", "se conserva tras reiniciar", "mantido após reiniciar",
     "bleibt nach dem Neustart erhalten", "säilyy uudelleenkäynnistyksen jälkeen",
     "tetap berlaku setelah reboot", "重启后保留", "रीबूट के बाद भी बना रहता है",
     "재부팅 후에도 유지됨", "yeniden başlatmadan sonra korunur", "再起動後も保持"),
    ("Губернатор частоты", "Губернатор частоти", "Frequency governor", "Gouverneur de fréquence",
     "Gobernador de frecuencia", "Governador de frequência", "Frequenz-Governor", "Taajuusgovernor",
     "Governor frekuensi", "频率调节器", "आवृत्ति गवर्नर", "주파수 거버너", "Frekans governor'ı",
     "周波数ガバナー"),
    ("сейчас: {}", "зараз: {}", "now: {}", "actuellement : {}", "ahora: {}", "agora: {}", "aktuell: {}",
     "nyt: {}", "saat ini: {}", "当前：{}", "अभी: {}", "현재: {}", "şu an: {}", "現在: {}"),
    ("Мин. частота (МГц)", "Мін. частота (МГц)", "Min. frequency (MHz)", "Fréquence min. (MHz)",
     "Frecuencia mín. (MHz)", "Frequência mín. (MHz)", "Min. Frequenz (MHz)", "Min. taajuus (MHz)",
     "Frekuensi min. (MHz)", "最低频率 (MHz)", "न्यूनतम आवृत्ति (MHz)", "최소 주파수(MHz)",
     "Min. frekans (MHz)", "最小周波数 (MHz)"),
    ("Макс. частота (МГц)", "Макс. частота (МГц)", "Max. frequency (MHz)", "Fréquence max. (MHz)",
     "Frecuencia máx. (MHz)", "Frequência máx. (MHz)", "Max. Frequenz (MHz)", "Maks. taajuus (MHz)",
     "Frekuensi maks. (MHz)", "最高频率 (MHz)", "अधिकतम आवृत्ति (MHz)", "최대 주파수(MHz)",
     "Maks. frekans (MHz)", "最大周波数 (MHz)"),
    ("{} МГц", "{} МГц", "{} MHz", "{} MHz", "{} MHz", "{} MHz", "{} MHz", "{} MHz", "{} MHz", "{} MHz",
     "{} MHz", "{} MHz", "{} MHz", "{} MHz"),
    ("сейчас: {} МГц", "зараз: {} МГц", "now: {} MHz", "actuellement : {} MHz", "ahora: {} MHz",
     "agora: {} MHz", "aktuell: {} MHz", "nyt: {} MHz", "saat ini: {} MHz", "当前：{} MHz", "अभी: {} MHz",
     "현재: {} MHz", "şu an: {} MHz", "現在: {} MHz"),
    ("допустимо {} (для каждого ядра — по его пределам)", "допустимо {} (для кожного ядра — за його межами)",
     "allowed {} (per core, within its own limits)", "autorisé {} (pour chaque cœur, selon ses limites)",
     "permitido {} (por núcleo, según sus límites)", "permitido {} (para cada núcleo, dentro de seus limites)",
     "zulässig {} (pro Kern innerhalb seiner Grenzen)", "sallittu {} (kullekin ytimelle sen rajojen mukaan)",
     "diizinkan {} (per inti, sesuai batasnya)", "允许范围 {}（每个核心按其自身上下限）",
     "अनुमत {} (प्रत्येक कोर के लिए उसकी सीमाओं के अनुसार)", "허용 범위 {}(코어별로 해당 한계 적용)",
     "izin verilen {} (her çekirdek için kendi sınırlarına göre)",
     "許容範囲 {}（コアごとにそれぞれの上限・下限）"),
    ("cpufreq недоступен (виртуалка или драйвер без cpufreq)",
     "cpufreq недоступний (віртуалка або драйвер без cpufreq)",
     "cpufreq is unavailable (virtual machine or a driver without cpufreq)",
     "cpufreq indisponible (machine virtuelle ou pilote sans cpufreq)",
     "cpufreq no disponible (máquina virtual o controlador sin cpufreq)",
     "cpufreq indisponível (máquina virtual ou driver sem cpufreq)",
     "cpufreq nicht verfügbar (virtuelle Maschine oder Treiber ohne cpufreq)",
     "cpufreq ei ole käytettävissä (virtuaalikone tai ajuri ilman cpufreqia)",
     "cpufreq tidak tersedia (mesin virtual atau driver tanpa cpufreq)",
     "cpufreq 不可用（虚拟机或驱动不支持 cpufreq）",
     "cpufreq उपलब्ध नहीं (वर्चुअल मशीन या बिना cpufreq वाला ड्राइवर)",
     "cpufreq를 사용할 수 없음(가상 머신이거나 cpufreq 없는 드라이버)",
     "cpufreq kullanılamıyor (sanal makine veya cpufreq'siz sürücü)",
     "cpufreq は利用できません（仮想マシン、または cpufreq 非対応ドライバー）"),
    ("разные: {}", "різні: {}", "different: {}", "différents : {}", "distintos: {}", "diferentes: {}",
     "verschieden: {}", "eri arvoja: {}", "berbeda: {}", "不一致：{}", "अलग-अलग: {}", "서로 다름: {}",
     "farklı: {}", "異なる: {}"),
    ("governor: {}", "governor: {}", "governor: {}", "governor : {}", "governor: {}", "governor: {}",
     "Governor: {}", "governor: {}", "governor: {}", "governor：{}", "governor: {}", "거버너: {}",
     "governor: {}", "ガバナー: {}"),
    ("сейчас до {} MHz", "зараз до {} MHz", "now up to {} MHz", "actuellement jusqu'à {} MHz",
     "ahora hasta {} MHz", "agora até {} MHz", "aktuell bis zu {} MHz", "nyt enintään {} MHz",
     "saat ini hingga {} MHz", "当前最高 {} MHz", "अभी अधिकतम {} MHz", "현재 최대 {} MHz",
     "şu an en fazla {} MHz", "現在 最大 {} MHz"),
    ("политика PixelTweak включена", "політика PixelTweak увімкнена", "PixelTweak policy enabled",
     "politique PixelTweak activée", "política de PixelTweak activada", "política do PixelTweak ativada",
     "PixelTweak-Richtlinie aktiv", "PixelTweak-käytäntö käytössä", "kebijakan PixelTweak aktif",
     "PixelTweak 策略已启用", "PixelTweak नीति सक्षम", "PixelTweak 정책 사용 중", "PixelTweak ilkesi etkin",
     "PixelTweak ポリシー有効"),
    ("Применить к CPU", "Застосувати до CPU", "Apply to CPU", "Appliquer au CPU", "Aplicar a la CPU",
     "Aplicar à CPU", "Auf CPU anwenden", "Käytä suorittimeen", "Terapkan ke CPU", "应用到 CPU",
     "CPU पर लागू करें", "CPU에 적용", "CPU'ya uygula", "CPU に適用"),
    ("Сбросить к исходным и удалить сервис", "Скинути до початкових і видалити сервіс",
     "Reset to original and remove the service", "Revenir aux valeurs d'origine et supprimer le service",
     "Restablecer a los originales y eliminar el servicio",
     "Redefinir para os originais e remover o serviço",
     "Auf Ursprungswerte zurücksetzen und Dienst entfernen", "Palauta alkuperäiset ja poista palvelu",
     "Setel ulang ke semula dan hapus layanan", "恢复原始值并删除服务",
     "मूल पर रीसेट करें और सेवा हटाएँ", "원래대로 초기화하고 서비스 삭제",
     "Orijinale sıfırla ve hizmeti kaldır", "元に戻してサービスを削除"),
    ("↩ Сбросить", "↩ Скинути", "↩ Reset", "↩ Réinitialiser", "↩ Restablecer", "↩ Redefinir",
     "↩ Zurücksetzen", "↩ Nollaa", "↩ Setel ulang", "↩ 重置", "↩ रीसेट", "↩ 초기화", "↩ Sıfırla", "↩ リセット"),
    ("CPU: cpufreq недоступен в этой системе", "CPU: cpufreq недоступний у цій системі",
     "CPU: cpufreq is unavailable on this system", "CPU : cpufreq indisponible sur ce système",
     "CPU: cpufreq no está disponible en este sistema", "CPU: cpufreq indisponível neste sistema",
     "CPU: cpufreq ist auf diesem System nicht verfügbar",
     "CPU: cpufreq ei ole käytettävissä tässä järjestelmässä",
     "CPU: cpufreq tidak tersedia di sistem ini", "CPU：此系统上 cpufreq 不可用",
     "CPU: इस सिस्टम पर cpufreq उपलब्ध नहीं है", "CPU: 이 시스템에서는 cpufreq를 사용할 수 없습니다",
     "CPU: bu sistemde cpufreq kullanılamıyor", "CPU: このシステムでは cpufreq を利用できません"),
    ("CPU: минимум должен быть меньше максимума", "CPU: мінімум має бути меншим за максимум",
     "CPU: the minimum must be lower than the maximum", "CPU : le minimum doit être inférieur au maximum",
     "CPU: el mínimo debe ser menor que el máximo", "CPU: o mínimo deve ser menor que o máximo",
     "CPU: Das Minimum muss kleiner als das Maximum sein", "CPU: minimin on oltava pienempi kuin maksimi",
     "CPU: minimum harus lebih kecil dari maksimum", "CPU：最小值必须小于最大值",
     "CPU: न्यूनतम, अधिकतम से कम होना चाहिए", "CPU: 최소값은 최대값보다 작아야 합니다",
     "CPU: minimum, maksimumdan küçük olmalı", "CPU: 最小値は最大値より小さくしてください"),
    ("CPU: странное имя governor'а", "CPU: дивна назва governor'а", "CPU: unusual governor name",
     "CPU : nom de governor inhabituel", "CPU: nombre de governor extraño", "CPU: nome de governor estranho",
     "CPU: ungewöhnlicher Governor-Name", "CPU: outo governorin nimi", "CPU: nama governor tidak lazim",
     "CPU：governor 名称异常", "CPU: governor का नाम असामान्य है", "CPU: governor 이름이 이상합니다",
     "CPU: tuhaf governor adı", "CPU: governor 名が不正です"),
    ("CPU: {}, {}–{} МГц (сохранено и после перезагрузки)",
     "CPU: {}, {}–{} МГц (збережено і після перезавантаження)",
     "CPU: {}, {}–{} MHz (saved, persists after reboot)",
     "CPU : {}, {}–{} MHz (enregistré, conservé après redémarrage)",
     "CPU: {}, {}–{} MHz (guardado, se conserva tras reiniciar)",
     "CPU: {}, {}–{} MHz (salvo, mantido após reiniciar)",
     "CPU: {}, {}–{} MHz (gespeichert, bleibt nach Neustart erhalten)",
     "CPU: {}, {}–{} MHz (tallennettu, säilyy uudelleenkäynnistyksessä)",
     "CPU: {}, {}–{} MHz (tersimpan, tetap berlaku setelah reboot)",
     "CPU：{}，{}–{} MHz（已保存，重启后仍有效）",
     "CPU: {}, {}–{} MHz (सहेजा गया, रीबूट के बाद भी रहेगा)",
     "CPU: {}, {}–{} MHz(저장됨, 재부팅 후에도 유지)",
     "CPU: {}, {}–{} MHz (kaydedildi, yeniden başlatmadan sonra da geçerli)",
     "CPU: {}、{}–{} MHz（保存済み・再起動後も有効）"),
    ("CPU: сброшено, сервис автозагрузки удалён", "CPU: скинуто, сервіс автозапуску видалено",
     "CPU: reset, autostart service removed", "CPU : réinitialisé, service de démarrage automatique supprimé",
     "CPU: restablecido, servicio de inicio automático eliminado",
     "CPU: redefinido, serviço de inicialização automática removido",
     "CPU: zurückgesetzt, Autostart-Dienst entfernt",
     "CPU: nollattu, automaattikäynnistyspalvelu poistettu",
     "CPU: disetel ulang, layanan mulai otomatis dihapus", "CPU：已重置，自启动服务已删除",
     "CPU: रीसेट किया गया, ऑटोस्टार्ट सेवा हटाई गई", "CPU: 초기화됨, 자동 시작 서비스 삭제됨",
     "CPU: sıfırlandı, otomatik başlatma hizmeti kaldırıldı",
     "CPU: リセットしました。自動起動サービスを削除しました"),
    ("Сбросить настройки CPU?", "Скинути налаштування CPU?", "Reset CPU settings?",
     "Réinitialiser les réglages du CPU ?", "¿Restablecer los ajustes de la CPU?",
     "Redefinir as configurações da CPU?", "CPU-Einstellungen zurücksetzen?",
     "Nollataanko suorittimen asetukset?", "Setel ulang pengaturan CPU?", "要重置 CPU 设置吗？",
     "CPU सेटिंग्स रीसेट करें?", "CPU 설정을 초기화할까요?", "CPU ayarları sıfırlansın mı?",
     "CPU 設定をリセットしますか？"),
    ("Governor и пределы частоты вернутся к значениям, которые были до первого применения (если исходные не сохранены — к аппаратным пределам и стандартному governor'у).",
     "Governor і межі частоти повернуться до значень, що були до першого застосування (якщо початкові не збережено — до апаратних меж і стандартного governor'а).",
     "The governor and frequency limits will return to the values from before the first apply (if the originals weren't saved — to hardware limits and the default governor).",
     "Le governor et les limites de fréquence reviendront aux valeurs d'avant la première application (si les originales ne sont pas enregistrées : aux limites matérielles et au governor par défaut).",
     "El governor y los límites de frecuencia volverán a los valores previos a la primera aplicación (si no se guardaron los originales: a los límites de hardware y al governor estándar).",
     "O governor e os limites de frequência voltarão aos valores anteriores à primeira aplicação (se os originais não foram salvos: aos limites de hardware e ao governor padrão).",
     "Governor und Frequenzgrenzen kehren zu den Werten vor der ersten Anwendung zurück (sind die ursprünglichen nicht gespeichert: zu den Hardwaregrenzen und dem Standard-Governor).",
     "Governor ja taajuusrajat palaavat arvoihin ennen ensimmäistä käyttöönottoa (jos alkuperäisiä ei ole tallennettu: laitteiston rajoihin ja oletusgovernoriin).",
     "Governor dan batas frekuensi akan kembali ke nilai sebelum penerapan pertama (jika nilai asli tidak tersimpan — ke batas perangkat keras dan governor standar).",
     "Governor 和频率上下限将恢复为首次应用前的值（若未保存原始值，则恢复为硬件上下限和默认 governor）。",
     "Governor और आवृत्ति सीमाएँ पहली बार लागू करने से पहले के मानों पर लौट जाएँगी (यदि मूल मान सहेजे नहीं गए हैं — तो हार्डवेयर सीमाओं और मानक governor पर)।",
     "거버너와 주파수 한계는 처음 적용하기 전의 값으로 돌아갑니다(원래 값이 저장되어 있지 않으면 하드웨어 한계와 기본 거버너로 복원).",
     "Governor ve frekans sınırları ilk uygulamadan önceki değerlere döner (orijinal değerler kayıtlı değilse donanım sınırlarına ve varsayılan governor'a).",
     "ガバナーと周波数の上限・下限は、最初に適用する前の値に戻ります（元の値が保存されていない場合は、ハードウェアの上限・下限と標準ガバナーに戻ります）。"),
    ("Сервис автозагрузки будет удалён.", "Сервіс автозапуску буде видалено.",
     "The autostart service will be removed.", "Le service de démarrage automatique sera supprimé.",
     "Se eliminará el servicio de inicio automático.", "O serviço de inicialização automática será removido.",
     "Der Autostart-Dienst wird entfernt.", "Automaattikäynnistyspalvelu poistetaan.",
     "Layanan mulai otomatis akan dihapus.", "自启动服务将被删除。", "ऑटोस्टार्ट सेवा हटा दी जाएगी।",
     "자동 시작 서비스가 삭제됩니다.", "Otomatik başlatma hizmeti kaldırılacak.",
     "自動起動サービスは削除されます。"),
    ("Сбросить", "Скинути", "Reset", "Réinitialiser", "Restablecer", "Redefinir", "Zurücksetzen", "Nollaa",
     "Setel ulang", "重置", "रीसेट", "초기화", "Sıfırla", "リセット"),
    ("активен: может перезаписывать governor (наш сервис запускается после него, но смена профиля в GNOME снова всё перетрёт)",
     "активний: може перезаписувати governor (наш сервіс запускається після нього, але зміна профілю в GNOME знову все перезапише)",
     "active: may overwrite the governor (our service starts after it, but switching the profile in GNOME will override everything again)",
     "actif : peut écraser le governor (notre service démarre après lui, mais un changement de profil dans GNOME écrasera tout de nouveau)",
     "activo: puede sobrescribir el governor (nuestro servicio se inicia después, pero cambiar el perfil en GNOME lo sobrescribirá de nuevo)",
     "ativo: pode sobrescrever o governor (nosso serviço inicia depois dele, mas trocar o perfil no GNOME substituirá tudo novamente)",
     "aktiv: kann den Governor überschreiben (unser Dienst startet danach, aber ein Profilwechsel in GNOME überschreibt wieder alles)",
     "aktiivinen: voi ylikirjoittaa governorin (palvelumme käynnistyy sen jälkeen, mutta profiilin vaihto GNOMEssa ylikirjoittaa kaiken uudelleen)",
     "aktif: dapat menimpa governor (layanan kami berjalan setelahnya, tetapi mengganti profil di GNOME akan menimpa semuanya lagi)",
     "已启用：可能覆盖 governor（我们的服务在其之后启动，但在 GNOME 中切换配置文件会再次覆盖所有设置）",
     "सक्रिय: governor को अधिलिखित कर सकता है (हमारी सेवा उसके बाद शुरू होती है, लेकिन GNOME में प्रोफ़ाइल बदलने पर सब कुछ फिर बदल जाएगा)",
     "활성: 거버너를 덮어쓸 수 있음(우리 서비스는 그 뒤에 시작되지만 GNOME에서 프로필을 바꾸면 다시 모두 덮어씀)",
     "etkin: governor'ı ezebilir (hizmetimiz ondan sonra başlar, ancak GNOME'da profil değiştirmek her şeyi yine ezer)",
     "有効: governor を上書きする場合があります（このサービスはその後に起動しますが、GNOME でプロファイルを切り替えると再び上書きされます）"),
    ("замаскирован (mask): GNOME не сможет запустить службу по D-Bus",
     "замасковано (mask): GNOME не зможе запустити службу через D-Bus",
     "masked: GNOME will not be able to start the service via D-Bus",
     "masqué (mask) : GNOME ne pourra pas démarrer le service via D-Bus",
     "enmascarado (mask): GNOME no podrá iniciar el servicio por D-Bus",
     "mascarado (mask): o GNOME não poderá iniciar o serviço via D-Bus",
     "maskiert (mask): GNOME kann den Dienst nicht per D-Bus starten",
     "peitetty (mask): GNOME ei voi käynnistää palvelua D-Busin kautta",
     "dimasker (mask): GNOME tidak dapat memulai layanan lewat D-Bus",
     "已屏蔽（mask）：GNOME 无法通过 D-Bus 启动该服务",
     "मास्क किया गया (mask): GNOME D-Bus से सेवा शुरू नहीं कर पाएगा",
     "마스크됨(mask): GNOME이 D-Bus로 서비스를 시작할 수 없음",
     "maskelendi (mask): GNOME hizmeti D-Bus ile başlatamaz",
     "マスク済み（mask）: GNOME は D-Bus 経由でサービスを起動できません"),
    ("остановлен, но не замаскирован (GNOME может запустить по D-Bus)",
     "зупинений, але не замаскований (GNOME може запустити через D-Bus)",
     "stopped, but not masked (GNOME can start it via D-Bus)",
     "arrêté, mais non masqué (GNOME peut le démarrer via D-Bus)",
     "detenido, pero no enmascarado (GNOME puede iniciarlo por D-Bus)",
     "parado, mas não mascarado (o GNOME pode iniciá-lo via D-Bus)",
     "gestoppt, aber nicht maskiert (GNOME kann ihn per D-Bus starten)",
     "pysäytetty, mutta ei peitetty (GNOME voi käynnistää sen D-Busin kautta)",
     "dihentikan, tetapi tidak dimasker (GNOME dapat memulainya lewat D-Bus)",
     "已停止，但未屏蔽（GNOME 可通过 D-Bus 启动）",
     "रुका हुआ, पर मास्क नहीं किया गया (GNOME D-Bus से शुरू कर सकता है)",
     "중지됨, 하지만 마스크되지 않음(GNOME이 D-Bus로 시작할 수 있음)",
     "durduruldu ancak maskelenmedi (GNOME D-Bus ile başlatabilir)",
     "停止中ですが、マスクされていません（GNOME が D-Bus 経由で起動できます）"),
    ("Отключить", "Вимкнути", "Disable", "Désactiver", "Desactivar", "Desativar", "Deaktivieren",
     "Poista käytöstä", "Nonaktifkan", "禁用", "बंद करें", "끄기", "Devre dışı bırak", "無効にする"),
    ("Включить", "Увімкнути", "Enable", "Activer", "Activar", "Ativar", "Aktivieren", "Ota käyttöön",
     "Aktifkan", "启用", "चालू करें", "켜기", "Etkinleştir", "有効にする"),
    ("Отключить и замаскировать power-profiles-daemon?", "Вимкнути та замаскувати power-profiles-daemon?",
     "Disable and mask power-profiles-daemon?", "Désactiver et masquer power-profiles-daemon ?",
     "¿Desactivar y enmascarar power-profiles-daemon?", "Desativar e mascarar o power-profiles-daemon?",
     "power-profiles-daemon deaktivieren und maskieren?",
     "Poistetaanko power-profiles-daemon käytöstä ja peitetäänkö se?",
     "Nonaktifkan dan masker power-profiles-daemon?", "要禁用并屏蔽 power-profiles-daemon 吗？",
     "power-profiles-daemon बंद करके मास्क करें?", "power-profiles-daemon을 끄고 마스크할까요?",
     "power-profiles-daemon devre dışı bırakılıp maskelensin mi?",
     "power-profiles-daemon を無効化してマスクしますか？"),
    ("Служба будет остановлена и замаскирована (systemctl mask), чтобы GNOME не мог перезапустить её через D-Bus и сбросить governor.",
     "Службу буде зупинено та замасковано (systemctl mask), щоб GNOME не міг перезапустити її через D-Bus і скинути governor.",
     "The service will be stopped and masked (systemctl mask) so that GNOME cannot restart it via D-Bus and reset the governor.",
     "Le service sera arrêté et masqué (systemctl mask) afin que GNOME ne puisse pas le relancer via D-Bus et réinitialiser le governor.",
     "El servicio se detendrá y se enmascarará (systemctl mask) para que GNOME no pueda reiniciarlo por D-Bus y restablecer el governor.",
     "O serviço será parado e mascarado (systemctl mask) para que o GNOME não possa reiniciá-lo via D-Bus e redefinir o governor.",
     "Der Dienst wird gestoppt und maskiert (systemctl mask), damit GNOME ihn nicht per D-Bus neu starten und den Governor zurücksetzen kann.",
     "Palvelu pysäytetään ja peitetään (systemctl mask), jotta GNOME ei voi käynnistää sitä uudelleen D-Busin kautta ja nollata governoria.",
     "Layanan akan dihentikan dan dimasker (systemctl mask) agar GNOME tidak dapat memulainya ulang lewat D-Bus dan mengatur ulang governor.",
     "该服务将被停止并屏蔽（systemctl mask），以防 GNOME 通过 D-Bus 重新启动它并重置 governor。",
     "सेवा रोकी जाएगी और मास्क की जाएगी (systemctl mask), ताकि GNOME उसे D-Bus से दोबारा शुरू करके governor रीसेट न कर सके।",
     "서비스를 중지하고 마스크합니다(systemctl mask). GNOME이 D-Bus로 다시 시작해 거버너를 초기화하는 것을 막기 위해서입니다.",
     "Hizmet durdurulup maskelenecek (systemctl mask); böylece GNOME onu D-Bus ile yeniden başlatıp governor'ı sıfırlayamaz.",
     "GNOME が D-Bus 経由でサービスを再起動してガバナーをリセットしないよう、サービスを停止してマスクします（systemctl mask）。"),
    ("Переключатель профилей питания в настройках GNOME перестанет работать.",
     "Перемикач профілів живлення в налаштуваннях GNOME перестане працювати.",
     "The power profile switcher in GNOME settings will stop working.",
     "Le sélecteur de profils d'alimentation dans les paramètres GNOME cessera de fonctionner.",
     "El selector de perfiles de energía en los ajustes de GNOME dejará de funcionar.",
     "O seletor de perfis de energia nas configurações do GNOME deixará de funcionar.",
     "Der Energieprofil-Umschalter in den GNOME-Einstellungen funktioniert dann nicht mehr.",
     "GNOMEn asetusten virtaprofiilin vaihtaja lakkaa toimimasta.",
     "Pengalih profil daya di pengaturan GNOME tidak akan berfungsi lagi.",
     "GNOME 设置中的电源模式切换将停止工作。",
     "GNOME सेटिंग्स में पावर प्रोफ़ाइल स्विचर काम करना बंद कर देगा।",
     "GNOME 설정의 전원 프로필 전환기가 작동하지 않게 됩니다.",
     "GNOME ayarlarındaki güç profili anahtarı çalışmayı bırakacak.",
     "GNOME 設定の電源プロファイル切り替えは動作しなくなります。"),
    ("Включить обратно можно этой же кнопкой.", "Увімкнути назад можна цією ж кнопкою.",
     "You can turn it back on with the same button.", "Vous pouvez le réactiver avec ce même bouton.",
     "Puede volver a activarlo con este mismo botón.", "Você pode ativá-lo novamente com o mesmo botão.",
     "Mit derselben Schaltfläche lässt er sich wieder einschalten.",
     "Voit ottaa sen takaisin käyttöön samalla painikkeella.",
     "Anda dapat mengaktifkannya kembali dengan tombol yang sama.", "可用同一个按钮重新启用。",
     "इसी बटन से इसे वापस चालू किया जा सकता है।", "같은 버튼으로 다시 켤 수 있습니다.",
     "Aynı düğmeyle yeniden etkinleştirebilirsiniz.", "同じボタンで再び有効にできます。"),
    ("power-profiles-daemon отключён и замаскирован (mask)",
     "power-profiles-daemon вимкнено та замасковано (mask)", "power-profiles-daemon disabled and masked",
     "power-profiles-daemon désactivé et masqué (mask)", "power-profiles-daemon desactivado y enmascarado (mask)",
     "power-profiles-daemon desativado e mascarado (mask)", "power-profiles-daemon deaktiviert und maskiert (mask)",
     "power-profiles-daemon poistettu käytöstä ja peitetty (mask)",
     "power-profiles-daemon dinonaktifkan dan dimasker (mask)", "power-profiles-daemon 已禁用并屏蔽 (mask)",
     "power-profiles-daemon बंद और मास्क किया गया (mask)", "power-profiles-daemon을 끄고 마스크했습니다(mask)",
     "power-profiles-daemon devre dışı bırakıldı ve maskelendi (mask)",
     "power-profiles-daemon を無効化しマスクしました (mask)"),
    ("power-profiles-daemon размаскирован и включён", "power-profiles-daemon розмасковано та ввімкнено",
     "power-profiles-daemon unmasked and enabled", "power-profiles-daemon démasqué et activé",
     "power-profiles-daemon desenmascarado y activado", "power-profiles-daemon desmascarado e ativado",
     "power-profiles-daemon entmaskiert und aktiviert", "power-profiles-daemon palautettu ja otettu käyttöön",
     "power-profiles-daemon di-unmask dan diaktifkan", "power-profiles-daemon 已取消屏蔽并启用",
     "power-profiles-daemon अनमास्क और चालू किया गया", "power-profiles-daemon의 마스크를 해제하고 켰습니다",
     "power-profiles-daemon maskesi kaldırıldı ve etkinleştirildi",
     "power-profiles-daemon のマスクを解除して有効にしました"),
 
    # ── Cache ────────────────────────────────────────────────────────
    ("Очистка кэша", "Очищення кешу", "Cache cleaning", "Nettoyage du cache", "Limpieza de caché",
     "Limpeza de cache", "Cache-Bereinigung", "Välimuistin tyhjennys", "Pembersihan cache", "清理缓存",
     "कैश साफ़ करना", "캐시 정리", "Önbellek temizliği", "キャッシュのクリーンアップ"),
    ("Скрипт: {}", "Скрипт: {}", "Script: {}", "Script : {}", "Script: {}", "Script: {}", "Skript: {}",
     "Komentosarja: {}", "Skrip: {}", "脚本：{}", "स्क्रिप्ट: {}", "스크립트: {}", "Betik: {}", "スクリプト: {}"),
    ("сброс кэша обычно не ускоряет систему", "скидання кешу зазвичай не прискорює систему",
     "dropping the cache usually doesn't speed up the system",
     "vider le cache n'accélère généralement pas le système",
     "vaciar la caché normalmente no acelera el sistema",
     "limpar o cache normalmente não acelera o sistema",
     "das Leeren des Caches beschleunigt das System meist nicht",
     "välimuistin tyhjennys ei yleensä nopeuta järjestelmää",
     "mengosongkan cache biasanya tidak mempercepat sistem", "清空缓存通常不会加快系统",
     "कैश साफ़ करने से आमतौर पर सिस्टम तेज़ नहीं होता", "캐시를 비운다고 보통 시스템이 빨라지지는 않습니다",
     "önbelleği boşaltmak genellikle sistemi hızlandırmaz", "キャッシュを破棄しても通常は高速化しません"),
    ("Включить таймер", "Увімкнути таймер", "Enable timer", "Activer la minuterie",
     "Activar el temporizador", "Ativar o temporizador", "Timer aktivieren", "Ota ajastin käyttöön",
     "Aktifkan timer", "启用定时器", "टाइमर चालू करें", "타이머 켜기", "Zamanlayıcıyı etkinleştir",
     "タイマーを有効にする"),
    ("активен", "активний", "active", "actif", "activo", "ativo", "aktiv", "aktiivinen", "aktif", "已启用",
     "सक्रिय", "활성", "etkin", "有効"),
    ("выключен", "вимкнено", "off", "désactivé", "desactivado", "desativado", "aus", "pois päältä",
     "nonaktif", "已关闭", "बंद", "꺼짐", "kapalı", "無効"),
    ("Интервал", "Інтервал", "Interval", "Intervalle", "Intervalo", "Intervalo", "Intervall", "Aikaväli",
     "Interval", "间隔", "अंतराल", "간격", "Aralık", "間隔"),
    ("Каждые 30 минут", "Кожні 30 хвилин", "Every 30 minutes", "Toutes les 30 minutes", "Cada 30 minutos",
     "A cada 30 minutos", "Alle 30 Minuten", "Joka 30. minuutti", "Setiap 30 menit", "每 30 分钟", "हर 30 मिनट",
     "30분마다", "Her 30 dakikada", "30分ごと"),
    ("Каждый час", "Щогодини", "Every hour", "Toutes les heures", "Cada hora", "A cada hora", "Jede Stunde",
     "Joka tunti", "Setiap jam", "每小时", "हर घंटे", "매시간", "Her saat", "1時間ごと"),
    ("Каждые 3 часа", "Кожні 3 години", "Every 3 hours", "Toutes les 3 heures", "Cada 3 horas",
     "A cada 3 horas", "Alle 3 Stunden", "Joka 3. tunti", "Setiap 3 jam", "每 3 小时", "हर 3 घंटे",
     "3시간마다", "Her 3 saatte", "3時間ごと"),
    ("Каждые 6 часов", "Кожні 6 годин", "Every 6 hours", "Toutes les 6 heures", "Cada 6 horas",
     "A cada 6 horas", "Alle 6 Stunden", "Joka 6. tunti", "Setiap 6 jam", "每 6 小时", "हर 6 घंटे",
     "6시간마다", "Her 6 saatte", "6時間ごと"),
    ("Каждые 12 часов", "Кожні 12 годин", "Every 12 hours", "Toutes les 12 heures", "Cada 12 horas",
     "A cada 12 horas", "Alle 12 Stunden", "Joka 12. tunti", "Setiap 12 jam", "每 12 小时", "हर 12 घंटे",
     "12시간마다", "Her 12 saatte", "12時間ごと"),
    ("Раз в сутки", "Раз на добу", "Once a day", "Une fois par jour", "Una vez al día", "Uma vez por dia",
     "Einmal täglich", "Kerran päivässä", "Sekali sehari", "每天一次", "दिन में एक बार", "하루에 한 번",
     "Günde bir kez", "1日1回"),
    ("Сохранить настройки таймера", "Зберегти налаштування таймера", "Save timer settings",
     "Enregistrer les réglages de la minuterie", "Guardar los ajustes del temporizador",
     "Salvar as configurações do temporizador", "Timer-Einstellungen speichern",
     "Tallenna ajastimen asetukset", "Simpan pengaturan timer", "保存定时器设置",
     "टाइमर सेटिंग्स सहेजें", "타이머 설정 저장", "Zamanlayıcı ayarlarını kaydet", "タイマー設定を保存"),
    ("Очистить кэш сейчас", "Очистити кеш зараз", "Clean the cache now", "Vider le cache maintenant",
     "Limpiar la caché ahora", "Limpar o cache agora", "Cache jetzt leeren", "Tyhjennä välimuisti nyt",
     "Bersihkan cache sekarang", "立即清理缓存", "अभी कैश साफ़ करें", "지금 캐시 정리",
     "Önbelleği şimdi temizle", "今すぐキャッシュをクリア"),
    ("Очистить", "Очистити", "Clean", "Vider", "Limpiar", "Limpar", "Leeren", "Tyhjennä", "Bersihkan", "清理",
     "साफ़ करें", "정리", "Temizle", "クリア"),
    ("Удалить таймер и сервис", "Видалити таймер і сервіс", "Remove timer and service",
     "Supprimer la minuterie et le service", "Eliminar el temporizador y el servicio",
     "Remover o temporizador e o serviço", "Timer und Dienst entfernen", "Poista ajastin ja palvelu",
     "Hapus timer dan layanan", "删除定时器和服务", "टाइमर और सेवा हटाएँ", "타이머와 서비스 삭제",
     "Zamanlayıcıyı ve hizmeti kaldır", "タイマーとサービスを削除"),
    ("✖ Удалить", "✖ Видалити", "✖ Delete", "✖ Supprimer", "✖ Eliminar", "✖ Excluir", "✖ Löschen",
     "✖ Poista", "✖ Hapus", "✖ 删除", "✖ हटाएँ", "✖ 삭제", "✖ Sil", "✖ 削除"),
    ("Таймер ещё не создан", "Таймер ще не створено", "The timer hasn't been created yet",
     "La minuterie n'a pas encore été créée", "El temporizador aún no se ha creado",
     "O temporizador ainda não foi criado", "Der Timer wurde noch nicht erstellt",
     "Ajastinta ei ole vielä luotu", "Timer belum dibuat", "定时器尚未创建", "टाइमर अभी बनाया नहीं गया",
     "타이머가 아직 생성되지 않았습니다", "Zamanlayıcı henüz oluşturulmadı", "タイマーはまだ作成されていません"),
    ("Таймер неактивен", "Таймер неактивний", "The timer is inactive", "La minuterie est inactive",
     "El temporizador está inactivo", "O temporizador está inativo", "Der Timer ist inaktiv",
     "Ajastin ei ole aktiivinen", "Timer tidak aktif", "定时器未启用", "टाइमर निष्क्रिय है",
     "타이머가 비활성 상태입니다", "Zamanlayıcı etkin değil", "タイマーは無効です"),
    ("Активен", "Активний", "Active", "Actif", "Activo", "Ativo", "Aktiv", "Aktiivinen", "Aktif", "已启用",
     "सक्रिय", "활성", "Etkin", "有効"),
    ("следующий запуск: {}", "наступний запуск: {}", "next run: {}", "prochaine exécution : {}",
     "próxima ejecución: {}", "próxima execução: {}", "nächster Lauf: {}", "seuraava ajo: {}",
     "eksekusi berikutnya: {}", "下次运行：{}", "अगला रन: {}", "다음 실행: {}", "sonraki çalışma: {}",
     "次回実行: {}"),
    ("время следующего запуска неизвестно", "час наступного запуску невідомий", "next run time unknown",
     "heure de la prochaine exécution inconnue", "hora de la próxima ejecución desconocida",
     "horário da próxima execução desconhecido", "Zeitpunkt des nächsten Laufs unbekannt",
     "seuraavan ajon aikaa ei tiedetä", "waktu eksekusi berikutnya tidak diketahui", "下次运行时间未知",
     "अगले रन का समय अज्ञात", "다음 실행 시간을 알 수 없음", "sonraki çalışma zamanı bilinmiyor",
     "次回実行時刻は不明"),
    ("Таймер включён ({})", "Таймер увімкнено ({})", "Timer enabled ({})", "Minuterie activée ({})",
     "Temporizador activado ({})", "Temporizador ativado ({})", "Timer aktiviert ({})",
     "Ajastin käytössä ({})", "Timer diaktifkan ({})", "定时器已启用（{}）", "टाइमर चालू ({})",
     "타이머 켜짐({})", "Zamanlayıcı etkinleştirildi ({})", "タイマーを有効にしました（{}）"),
    ("Таймер выключен", "Таймер вимкнено", "Timer disabled", "Minuterie désactivée",
     "Temporizador desactivado", "Temporizador desativado", "Timer deaktiviert", "Ajastin pois käytöstä",
     "Timer dinonaktifkan", "定时器已关闭", "टाइमर बंद", "타이머 꺼짐", "Zamanlayıcı devre dışı",
     "タイマーを無効にしました"),
    ("Кэш очищен", "Кеш очищено", "Cache cleaned", "Cache vidé", "Caché limpiada", "Cache limpo",
     "Cache geleert", "Välimuisti tyhjennetty", "Cache dibersihkan", "缓存已清理", "कैश साफ़ किया गया",
     "캐시를 정리했습니다", "Önbellek temizlendi", "キャッシュをクリアしました"),
    ("Таймер и сервис очистки удалены", "Таймер і сервіс очищення видалено",
     "Cleaning timer and service removed", "Minuterie et service de nettoyage supprimés",
     "Temporizador y servicio de limpieza eliminados", "Temporizador e serviço de limpeza removidos",
     "Reinigungs-Timer und -Dienst entfernt", "Tyhjennysajastin ja -palvelu poistettu",
     "Timer dan layanan pembersihan dihapus", "已删除清理定时器和服务",
     "सफ़ाई टाइमर और सेवा हटाई गई", "정리 타이머와 서비스를 삭제했습니다",
     "Temizlik zamanlayıcısı ve hizmeti kaldırıldı", "クリーンアップのタイマーとサービスを削除しました"),
    ("cacheclean: удаление", "cacheclean: видалення", "cacheclean: removal", "cacheclean : suppression",
     "cacheclean: eliminación", "cacheclean: remoção", "cacheclean: Entfernen", "cacheclean: poisto",
     "cacheclean: penghapusan", "cacheclean：删除", "cacheclean: हटाना", "cacheclean: 삭제",
     "cacheclean: kaldırma", "cacheclean: 削除"),
    ("Удалить таймер очистки кэша?", "Видалити таймер очищення кешу?", "Remove the cache cleaning timer?",
     "Supprimer la minuterie de nettoyage du cache ?", "¿Eliminar el temporizador de limpieza de caché?",
     "Remover o temporizador de limpeza de cache?", "Cache-Bereinigungs-Timer entfernen?",
     "Poistetaanko välimuistin tyhjennysajastin?", "Hapus timer pembersihan cache?",
     "要删除缓存清理定时器吗？", "कैश सफ़ाई टाइमर हटाएँ?", "캐시 정리 타이머를 삭제할까요?",
     "Önbellek temizleme zamanlayıcısı kaldırılsın mı?", "キャッシュのクリーンアップ用タイマーを削除しますか？"),
    ("Таймер отключится, файлы cacheclean.timer, cacheclean.service и drop-in 99-pixeltweak.conf будут удалены (копии останутся в бэкапах).",
     "Таймер вимкнеться, файли cacheclean.timer, cacheclean.service і drop-in 99-pixeltweak.conf буде видалено (копії залишаться в резервних копіях).",
     "The timer will be disabled and the files cacheclean.timer, cacheclean.service and the drop-in 99-pixeltweak.conf will be deleted (copies stay in the backups).",
     "La minuterie sera désactivée, les fichiers cacheclean.timer, cacheclean.service et le drop-in 99-pixeltweak.conf seront supprimés (des copies resteront dans les sauvegardes).",
     "El temporizador se desactivará y los archivos cacheclean.timer, cacheclean.service y el drop-in 99-pixeltweak.conf se eliminarán (quedarán copias en las copias de seguridad).",
     "O temporizador será desativado e os arquivos cacheclean.timer, cacheclean.service e o drop-in 99-pixeltweak.conf serão excluídos (cópias permanecerão nos backups).",
     "Der Timer wird deaktiviert, die Dateien cacheclean.timer, cacheclean.service und das Drop-in 99-pixeltweak.conf werden gelöscht (Kopien bleiben in den Backups).",
     "Ajastin poistetaan käytöstä ja tiedostot cacheclean.timer, cacheclean.service sekä drop-in 99-pixeltweak.conf poistetaan (kopiot jäävät varmuuskopioihin).",
     "Timer akan dinonaktifkan, berkas cacheclean.timer, cacheclean.service, dan drop-in 99-pixeltweak.conf akan dihapus (salinannya tetap ada di cadangan).",
     "定时器将被停用，文件 cacheclean.timer、cacheclean.service 和 drop-in 99-pixeltweak.conf 将被删除（副本仍保留在备份中）。",
     "टाइमर बंद हो जाएगा, फ़ाइलें cacheclean.timer, cacheclean.service और drop-in 99-pixeltweak.conf हटा दी जाएँगी (प्रतियाँ बैकअप में रहेंगी)।",
     "타이머가 비활성화되고 cacheclean.timer, cacheclean.service 파일과 drop-in 99-pixeltweak.conf가 삭제됩니다(사본은 백업에 남습니다).",
     "Zamanlayıcı devre dışı kalacak, cacheclean.timer, cacheclean.service dosyaları ve 99-pixeltweak.conf drop-in'i silinecek (kopyalar yedeklerde kalır).",
     "タイマーが無効になり、cacheclean.timer・cacheclean.service ファイルと drop-in 99-pixeltweak.conf が削除されます（コピーはバックアップに残ります）。"),
    ("Скрипт cacheclean.sh и чужие drop-in'ы (например 30min.conf) не затрагиваются.",
     "Скрипт cacheclean.sh і чужі drop-in (наприклад 30min.conf) не чіпаються.",
     "The cacheclean.sh script and other drop-ins (for example 30min.conf) are not touched.",
     "Le script cacheclean.sh et les autres drop-ins (par ex. 30min.conf) ne sont pas touchés.",
     "El script cacheclean.sh y otros drop-ins (p. ej. 30min.conf) no se tocan.",
     "O script cacheclean.sh e outros drop-ins (por exemplo, 30min.conf) não são afetados.",
     "Das Skript cacheclean.sh und fremde Drop-ins (z. B. 30min.conf) bleiben unberührt.",
     "Komentosarjaa cacheclean.sh ja muita drop-in-tiedostoja (esim. 30min.conf) ei kosketa.",
     "Skrip cacheclean.sh dan drop-in lain (mis. 30min.conf) tidak disentuh.",
     "脚本 cacheclean.sh 和其他 drop-in（例如 30min.conf）不受影响。",
     "स्क्रिप्ट cacheclean.sh और अन्य drop-in (जैसे 30min.conf) अछूते रहते हैं।",
     "cacheclean.sh 스크립트와 다른 drop-in(예: 30min.conf)은 건드리지 않습니다.",
     "cacheclean.sh betiğine ve diğer drop-in'lere (örn. 30min.conf) dokunulmaz.",
     "cacheclean.sh スクリプトと他の drop-in（例: 30min.conf）には手を付けません。"),
    ("интервал {}", "інтервал {}", "interval {}", "intervalle {}", "intervalo {}", "intervalo {}", "Intervall {}",
     "aikaväli {}", "interval {}", "间隔 {}", "अंतराल {}", "간격 {}", "aralık {}", "間隔 {}"),
    ("Текущее: {}", "Поточне: {}", "Current: {}", "Actuel : {}", "Actual: {}", "Atual: {}", "Aktuell: {}",
     "Nykyinen: {}", "Saat ini: {}", "当前：{}", "वर्तमान: {}", "현재: {}", "Geçerli: {}", "現在: {}"),
    ("интервал без изменений", "інтервал без змін", "interval unchanged", "intervalle inchangé",
     "intervalo sin cambios", "intervalo sem alterações", "Intervall unverändert", "aikaväli ennallaan",
     "interval tidak berubah", "间隔不变", "अंतराल अपरिवर्तित", "간격 변경 없음", "aralık değişmedi",
     "間隔は変更なし"),
    ("Cache: drop-in PixelTweak откачен (скрипт и остальные drop-in не тронуты)",
     "Cache: drop-in PixelTweak відкочено (скрипт і решта drop-in не змінені)",
     "Cache: PixelTweak drop-in rolled back (script and other drop-ins untouched)",
     "Cache : drop-in PixelTweak restauré (script et autres drop-ins intacts)",
     "Cache: drop-in de PixelTweak revertido (script y otros drop-ins sin cambios)",
     "Cache: drop-in do PixelTweak revertido (script e outros drop-ins intactos)",
     "Cache: PixelTweak-Drop-in zurückgesetzt (Skript und andere Drop-ins unberührt)",
     "Cache: PixelTweakin drop-in palautettu (skripti ja muut drop-init koskemattomia)",
     "Cache: drop-in PixelTweak dikembalikan (skrip dan drop-in lain tidak disentuh)",
     "Cache：已回滚 PixelTweak 的 drop-in（脚本和其他 drop-in 未改动）",
     "Cache: PixelTweak drop-in वापस लाया गया (स्क्रिप्ट और अन्य drop-in अछूते)",
     "Cache: PixelTweak drop-in을 되돌렸습니다(스크립트와 다른 drop-in은 그대로)",
     "Cache: PixelTweak drop-in'i geri alındı (betik ve diğer drop-in'lere dokunulmadı)",
     "Cache: PixelTweak の drop-in を元に戻しました（スクリプトと他の drop-in は変更なし）"),
    ("Уже существующий скрипт очистки кэша (cacheclean.sh) не изменяется.",
     "Наявний скрипт очищення кешу (cacheclean.sh) не змінюється.",
     "An existing cache-cleaning script (cacheclean.sh) is left unchanged.",
     "Un script de nettoyage du cache existant (cacheclean.sh) n'est pas modifié.",
     "Un script de limpieza de caché existente (cacheclean.sh) no se modifica.",
     "Um script de limpeza de cache existente (cacheclean.sh) não é alterado.",
     "Ein vorhandenes Cache-Bereinigungsskript (cacheclean.sh) bleibt unverändert.",
     "Olemassa olevaa välimuistin tyhjennyskomentosarjaa (cacheclean.sh) ei muuteta.",
     "Skrip pembersihan cache yang sudah ada (cacheclean.sh) tidak diubah.",
     "已存在的缓存清理脚本（cacheclean.sh）不会被修改。",
     "मौजूदा कैश-सफ़ाई स्क्रिप्ट (cacheclean.sh) में कोई बदलाव नहीं किया जाता।",
     "기존 캐시 정리 스크립트(cacheclean.sh)는 변경되지 않습니다.",
     "Mevcut önbellek temizleme betiği (cacheclean.sh) değiştirilmez.",
     "既存のキャッシュ清掃スクリプト（cacheclean.sh）は変更されません。"),
    ("Откат затрагивает только drop-in 99-pixeltweak.conf. Скрипт /usr/share/cacheclean/cacheclean.sh и чужие drop-in'ы не изменяются.",
     "Відкат стосується лише drop-in 99-pixeltweak.conf. Скрипт /usr/share/cacheclean/cacheclean.sh і чужі drop-in не змінюються.",
     "Rollback only affects the 99-pixeltweak.conf drop-in. The script /usr/share/cacheclean/cacheclean.sh and other drop-ins are not changed.",
     "La restauration ne concerne que le drop-in 99-pixeltweak.conf. Le script /usr/share/cacheclean/cacheclean.sh et les autres drop-ins ne sont pas modifiés.",
     "La reversión solo afecta al drop-in 99-pixeltweak.conf. El script /usr/share/cacheclean/cacheclean.sh y otros drop-ins no se modifican.",
     "A reversão afeta apenas o drop-in 99-pixeltweak.conf. O script /usr/share/cacheclean/cacheclean.sh e outros drop-ins não são alterados.",
     "Das Zurücksetzen betrifft nur das Drop-in 99-pixeltweak.conf. Das Skript /usr/share/cacheclean/cacheclean.sh und fremde Drop-ins werden nicht verändert.",
     "Palautus koskee vain drop-in-tiedostoa 99-pixeltweak.conf. Komentosarjaa /usr/share/cacheclean/cacheclean.sh ja muita drop-in-tiedostoja ei muuteta.",
     "Pengembalian hanya memengaruhi drop-in 99-pixeltweak.conf. Skrip /usr/share/cacheclean/cacheclean.sh dan drop-in lain tidak diubah.",
     "回滚只影响 drop-in 99-pixeltweak.conf。脚本 /usr/share/cacheclean/cacheclean.sh 和其他 drop-in 不会被修改。",
     "वापसी केवल drop-in 99-pixeltweak.conf को प्रभावित करती है। स्क्रिप्ट /usr/share/cacheclean/cacheclean.sh और अन्य drop-in नहीं बदले जाते।",
     "되돌리기는 drop-in 99-pixeltweak.conf에만 영향을 줍니다. 스크립트 /usr/share/cacheclean/cacheclean.sh와 다른 drop-in은 변경되지 않습니다.",
     "Geri alma yalnızca 99-pixeltweak.conf drop-in'ini etkiler. /usr/share/cacheclean/cacheclean.sh betiği ve diğer drop-in'ler değiştirilmez.",
     "元に戻す操作の対象は drop-in 99-pixeltweak.conf のみです。スクリプト /usr/share/cacheclean/cacheclean.sh と他の drop-in は変更されません。"),

    # ── предупреждение о лишних копиях файлов ────────────────────────
    ("Рядом найдены другие копии pixeltweak*.py или .bak — убедитесь, что запущен нужный файл (см. терминал)",
     "Поруч знайдено інші копії pixeltweak*.py або .bak — переконайтеся, що запущено потрібний файл (див. термінал)",
     "Other pixeltweak*.py or .bak copies were found nearby — make sure you are running the right file (see terminal)",
     "D'autres copies pixeltweak*.py ou .bak ont été trouvées à proximité — vérifiez que vous lancez le bon fichier (voir terminal)",
     "Se encontraron otras copias pixeltweak*.py o .bak cerca; compruebe que ejecuta el archivo correcto (vea el terminal)",
     "Foram encontradas outras cópias pixeltweak*.py ou .bak por perto — verifique se está executando o arquivo certo (veja o terminal)",
     "Es wurden weitere Kopien pixeltweak*.py oder .bak gefunden – prüfen Sie, ob die richtige Datei läuft (siehe Terminal)",
     "Läheltä löytyi muita pixeltweak*.py- tai .bak-kopioita – varmista, että käynnistät oikean tiedoston (katso pääte)",
     "Ditemukan salinan lain pixeltweak*.py atau .bak di dekat sini — pastikan Anda menjalankan berkas yang benar (lihat terminal)",
     "在附近发现了其他 pixeltweak*.py 或 .bak 副本——请确认运行的是正确的文件（详见终端）",
     "आस-पास pixeltweak*.py या .bak की अन्य प्रतियाँ मिलीं — सुनिश्चित करें कि सही फ़ाइल चल रही है (टर्मिनल देखें)",
     "근처에서 다른 pixeltweak*.py 또는 .bak 사본이 발견되었습니다. 올바른 파일을 실행 중인지 확인하세요(터미널 참고)",
     "Yakında başka pixeltweak*.py veya .bak kopyaları bulundu — doğru dosyayı çalıştırdığınızdan emin olun (terminale bakın)",
     "近くに別の pixeltweak*.py または .bak のコピーが見つかりました。正しいファイルを実行しているか確認してください（ターミナルを参照）"),
]
 
# ══════════════════════════════════════════════════════════════════════
#  Движок перевода
# ══════════════════════════════════════════════════════════════════════
 
_N_TRANSLATIONS = len(CODES) - 1  # без русского
_EXACT = {}
_TEMPLATES = []
 
 
def _build():
    for row in _RAW:
        key, vals = row[0], row[1:]
        if len(vals) != _N_TRANSLATIONS:
            raise ValueError("словарь: %d переводов вместо %d у «%s»" % (len(vals), _N_TRANSLATIONS, key[:40]))
        if "{}" in key:
            rx = re.compile("(.+?)".join(re.escape(p) for p in key.split("{}")), re.S)
            _TEMPLATES.append((len(key.replace("{}", "")), rx, vals))
        else:
            _EXACT[key] = vals
    _TEMPLATES.sort(key=lambda t: -t[0])
 
 
_build()
 
_lang = "ru"
_idx = -1
_TIERS = (" · ", "; ", " — ", ": ")
_SENT = re.compile(r"(?<=[.!?])\s+")
 
 
def _pt_set_lang(code):
    global _lang, _idx
    if code not in CODES:
        code = "ru"
    _lang = code
    _idx = CODES.index(code) - 1
 
 
def get_lang():
    return _lang
 
 
def lang_name(code):
    for c, n in _pt_LANGS:
        if c == code:
            return n
    return code
 
 
def _fill(tpl, parts):
    chunks = tpl.split("{}")
    out = chunks[0]
    for i, tail in enumerate(chunks[1:]):
        out += (parts[i] if i < len(parts) else "") + tail
    return out
 
 
def _lookup(s):
    vals = _EXACT.get(s)
    if vals is not None:
        return vals[_idx]
    for _n, rx, vals in _TEMPLATES:
        m = rx.fullmatch(s)
        if m:
            return _fill(vals[_idx], [_tr(g) for g in m.groups()])
    return None
 
 
def _tr(s):
    if not s:
        return s
    stripped = s.strip()
    if stripped != s:
        lead = s[: len(s) - len(s.lstrip())]
        trail = s[len(s.rstrip()):]
        return lead + _tr(stripped) + trail
    found = _lookup(s)
    if found is not None:
        return found
    if "\n" in s:
        return "\n".join(_tr(p) if p.strip() else p for p in s.split("\n"))
    sentences = _SENT.split(s)
    if len(sentences) > 1:
        return " ".join(_tr(x) for x in sentences)
    for sep in _TIERS:
        if sep in s:
            return sep.join(_tr(p) for p in s.split(sep))
    return s
 
 
def tr(s):
    """Перевести строку (русский → выбранный язык). Неизвестное остаётся как есть."""
    if _idx < 0 or not isinstance(s, str):
        return s
    return _tr(s)
 
 
# ══════════════════════════════════════════════════════════════════════
#  ЧАСТЬ 2. Слой интерфейса: системная тема + кнопка выбора языка
#  Ядро (pixeltweak_core.py) НЕ изменяется: здесь подменяется только
#  оформление (CSS по теме системы), тосты/диалоги (перевод) и окно-оболочка.
#  Вся логика (helper, polkit, бэкапы, откаты, журнал) работает как раньше.
# ══════════════════════════════════════════════════════════════════════
 
# Папки поиска ядра. realpath() раскрывает симлинк, поэтому запуск из другой папки
# или через ссылку находит pixeltweak_core.py рядом с настоящим файлом; папка самой
# ссылки проверяется вторым приоритетом.
_HERE = os.path.dirname(os.path.realpath(__file__))
_SEARCH_DIRS = list(dict.fromkeys((_HERE, os.path.dirname(os.path.abspath(__file__)))))
for _d in reversed(_SEARCH_DIRS):
    if _d in sys.path:
        sys.path.remove(_d)
    sys.path.insert(0, _d)
_CORE_PATH = os.path.join(_HERE, "pixeltweak_core.py")


def _find_other_copies():
    """Другие pixeltweak*.py / *.bak / *.orig / *~ рядом: их легко запустить или
    отредактировать по ошибке. Сам этот файл и ядро в список не входят."""
    me = os.path.realpath(__file__)
    core_real = os.path.realpath(_CORE_PATH)
    found = []
    for d in _SEARCH_DIRS:
        try:
            names = sorted(os.listdir(d))
        except OSError:
            continue
        for n in names:
            low = n.lower()
            if not low.startswith("pixeltweak"):
                continue
            if not (low.endswith(".py") or ".bak" in low or ".orig" in low or low.endswith("~")):
                continue
            p = os.path.realpath(os.path.join(d, n))
            if os.path.isfile(p) and p not in (me, core_real) and p not in found:
                found.append(p)
    return found


_OTHER_COPIES = _find_other_copies()
_SHOW_COPY_WARNING = bool(_OTHER_COPIES)
if _OTHER_COPIES:
    sys.stderr.write(
        "PixelTweak: рядом найдены другие копии — проверьте, что запускаете и правите нужный файл.\n"
        f"  запущен: {os.path.realpath(__file__)}\n"
        + "".join(f"  найдено: {p}\n" for p in _OTHER_COPIES)
    )

_TWEAKS_CORE_PATH = "/home/pixiumuser/Tweaks/tweaks_core.py"
_PT_CORE_ERROR = None
core = None
if os.path.isfile(_TWEAKS_CORE_PATH):
    import importlib.util as _ilu
    _pt_dir = os.path.dirname(_TWEAKS_CORE_PATH)
    if _pt_dir not in sys.path:
        sys.path.insert(0, _pt_dir)
    _spec = _ilu.spec_from_file_location("tweaks_core", _TWEAKS_CORE_PATH)
    if _spec and _spec.loader:
        core = _ilu.module_from_spec(_spec)
        sys.modules["tweaks_core"] = core
        _spec.loader.exec_module(core)
if core is None:
    try:
        import tweaks_core as core
    except ModuleNotFoundError:
        try:
            import pixeltweak_core as core  # оригинальное приложение, без изменений
        except ModuleNotFoundError as _e:
            if _e.name not in ("pixeltweak_core", "tweaks_core"):
                raise
            core = None
            _PT_CORE_ERROR = (
                f"Не найден файл ядра: {_TWEAKS_CORE_PATH}\n"
                "Искали также в: " + ", ".join(_SEARCH_DIRS)
            )

if core is not None:
    _core_dir = os.path.dirname(os.path.realpath(getattr(core, "__file__", "") or ""))
    if _core_dir and _core_dir not in [os.path.realpath(d) for d in _SEARCH_DIRS]:
        # ядро подхвачено не из папки приложения (например, установленная копия)
        sys.stderr.write(f"PixelTweak: ядро загружено из другой папки: {core.__file__}\n")
        _SHOW_COPY_WARNING = True
 
from gi.repository import Gtk, Adw, Gdk, Gio, GLib  # noqa: E402  (версии уже заданы в core)
 
 
# ── Пиксельные шрифты: Pixelify Sans (интерфейс) + GNU Unifont (запасной/моно)
def _pt_register_local_fonts():
    """Подключает .ttf/.otf из папок fonts/:
       ~/.local/share/pixeltweak/fonts, fonts/ рядом с программой,
       ~/.local/share/easyhelper/fonts (если шрифты уже лежат у EasyHelper)."""
    try:
        import ctypes
        import ctypes.util
        from pathlib import Path
        lib = ctypes.util.find_library("fontconfig")
        if not lib:
            return
        fc = ctypes.CDLL(lib)
        fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        fc.FcConfigAppFontAddFile.restype = ctypes.c_int
        data = Path(GLib.get_user_data_dir())
        for d in (data / "pixeltweak" / "fonts",
                  Path(__file__).resolve().parent / "fonts",
                  data / "easyhelper" / "fonts"):
            if d.is_dir():
                for p in sorted(list(d.glob("*.ttf")) + list(d.glob("*.otf"))):
                    fc.FcConfigAppFontAddFile(None, str(p).encode())
    except Exception as e:  # noqa: BLE001
        print("font register error:", e)
 
 
_pt_register_local_fonts()
 
# ── Палитры. Тёмная — ровно как в оригинале; светлая — под системную светлую тему.
DARK = dict(getattr(core, "COLORS", None) or {
    "window_bg": "#181326", "panel_bg": "#2a2142", "panel_bg2": "#1e182f",
    "border_color": "#4a3d6e", "accent_purple": "#a855f7", "accent_orange": "#c2410c",
    "text_neutral": "#e8e3f3", "text_muted": "#8f88a6", "shadow": "#0d0916",
    "hover": "#34285a", "checked": "#3b2d63", "accent_edge": "#6b21a8",
    "rowline": "#3a3058", "title": "#d8b4fe",
})
DARK.update(
    lang_bg="#0f1a3d", lang_fg="#ffffff", lang_hover="#1a2a68", lang_pop="#141f45",
    pop_bg="#2b2b2d", pop_list="#232325",
    wc_bg="rgba(255,255,255,0.10)", wc_hover="rgba(255,255,255,0.17)",
)
 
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
    "pop_bg":        "#f6f4fa",
    "pop_list":      "#ffffff",
    "wc_bg":         "rgba(0,0,0,0.08)",
    "wc_hover":      "rgba(0,0,0,0.14)",
}
 
# ══════════════════════════════════════════════════════════════════════
#  ПИКСЕЛЬНЫЙ ДИЗАЙН (скопирован из EasyHelper)
#  Шрифт интерфейса: «Pixelify Sans», запасные: Silkscreen, Press Start 2P,
#  «Unifont» / «Unifont Upper» (покрывает CJK, хинди, корейский и т. д.)
# ══════════════════════════════════════════════════════════════════════
DARK.update(dict(
    window_bg="#181326", panel_bg="#2a2142", panel_bg2="#1e182f", border_color="#4a3d6e",
    accent_purple="#a855f7", text_neutral="#e8e3f3", text_muted="#a29bb8",
    shadow="#0d0916", hover="#34285a", checked="#3b2d63", accent_edge="#6b21a8",
    rowline="#3a3058", title="#d8b4fe",
    lang_bg="#2a2142", lang_fg="#e8e3f3", lang_hover="#34285a", lang_pop="#2a2142",
    pop_bg="#2a2142", pop_list="#1e182f", wc_bg="#2a2142", wc_hover="#34285a",
))
LIGHT.update(dict(
    window_bg="#f6f3fb", panel_bg="#ffffff", panel_bg2="#ece7f6", border_color="#b5a6d6",
    accent_purple="#a855f7", text_neutral="#241c3a", text_muted="#5f5778",
    shadow="#d6cde8", hover="#ece4fa", checked="#e3d6fb", accent_edge="#7e22ce",
    rowline="#e3dcf0", title="#7e22ce",
    lang_bg="#ffffff", lang_fg="#241c3a", lang_hover="#ece4fa", lang_pop="#ffffff",
    pop_bg="#ffffff", pop_list="#f6f3fb", wc_bg="#ffffff", wc_hover="#ece4fa",
))
 
PIXEL_CSS = """
* { font-family: 'Pixelify Sans', 'Silkscreen', 'Press Start 2P', 'Unifont', 'Unifont Upper', sans-serif; }
window, window.csd, window.csd > decoration, window.background,
window.dialog, window.messagedialog, dialog, dialog.csd { border-radius: 0; }
window.background { background-color: @window_bg; color: @text_neutral; }
 
/* ── шапка */
headerbar, window headerbar {
    background-image: none; background-color: @panel_bg2; box-shadow: none; border-radius: 0;
    border: none; border-bottom: 2px solid @border_color; color: @text_neutral; }
 
/* ── кнопки */
button, window headerbar button {
    border-radius: 0; border: 2px solid @border_color; background-image: none;
    background-color: @panel_bg; color: @text_neutral; box-shadow: 2px 2px 0 @shadow;
    padding: 4px 10px; outline: none; }
button:hover, window headerbar button:hover { background-image: none; background-color: @hover; }
button:active, button:checked, window headerbar button:active { box-shadow: none; background-color: @checked; }
button.suggested-action, button.accent-btn {
    background-image: none; background-color: @accent_purple; color: #ffffff; font-weight: 600;
    border: 2px solid @accent_edge; border-radius: 0; box-shadow: 3px 3px 0 @shadow; }
button.suggested-action:hover { background-color: #b66cfa; }
button.suggested-action:active { box-shadow: none; }
button.destructive-action, window headerbar button.destructive-action {
    background-image: none; background-color: #dc2626; color: #ffffff;
    border: 2px solid #7f1d1d; border-radius: 0; box-shadow: 3px 3px 0 @shadow; }
button.destructive-action:hover { background-color: #ef4444; }
button.destructive-action:active { box-shadow: none; }
 
/* ── «Журнал» и вкладки */
window headerbar button.log-btn {
    background-image: none; background-color: @panel_bg; color: @text_neutral;
    border: 2px solid @border_color; border-radius: 0; padding: 4px 12px; min-height: 28px;
    font-weight: 700; box-shadow: 2px 2px 0 @shadow; }
window headerbar button.log-btn:hover { background-image: none; background-color: @hover; }
window headerbar button.log-btn:active { box-shadow: none; }
.tab-switcher button, window headerbar .tab-switcher button {
    background-image: none; background-color: transparent; color: @text_neutral;
    border: 2px solid @border_color; border-radius: 0; margin: 0 4px; padding: 4px 14px;
    min-height: 28px; font-weight: 600; box-shadow: 2px 2px 0 @shadow; }
.tab-switcher button:hover, window headerbar .tab-switcher button:hover {
    background-image: none; background-color: @hover; }
.tab-switcher button:checked, window headerbar .tab-switcher button:checked {
    background-image: none; background-color: @checked; border-color: @accent_purple; box-shadow: none; }
.tab-bar { background-color: @panel_bg2; border-bottom: 2px solid @border_color; padding: 6px 8px; }
 
/* ── кнопка языка */
.lang-menu > button {
    background-image: none; background-color: @lang_bg; color: @lang_fg;
    border: 2px solid @border_color; border-radius: 0; padding: 4px 10px; min-height: 28px;
    box-shadow: 2px 2px 0 @shadow; }
.lang-menu > button:hover, .lang-menu > button:checked {
    background-image: none; background-color: @lang_hover; color: @lang_fg; }
.lang-menu > button:active { box-shadow: none; }
 
/* ── кнопки окна (свернуть / развернуть / закрыть) */
window headerbar windowcontrols button, window headerbar windowcontrols button.titlebutton {
    background-image: none; background-color: @wc_bg; color: @text_neutral;
    border: 2px solid @border_color; border-radius: 0; box-shadow: 2px 2px 0 @shadow;
    min-width: 22px; min-height: 22px; padding: 2px 4px; outline: none; }
window headerbar windowcontrols button:hover, window headerbar windowcontrols button:focus,
window headerbar windowcontrols button:focus-visible {
    background-image: none; background-color: @wc_hover; border-radius: 0; }
window headerbar windowcontrols button:active, window headerbar windowcontrols button:checked {
    background-image: none; background-color: @checked; box-shadow: none; border-radius: 0; }
 
/* ── поп-ап меню, выбор языка, подсказки, тосты */
popover > contents, popover.lang-pop > contents, popover.menu > contents {
    background-color: @panel_bg; color: @text_neutral; border: 2px solid @border_color;
    border-radius: 0; box-shadow: 4px 4px 0 @shadow; padding: 8px; }
popover > arrow { background: transparent; border: none; box-shadow: none; }
popover list, popover row, popover modelbutton { background: transparent; border-radius: 0; }
popover row:hover, popover modelbutton:hover { background-color: @hover; }
.lang-search, searchentry.lang-search {
    background-image: none; background-color: @panel_bg; color: @text_neutral;
    border: 2px solid @border_color; border-radius: 0; box-shadow: none; min-height: 36px; margin-bottom: 8px; }
.lang-search:focus-within { border-color: @accent_purple; box-shadow: 2px 2px 0 @accent_purple; }
.lang-list { background-color: @pop_list; color: @text_neutral; border: 2px solid @border_color; border-radius: 0; }
.lang-list > row { background-color: transparent; color: @text_neutral; border-radius: 0;
    border-bottom: 2px solid @rowline; padding: 7px 12px; font-weight: 500; }
.lang-list > row:last-child { border-bottom: none; }
.lang-list > row:hover { background-color: @hover; }
.lang-list > row:active, .lang-list > row:selected { background-color: @checked; }
.lang-list > row.active { background-color: @checked; }
tooltip, tooltip.background {
    background-color: @panel_bg; color: @text_neutral; border: 2px solid @border_color;
    border-radius: 0; box-shadow: 3px 3px 0 @shadow; }
tooltip > box { background: transparent; }
toast { background-color: @panel_bg; color: @text_neutral; border: 2px solid @border_color;
    border-radius: 0; box-shadow: 3px 3px 0 @shadow; }
 
/* ── диалоги (Adw.MessageDialog / AlertDialog) */
window.messagedialog, window.dialog, dialog.alert, .alert-sheet {
    background-color: @window_bg; color: @text_neutral; border: 2px solid @border_color;
    border-radius: 0; box-shadow: 4px 4px 0 @shadow; }
 
/* ── карточки, списки, строки */
list.boxed-list, list.card, .card, .boxed-list {
    background-color: @panel_bg; color: @text_neutral; border: 2px solid @border_color;
    border-radius: 0; box-shadow: 4px 4px 0 @shadow; }
list.boxed-list > row, list.card > row, row, row.activatable, row.card {
    border-radius: 0; background-color: transparent; }
list.boxed-list > row, list.card > row { border-bottom: 2px solid @rowline; }
list.boxed-list > row:last-child, list.card > row:last-child { border-bottom: none; }
row:hover { background-color: @hover; }
preferencesgroup > box > label.heading, preferencesgroup > box > box > label.heading,
.title-1, .title-2, .title-3, .title-4, .heading { color: @title; font-weight: 700; }
.dim-label, .dim, .caption, row subtitle, row .subtitle { color: @text_muted; }
 
/* ── поля ввода, выпадающие списки, счётчики */
entry, searchentry, spinbutton, spinbutton text, dropdown > button, combobox > box > button,
row.entry, row.spin, row.combo {
    background-image: none; background-color: @panel_bg; color: @text_neutral;
    border: 2px solid @border_color; border-radius: 0; box-shadow: none; }
entry:focus-within, searchentry:focus-within, spinbutton:focus-within {
    border-color: @accent_purple; box-shadow: 2px 2px 0 @accent_purple; }
spinbutton button { border-radius: 0; box-shadow: none; border-width: 0 0 0 2px; }
 
/* ── переключатели, чекбоксы, ползунки, прогресс */
switch { border-radius: 0; border: 2px solid @border_color; background-color: @panel_bg2; box-shadow: none; }
switch:checked { background-color: @accent_purple; border-color: @accent_edge; }
switch slider { border-radius: 0; background-color: @text_neutral; background-image: none;
    border: 2px solid @shadow; box-shadow: none; }
check, radio { border-radius: 0; border: 2px solid @border_color; background-color: @panel_bg; background-image: none; }
check:checked, radio:checked { background-color: @accent_purple; border-color: @accent_edge; color: #ffffff; }
scale trough, scale highlight, progressbar trough, progressbar progress, levelbar trough, levelbar block {
    border-radius: 0; }
scale trough, progressbar trough { background-color: @panel_bg2; border: 2px solid @border_color; min-height: 8px; }
scale highlight, progressbar progress { background-color: @accent_purple; border: none; }
scale slider { border-radius: 0; background-color: @accent_purple; background-image: none;
    border: 2px solid @accent_edge; box-shadow: none; min-width: 14px; min-height: 14px; }
 
/* ── полосы прокрутки */
scrollbar trough { background-color: @panel_bg; border-radius: 0; }
scrollbar slider { background-color: @accent_purple; border: 2px solid @accent_edge; border-radius: 0;
    min-width: 10px; min-height: 10px; }
scrolledwindow, viewport { background-color: transparent; }
"""

# ── Градиент «оранжевый → фиолетовый». Края подобраны так, чтобы белый текст читался
#    (контраст ≥ 4.5:1) на обоих концах; в тёмной и светлой теме значения одинаковы.
_pt_GRAD = dict(
    grad_from="#c2410c", grad_to="#7e22ce",
    grad_from_hover="#cf4510", grad_to_hover="#9333ea",
    grad_text="#ffffff",
)
DARK.update(_pt_GRAD)
LIGHT.update(_pt_GRAD)

GRADIENT_CSS = """
/* ── главные кнопки */
button.suggested-action, button.accent-btn {
    background-image: linear-gradient(to right, @grad_from, @grad_to);
    background-color: @grad_to; color: @grad_text; border-color: @accent_edge; }
button.suggested-action:hover, button.accent-btn:hover {
    background-image: linear-gradient(to right, @grad_from_hover, @grad_to_hover); }
button.suggested-action:active, button.accent-btn:active {
    background-image: linear-gradient(to right, @grad_from, @grad_to); }
/* заблокированная (например, во время задачи) — без градиента, текст остаётся читаемым */
button.suggested-action:disabled, button.accent-btn:disabled {
    background-image: none; background-color: @panel_bg2; color: @text_muted;
    border-color: @border_color; box-shadow: none; }

/* ── переключатели */
switch:checked {
    background-image: linear-gradient(to right, @grad_from, @grad_to);
    background-color: @grad_to; border-color: @accent_edge; }
switch:checked slider { background-color: #ffffff; border-color: @accent_edge; }

/* ── активная вкладка */
.tab-switcher button:checked, window headerbar .tab-switcher button:checked {
    background-image: linear-gradient(to right, @grad_from, @grad_to);
    background-color: @grad_to; color: @grad_text; border-color: @accent_edge; }

/* ── шапка и вторая строка вкладок: едва заметный оттенок */
headerbar, window headerbar, .tab-bar {
    background-image: linear-gradient(to right, alpha(@grad_from, 0.16), alpha(@grad_to, 0.16)); }

/* ── ползунки и прогресс */
scale highlight, progressbar progress {
    background-image: linear-gradient(to right, @grad_from, @grad_to); background-color: @grad_to; }
"""
 
# Оформление поверх ядра:
#  • кнопка языка — компактная, тёмно-синяя, как на фото;
#  • окно выбора языка — с поиском и двумя колонками (родное и английское название);
#  • «Журнал» и вкладки сверху — скруглённые, с фиолетовой обводкой;
#  • кнопки окна (свернуть / развернуть / закрыть) — без фиолетового свечения;
#  • вторая строка со вкладками для узкого окна.
LANG_CSS = """
/* ── кнопка языка ── */
.lang-menu > button {
    background-image: none;
    background-color: @lang_bg;
    color: @lang_fg;
    border: none;
    border-radius: 10px;
    padding: 2px 10px;
    min-height: 28px;
    box-shadow: none;
    outline: none;
}
.lang-menu > button:hover,
.lang-menu > button:checked {
    background-image: none;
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
 
/* ── окно выбора языка ── */
popover.lang-pop > contents {
    background-color: @pop_bg;
    color: @text_neutral;
    border-radius: 16px;
    border: 1px solid @border_color;
    padding: 10px;
}
.lang-search {
    background-image: none;
    background-color: @pop_list;
    color: @text_neutral;
    border: 1px solid @border_color;
    border-radius: 9px;
    min-height: 36px;
    margin-bottom: 8px;
    box-shadow: none;
}
.lang-search:focus-within {
    border-color: @accent_purple;
    box-shadow: 0 0 0 1px @accent_purple;
}
.lang-list {
    background-color: @pop_list;
    color: @text_neutral;
    border-radius: 6px;
}
.lang-list > row {
    background-color: transparent;
    color: @text_neutral;
    padding: 7px 12px;
    font-weight: 500;
}
.lang-list > row:hover {
    background-color: alpha(@text_neutral, 0.10);
}
.lang-list > row:active,
.lang-list > row:selected {
    background-color: alpha(@text_neutral, 0.16);
}
.lang-list > row.active {
    background-color: alpha(@text_neutral, 0.06);
}
.lang-sub {
    font-size: 11px;
    color: @text_muted;
}
.lang-check {
    color: @text_neutral;
}
 
/* ── «Журнал» и вкладки сверху ── */
window headerbar button.log-btn {
    background-image: none;
    background-color: alpha(@accent_purple, 0.20);
    color: @text_neutral;
    border: 1px solid @accent_purple;
    border-radius: 9px;
    padding: 2px 12px;
    min-height: 28px;
    font-weight: 700;
    box-shadow: inset 0 0 0 1px alpha(@accent_purple, 0.25);
    outline: none;
}
window headerbar button.log-btn:hover {
    background-image: none;
    background-color: alpha(@accent_purple, 0.32);
}
.tab-switcher button,
window headerbar .tab-switcher button {
    background-image: none;
    background-color: alpha(@accent_purple, 0.12);
    color: @text_neutral;
    border: 1px solid alpha(@accent_purple, 0.70);
    border-radius: 9px;
    margin: 0 3px;
    padding: 2px 12px;
    min-height: 28px;
    font-weight: 600;
    box-shadow: none;
    outline: none;
}
.tab-switcher button:hover,
window headerbar .tab-switcher button:hover {
    background-image: none;
    background-color: alpha(@accent_purple, 0.24);
}
.tab-switcher button:checked,
window headerbar .tab-switcher button:checked {
    background-image: none;
    background-color: alpha(@accent_purple, 0.40);
    border-color: @accent_purple;
    box-shadow: inset 0 0 0 1px alpha(@accent_purple, 0.30);
}
.tab-bar {
    background-color: @panel_bg;
    border-bottom: 1px solid @border_color;
    padding: 5px 8px;
}
 
/* ── кнопки окна: просто серые кружки, без фиолетового ── */
window headerbar windowcontrols button,
window headerbar windowcontrols button.titlebutton {
    background-image: none;
    background-color: @wc_bg;
    color: @text_neutral;
    border: none;
    box-shadow: none;
    outline: none;
}
window headerbar windowcontrols button:hover,
window headerbar windowcontrols button:active,
window headerbar windowcontrols button:focus,
window headerbar windowcontrols button:focus-visible,
window headerbar windowcontrols button:checked {
    background-image: none;
    background-color: @wc_hover;
    color: @text_neutral;
    border: none;
    box-shadow: none;
    outline: none;
}
"""
 
# ── Сохранение выбранного языка
LANG_FILE = os.path.join(
    os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
    "pixeltweak", "lang",
)
 
 
def _pt_load_lang() -> str:
    code = core.read_file(LANG_FILE).strip()
    return code if code in CODES else "ru"
 
 
def _pt_save_lang(code: str):
    try:
        os.makedirs(os.path.dirname(LANG_FILE), exist_ok=True)
        with open(LANG_FILE, "w", encoding="utf-8") as f:
            f.write(code + "\n")
    except OSError:
        pass
 
 
# ── Перевод всплывающих сообщений и диалогов (подмена функций ядра)
_orig_ask = getattr(core, "ask", None) if core is not None else None
 
 
_CACHE_ROLLBACK_NOTE = ("Откат затрагивает только drop-in 99-pixeltweak.conf. "
                        "Скрипт /usr/share/cacheclean/cacheclean.sh и чужие drop-in'ы не изменяются.")
_CACHE_WORDS = re.compile(r"cache|кэш|кеш", re.I)


def _is_cache_rollback(heading, body):
    """Диалог отката страницы Cache, в тексте которого ещё нет пояснения про cacheclean.sh."""
    return (heading.startswith("Откатить")
            and bool(_CACHE_WORDS.search(heading + " " + body))
            and "cacheclean.sh" not in body)


def ask(parent, heading, body, options, on_choice, extra=None, cancel_label="Отмена"):
    opts = [(rid, tr(label), destructive) for rid, label, destructive in options]
    body_t = tr(body)
    if _is_cache_rollback(heading, body):
        # Явно говорим, что откат не трогает пользовательский cacheclean.sh и чужие drop-in'ы.
        body_t = (body_t + "\n\n" + tr(_CACHE_ROLLBACK_NOTE)).strip()
    _orig_ask(parent, tr(heading), body_t, opts, on_choice, extra, tr(cancel_label))
 
 
def toast(text: str, details: bool = False):
    overlay = core._toast_overlay
    if overlay is None:
        return
    t = Adw.Toast.new(tr(text)[:200])
    if hasattr(t, "set_use_markup"):
        t.set_use_markup(False)
    if details:
        t.set_button_label(tr("Подробности"))
        t.set_action_name("win.show-log")
        t.set_timeout(10)
    overlay.add_toast(t)
 
 
if core is not None:
    if _orig_ask is not None:
        core.ask = ask
    if hasattr(core, "toast"):
        core.toast = toast
 
 
# ── Перевод виджетов страниц (заголовки, подписи, кнопки, списки)
def _bind(obj, prop, getter, setter):
    """Переводит текущее значение и все последующие (асинхронные обновления статусов)."""
    key = "_pt_last_" + prop      # последнее значение, которое мы сами записали
    flag = "_pt_bound_" + prop    # обработчик уже подключён (localize вызывается повторно)

    def apply(*_a):
        try:
            cur = getter()
        except Exception:  # noqa: BLE001
            return
        if not cur or cur == getattr(obj, key, None):
            return
        new = tr(cur)
        setattr(obj, key, new)
        if new != cur:
            setter(new)

    apply()
    if not getattr(obj, flag, False):
        setattr(obj, flag, True)
        obj.connect("notify::" + prop, apply)


def _bind_label(lbl):
    """Динамические подписи (статусы, интервал, «Демон: …» и т. п.), которые ядро
    обновляет само, уже после построения страницы."""
    if {"title", "subtitle"} & set(lbl.get_css_classes()):
        return  # внутренние подписи строк Adw — переводятся через свойства строки
    parent = lbl.get_parent()
    if isinstance(parent, Gtk.Button) and parent.get_label():
        return  # внутренняя подпись кнопки — переводится через label кнопки
    if lbl.get_use_markup() and "<" in (lbl.get_label() or ""):
        return  # не ломаем разметку Pango
    _bind(lbl, "label", lbl.get_label, lbl.set_label)


def _translate_combo(row):
    model = row.get_model()
    if not isinstance(model, Gtk.StringList):
        return
    items = [model.get_string(i) for i in range(model.get_n_items())]
    new = [tr(t) for t in items]
    if new == items:
        return
    selected = row.get_selected()
    row.freeze_notify()  # без промежуточных «selected = 0» для обработчиков ядра
    try:
        row.set_model(Gtk.StringList.new(new))
        row.set_selected(selected)
    finally:
        row.thaw_notify()
 
 
_FALLBACK_ICONS = (
    "dialog-information-symbolic", "help-about-symbolic",
    "emblem-system-symbolic", "preferences-system-symbolic",
    "applications-system-symbolic", "view-more-symbolic",
)


def _icon_theme():
    try:
        return Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
    except Exception:  # noqa: BLE001
        return None


def _fallback_icon_name():
    theme = _icon_theme()
    if theme is None:
        return None
    for name in _FALLBACK_ICONS:
        try:
            if theme.has_icon(name):
                return name
        except Exception:  # noqa: BLE001
            pass
    return None


def _fix_missing_icon(img):
    """Если иконки нет в теме — подставляем запасную (или прячем), чтобы не было белого квадрата."""
    if getattr(img, "_pt_fixing", False):
        return
    try:
        name = img.get_icon_name()
    except Exception:  # noqa: BLE001
        return
    if not name:
        return
    theme = _icon_theme()
    if theme is None:
        return
    try:
        if theme.has_icon(name):
            return
    except Exception:  # noqa: BLE001
        return
    img._pt_fixing = True
    try:
        fb = _fallback_icon_name()
        if fb:
            img.set_from_icon_name(fb)
        else:
            img.set_visible(False)
    finally:
        img._pt_fixing = False


def localize(root):
    def visit(w):
        if isinstance(w, Adw.PreferencesGroup):
            _bind(w, "title", w.get_title, w.set_title)
            _bind(w, "description", w.get_description, w.set_description)
        elif isinstance(w, Adw.PreferencesRow):
            _bind(w, "title", w.get_title, w.set_title)
            if isinstance(w, Adw.ActionRow):
                _bind(w, "subtitle", w.get_subtitle, w.set_subtitle)
                try:
                    ico = w.get_icon_name()
                    theme = _icon_theme()
                    if ico and theme is not None and not theme.has_icon(ico):
                        fb = _fallback_icon_name()
                        if fb:
                            w.set_icon_name(fb)
                except Exception:  # noqa: BLE001
                    pass
            if isinstance(w, Adw.ComboRow):
                _translate_combo(w)
        elif isinstance(w, Gtk.Button):
            if w.get_label():
                _bind(w, "label", w.get_label, w.set_label)
        elif isinstance(w, Gtk.Label):
            _bind_label(w)
        elif isinstance(w, Gtk.Image):
            _fix_missing_icon(w)
            if not getattr(w, "_pt_icon_hooked", False):
                w._pt_icon_hooked = True
                w.connect("notify::icon-name", lambda img, _p: _fix_missing_icon(img))
        child = w.get_first_child()
        while child is not None:
            visit(child)
            child = child.get_next_sibling()

    visit(root)
 
 
# Ширина (sp), при которой вкладки уходят из шапки во вторую строку,
# и ширина, при которой «Журнал» и язык сжимаются до значков.
WIDTH_TABS_ROW = 900
WIDTH_COMPACT = 440
 
 
# ── Приложение


def _pt_map_lang(code: str) -> str:
    if code == "zh_CN":
        return "zh"
    return code if code in CODES else "en"


class TweaksView(Gtk.Box):
    """Embedded PixelTweak application view running on top of tweaks_core."""

    def __init__(self, win):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, hexpand=True, vexpand=True)
        self.add_css_class("tweaks-view")
        self.win = win
        if core is None:
            lbl = Gtk.Label(label=_PT_CORE_ERROR or "tweaks_core.py not found", wrap=True,
                            margin_top=24, margin_bottom=24, margin_start=24, margin_end=24)
            self.append(lbl)
            return

        _pt_set_lang(_pt_map_lang(load_lang()))

        if win.lookup_action("show-log") is None:
            log_action = Gio.SimpleAction.new("show-log", None)
            log_action.connect("activate", lambda *_a: core.show_log(win))
            win.add_action(log_action)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_vexpand(True)
        self._pages = []

        switcher = Gtk.StackSwitcher()
        switcher.set_stack(self.stack)
        switcher.remove_css_class("linked")
        switcher.add_css_class("tab-switcher")
        self.header_tabs = Gtk.ScrolledWindow()
        self.header_tabs.set_policy(Gtk.PolicyType.EXTERNAL, Gtk.PolicyType.NEVER)
        self.header_tabs.set_propagate_natural_width(True)
        self.header_tabs.set_min_content_width(240)
        self.header_tabs.set_child(switcher)

        switcher2 = Gtk.StackSwitcher()
        switcher2.set_stack(self.stack)
        switcher2.remove_css_class("linked")
        switcher2.add_css_class("tab-switcher")
        switcher2.set_halign(Gtk.Align.CENTER)
        bar_scroll = Gtk.ScrolledWindow()
        bar_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        bar_scroll.set_hexpand(True)
        bar_scroll.set_child(switcher2)
        self.tab_bar = Gtk.Box()
        self.tab_bar.add_css_class("tab-bar")
        self.tab_bar.append(bar_scroll)
        self.tab_bar.set_visible(False)

        header = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        header.set_title_widget(self.header_tabs)

        self.log_btn = Gtk.Button()
        self.log_btn.add_css_class("log-btn")
        log_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.log_icon = Gtk.Label(label="📜")
        self.log_text = Gtk.Label()
        log_box.append(self.log_icon)
        log_box.append(self.log_text)
        self.log_btn.set_child(log_box)
        self.log_btn.connect("clicked", lambda _b: core.show_log(win))
        header.pack_start(self.log_btn)

        core._cancel_btn = Gtk.Button()
        core._cancel_btn.add_css_class("destructive-action")
        core._cancel_btn.set_visible(False)
        _bind(core._cancel_btn, "label", core._cancel_btn.get_label, core._cancel_btn.set_label)
        core._cancel_btn.connect("clicked", core.cancel_current_job)
        header.pack_start(core._cancel_btn)

        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(header)
        toolbar.add_top_bar(self.tab_bar)
        toolbar.set_content(self.stack)

        core._toast_overlay = Adw.ToastOverlay(hexpand=True, vexpand=True)
        core._toast_overlay.set_child(toolbar)
        self.append(core._toast_overlay)

        self.setup_adaptive(win)

        def fix_arrows(*_a):
            GLib.idle_add(lambda: (core.kill_popover_arrows(win), False)[1])

        self.connect("map", fix_arrows)
        self.stack.connect("notify::visible-child", fix_arrows)

        self.refresh_lang_ui()
        self.build_pages()

    def setup_adaptive(self, win):
        try:
            bp1 = Adw.Breakpoint.new(
                Adw.BreakpointCondition.parse("max-width: %dsp" % WIDTH_TABS_ROW))
            bp1.add_setter(self.header_tabs, "visible", False)
            bp1.add_setter(self.tab_bar, "visible", True)
            win.add_breakpoint(bp1)

            bp2 = Adw.Breakpoint.new(
                Adw.BreakpointCondition.parse("max-width: %dsp" % WIDTH_COMPACT))
            bp2.add_setter(self.log_text, "visible", False)
            win.add_breakpoint(bp2)
        except Exception:  # noqa: BLE001
            state = {"w": -1}

            def tick(_widget, _clock):
                w = win.get_width()
                if w != state["w"] and w > 0:
                    state["w"] = w
                    tabs_row = w <= WIDTH_TABS_ROW
                    compact = w <= WIDTH_COMPACT
                    self.header_tabs.set_visible(not tabs_row)
                    self.tab_bar.set_visible(tabs_row)
                    self.log_text.set_visible(not compact)
                return GLib.SOURCE_CONTINUE

            win.add_tick_callback(tick)

    def build_lang_button(self):
        btn = Gtk.MenuButton()
        btn.add_css_class("lang-menu")
        btn.set_valign(Gtk.Align.CENTER)
        self.lang_btn = btn

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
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

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

        self.lang_search = Gtk.SearchEntry()
        self.lang_search.add_css_class("lang-search")
        self.lang_search.connect("search-changed", lambda *_a: self.lang_list.invalidate_filter())
        self.lang_search.connect("activate", self.on_search_activate)
        outer.append(self.lang_search)

        self.lang_list = Gtk.ListBox()
        self.lang_list.add_css_class("lang-list")
        self.lang_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.lang_list.set_activate_on_single_click(True)
        self.lang_list.set_filter_func(self._lang_filter)
        self.lang_list.connect("row-activated", lambda _l, row: self.on_pick_language(row.code))

        self.lang_items = {}
        self.lang_checks = {}
        for code, name in _pt_LANGS:
            row = Gtk.ListBoxRow()
            row.code = code
            row.set_activatable(True)
            rbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
            native = Gtk.Label(label=name, xalign=0)
            native.set_hexpand(True)
            english = Gtk.Label(label=LANG_EN.get(code, ""), xalign=1)
            english.add_css_class("lang-sub")
            check = Gtk.Image.new_from_icon_name("object-select-symbolic")
            check.add_css_class("lang-check")
            check.set_opacity(0.0)
            rbox.append(native)
            rbox.append(english)
            rbox.append(check)
            row.set_child(rbox)
            self.lang_list.append(row)
            self.lang_items[code] = row
            self.lang_checks[code] = check

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_width(270)
        scroll.set_max_content_height(380)
        scroll.set_propagate_natural_height(True)
        scroll.set_propagate_natural_width(True)
        scroll.set_child(self.lang_list)
        outer.append(scroll)

        self.pop.set_child(outer)
        self.pop.connect("show", self.on_pop_show)
        btn.set_popover(self.pop)
        return btn

    def _lang_filter(self, row):
        q = self.lang_search.get_text().strip().lower()
        if not q:
            return True
        code = getattr(row, "code", "")
        hay = " ".join((lang_name(code), LANG_EN.get(code, ""), code)).lower()
        return q in hay

    def on_pop_show(self, *_a):
        self.lang_search.set_text("")
        self.lang_list.invalidate_filter()
        GLib.idle_add(lambda: (self.lang_search.grab_focus(), False)[1])

    def on_search_activate(self, *_a):
        for code, _n in _pt_LANGS:
            row = self.lang_items[code]
            if self._lang_filter(row):
                self.on_pick_language(code)
                return

    def on_pick_language(self, code):
        self.pop.popdown()
        if code == get_lang():
            return
        _pt_set_lang(code)
        _pt_save_lang(code)
        self.refresh_lang_ui()
        self.build_pages()

    def refresh_lang_ui(self):
        self.log_text.set_label(tr("Журнал"))
        self.log_btn.set_tooltip_text(tr("Журнал"))
        core._cancel_btn.set_label(tr("Отменить"))

    def build_pages(self):
        keep = self.stack.get_visible_child_name()
        for page in self._pages:
            self.stack.remove(page)
        self._pages = []
        core._ACTION_BUTTONS.clear()
        specs = [
            (core.page_zram,       "zram",     "💾 ZRAM"),
            (core.page_sysctl,     "sysctl",   "⚙️ " + tr("Ядро")),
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
        GLib.idle_add(lambda: (localize(self.stack), False)[1])
        GLib.idle_add(lambda: (core.kill_popover_arrows(self.win), False)[1])


def _scope_css_block(css_text: str, prefix: str) -> str:
    """Scope CSS rules under `prefix` so sub-apps keep their look without affecting the outer shell."""
    cleaned = re.sub(r"/\*.*?\*/", "", css_text, flags=re.S)
    out = []
    i = 0
    n = len(cleaned)
    while i < n:
        while i < n and cleaned[i].isspace():
            i += 1
        if i >= n:
            break
        if cleaned[i] == "@":
            brace = cleaned.find("{", i)
            semi = cleaned.find(";", i)
            if semi != -1 and (brace == -1 or semi < brace):
                out.append(cleaned[i:semi + 1])
                i = semi + 1
                continue
            if brace != -1:
                depth = 1
                j = brace + 1
                while j < n and depth > 0:
                    if cleaned[j] == "{":
                        depth += 1
                    elif cleaned[j] == "}":
                        depth -= 1
                    j += 1
                out.append(cleaned[i:j])
                i = j
                continue
        brace = cleaned.find("{", i)
        if brace == -1:
            break
        sel_str = cleaned[i:brace].strip()
        depth = 1
        j = brace + 1
        while j < n and depth > 0:
            if cleaned[j] == "{":
                depth += 1
            elif cleaned[j] == "}":
                depth -= 1
            j += 1
        body = cleaned[brace:j]
        scoped_sels = []
        for sel in sel_str.split(","):
            s = sel.strip()
            if not s:
                continue
            if s.startswith(("window.background", "window.csd", "window.dialog", "window.messagedialog", "window", "dialog")):
                # Map top-level window rules onto the sub-app container itself
                rest = re.sub(r"^(?:window(?:\.[a-zA-Z0-9_-]+)?(?:\s*>\s*decoration)?|dialog(?:\.[a-zA-Z0-9_-]+)?)\s*", "", s)
                scoped_sels.append(f"{prefix} {rest}".strip() if rest else prefix)
            elif s.startswith(".opaque-bg"):
                scoped_sels.append(f"{prefix}{s}")
                scoped_sels.append(f"{prefix} {s}")
            else:
                scoped_sels.append(f"{prefix} {s}")
        if scoped_sels:
            out.append(", ".join(scoped_sels) + " " + body)
        i = j
    return "\n".join(out)


def _build_subapp_css(dark: bool) -> str:
    eh_css = _scope_css_block(CSS_DARK if dark else CSS_LIGHT, ".easyhelper-view")
    pt_css = ""
    if core is not None:
        pal = DARK if dark else LIGHT
        raw_pt = re.sub(
            r"@(\w+)",
            lambda m: pal.get(m.group(1)) or DARK[m.group(1)],
            getattr(core, "CSS_TEMPLATE", "") + LANG_CSS + PIXEL_CSS + GRADIENT_CSS,
        )
        pt_css = _scope_css_block(raw_pt, ".tweaks-view")
    return eh_css + "\n" + pt_css

# ======================================================================
# CacheClean (integrated from about.sh)
# ======================================================================
_CC_KEYS = ("win", "intro", "b1", "b2", "b3", "t_timer", "t_manual", "t_log")
_CC_TX_ROWS = {
    "ru": ("cacheclean — информация",
           "Работает в фоне, вручную ничего запускать не нужно.",
           "• Очищает кэш памяти каждые 15 минут",
           "• Запускается автоматически после перезагрузки",
           "• Присылает уведомления о свободной памяти",
           "Проверить таймер:", "Запустить очистку вручную:", "Посмотреть лог:"),
    "uk": ("cacheclean — інформація",
           "Працює у фоні, вручну нічого запускати не потрібно.",
           "• Очищує кеш пам’яті кожні 15 хвилин",
           "• Запускається автоматично після перезавантаження",
           "• Надсилає сповіщення про вільну пам’ять",
           "Перевірити таймер:", "Запустить очищення вручну:", "Переглянути лог:"),
    "en": ("cacheclean — information",
           "Runs in the background, nothing to launch manually.",
           "• Clears the memory cache every 15 minutes",
           "• Starts automatically after reboot",
           "• Sends notifications about free memory",
           "Check the timer:", "Run cleaning manually:", "View the log:"),
    "fr": ("cacheclean — informations",
           "Fonctionne en arrière-plan, rien à lancer manuellement.",
           "• Vide le cache mémoire toutes les 15 minutes",
           "• Démarre automatiquement après le redémarrage",
           "• Envoie des notifications sur la mémoire libre",
           "Vérifier le minuteur :", "Lancer le nettoyage manuellement :", "Consulter le journal :"),
    "es": ("cacheclean — información",
           "Funciona en segundo plano, no hace falta iniciar nada manualmente.",
           "• Limpia la caché de memoria cada 15 minutos",
           "• Se inicia automáticamente tras reiniciar",
           "• Envía notificaciones sobre la memoria libre",
           "Comprobar el temporizador:", "Ejecutar la limpieza manualmente:", "Ver el registro:"),
    "pt": ("cacheclean — informações",
           "Funciona em segundo plano, não é preciso iniciar nada manualmente.",
           "• Limpa o cache de memória a cada 15 minutos",
           "• Inicia automaticamente após a reinicialização",
           "• Envia notificações sobre a memória livre",
           "Verificar o temporizador:", "Executar a limpeza manualmente:", "Ver o registro:"),
    "de": ("cacheclean — Informationen",
           "Läuft im Hintergrund, es muss nichts manuell gestartet werden.",
           "• Leert den Speicher-Cache alle 15 Minuten",
           "• Startet nach einem Neustart automatisch",
           "• Sendet Benachrichtigungen über freien Speicher",
           "Timer prüfen:", "Bereinigung manuell starten:", "Protokoll anzeigen:"),
    "fi": ("cacheclean — tiedot",
           "Toimii taustalla, mitään ei tarvitse käynnistää käsin.",
           "• Tyhjentää muistivälimuistin 15 minuutin välein",
           "• Käynnistyy automaattisesti uudelleenkäynnistyksen jälkeen",
           "• Lähettää ilmoituksia vapaasta muistista",
           "Tarkista ajastin:", "Suorita puhdistus käsin:", "Katso loki:"),
    "id": ("cacheclean — informasi",
           "Berjalan di latar belakang, tidak perlu menjalankan apa pun secara manual.",
           "• Membersihkan cache memori setiap 15 menit",
           "• Berjalan otomatis setelah reboot",
           "• Mengirim notifikasi tentang memori bebas",
           "Periksa timer:", "Jalankan pembersihan secara manual:", "Lihat log:"),
    "zh_CN": ("cacheclean — 信息",
              "在后台运行，无需手动启动任何东西。",
              "• 每 15 分钟清理一次内存缓存",
              "• 重启后自动启动",
              "• 发送可用内存通知",
              "检查定时器：", "手动运行清理：", "查看日志："),
    "hi": ("cacheclean — जानकारी",
           "बैकग्राउंड में चलता है, कुछ भी हाथ से शुरू करने की ज़रूरत नहीं।",
           "• हर 15 मिनट में मेमोरी कैश साफ़ करता है",
           "• रीबूट के बाद अपने-आप शुरू हो जाता है",
           "• खाली मेमोरी की सूचनाएँ भेजता है",
           "टाइमर जाँचें:", "सफ़ाई हाथ से चलाएँ:", "लॉग देखें:"),
    "ko": ("cacheclean — 정보",
           "백그라운드에서 동작하므로 직접 실행할 필요가 없습니다.",
           "• 15분마다 메모리 캐시를 정리합니다",
           "• 재부팅 후 자동으로 시작됩니다",
           "• 여유 메모리에 대한 알림을 보냅니다",
           "타이머 확인:", "수동으로 정리 실행:", "로그 보기:"),
    "tr": ("cacheclean — bilgi",
           "Arka planda çalışır, elle bir şey başlatmanız gerekmez.",
           "• Bellek önbelleğini her 15 dakikada bir temizler",
           "• Yeniden başlatmadan sonra otomatik başlar",
           "• Boş bellek hakkında bildirim gönderir",
           "Zamanlayıcıyı kontrol et:", "Temizliği elle çalıştır:", "Günlüğü görüntüle:"),
    "ja": ("cacheclean — 情報",
           "バックグラウンドで動作するため、手動で起動する必要はありません。",
           "• 15分ごとにメモリキャッシュを消去します",
           "• 再起動後に自動で起動します",
           "• 空きメモリについて通知します",
           "タイマーを確認：", "手動でクリーニングを実行：", "ログを表示："),
}
_CC_TX = {code: dict(zip(_CC_KEYS, row)) for code, row in _CC_TX_ROWS.items()}
_CC_TITLE_FONT = "Ubuntu Bold, DejaVu Sans Bold, Sans Bold 28"
_CC_TITLE_TEXT = "cacheclean"
_CC_GRADIENT_STOPS = [
    (0.00, (0xa8 / 255, 0x55 / 255, 0xf7 / 255)),
    (0.25, (0xba / 255, 0x5c / 255, 0xc0 / 255)),
    (0.50, (0xd0 / 255, 0x64 / 255, 0x86 / 255)),
    (0.75, (0xe4 / 255, 0x6b / 255, 0x50 / 255)),
    (1.00, (0xf9 / 255, 0x73 / 255, 0x16 / 255)),
]


def _cc_tx(key):
    lang = load_lang()
    return _CC_TX.get(lang, _CC_TX["ru"]).get(key) or _CC_TX["ru"][key]


def _cc_build_text():
    return (
        _cc_tx("intro") + "\n\n"
        + _cc_tx("b1") + "\n"
        + _cc_tx("b2") + "\n"
        + _cc_tx("b3") + "\n\n"
        + _cc_tx("t_timer") + "\n"
        + "systemctl list-timers cacheclean.timer\n\n"
        + _cc_tx("t_manual") + "\n"
        + "sudo systemctl start cacheclean.service\n\n"
        + _cc_tx("t_log") + "\n"
        + "journalctl -u cacheclean.service -n 30 --no-pager"
    )


def _cc_make_gradient_title():
    if PangoCairo is None:
        lbl = Gtk.Label()
        lbl.set_markup(f"<b><span size='x-large'>{_CC_TITLE_TEXT}</span></b>")
        return lbl

    area = Gtk.DrawingArea()
    area.set_halign(Gtk.Align.CENTER)
    font = Pango.FontDescription(_CC_TITLE_FONT)
    probe = area.create_pango_layout(_CC_TITLE_TEXT)
    probe.set_font_description(font)
    w, h = probe.get_pixel_size()
    area.set_content_width(w + 4)
    area.set_content_height(h + 6)

    def on_draw(_widget, cr, width, height):
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(font)
        layout.set_text(_CC_TITLE_TEXT, -1)
        tw, th = layout.get_pixel_size()
        x = (width - tw) / 2
        y = (height - th) / 2
        grad = cairo.LinearGradient(x, 0, x + tw, 0)
        for pos, (r, g, b) in _CC_GRADIENT_STOPS:
            grad.add_color_stop_rgb(pos, r, g, b)
        cr.move_to(x, y)
        PangoCairo.layout_path(cr, layout)
        cr.set_source(grad)
        cr.fill()

    area.set_draw_func(on_draw)
    return area


class CacheCleanView(Gtk.Box):
    """Embedded CacheClean info view (integrated from about.sh)."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, hexpand=True, vexpand=True)
        vbox = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=15,
            margin_top=24,
            margin_bottom=24,
            margin_start=24,
            margin_end=24,
            halign=Gtk.Align.CENTER,
        )
        icon_path = "/usr/share/icons/cacheclean.png"
        if os.path.isfile(icon_path):
            try:
                orig_pb = GdkPixbuf.Pixbuf.new_from_file(icon_path)
                icon_area = Gtk.DrawingArea()
                icon_area.set_content_width(96)
                icon_area.set_content_height(96)
                icon_area.set_halign(Gtk.Align.CENTER)

                def _draw_icon(_w, cr, width, height, pb=orig_pb):
                    pw, ph = pb.get_width(), pb.get_height()
                    if pw <= 0 or ph <= 0:
                        return
                    s = min(width / pw, height / ph)
                    cr.save()
                    cr.translate((width - pw * s) / 2, (height - ph * s) / 2)
                    cr.scale(s, s)
                    Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
                    cr.get_source().set_filter(cairo.FILTER_NEAREST)
                    cr.paint()
                    cr.restore()

                icon_area.set_draw_func(_draw_icon)
                vbox.append(icon_area)
            except Exception as e:
                print(f"Ошибка загрузки иконки: {e}")

        vbox.append(_cc_make_gradient_title())

        label = Gtk.Label(label=_cc_build_text(), selectable=True, wrap=True,
                          max_width_chars=52, xalign=0, halign=Gtk.Align.START)
        vbox.append(label)

        clamp = Adw.Clamp(maximum_size=640, child=vbox)
        scroll = Gtk.ScrolledWindow(hexpand=True, vexpand=True, child=clamp)
        self.append(scroll)


PANELS = [("Wi-Fi", "network-wireless", p_wifi), ("Network", "network-wired", p_network),
          ("Bluetooth", "bluetooth-active", p_bluetooth), ("Displays", "video-display", p_displays),
          ("Sound", "audio-volume-high", p_sound), ("Power", "battery", p_power),
          ("Multitasking", "view-grid", p_multitasking),
          ("Appearance", "preferences-desktop-appearance", p_appearance),
          ("Apps", "view-app-grid", p_apps),
          ("Notifications", "preferences-system-notifications", p_notifications),
          ("Search", "system-search", p_search), ("Accounts", "avatar-default", p_accounts),
          ("Sharing", "folder-publicshare", p_sharing), ("Wellbeing", "preferences-system-time", p_wellbeing),
          ("Mouse & Touchpad", "input-mouse", p_mouse), ("Keyboard", "input-keyboard", p_keyboard),
          ("Color Management", "preferences-color", p_color), ("Printers", "printer", p_printers),
          ("Accessibility", "preferences-desktop-accessibility", p_access),
          ("Privacy & Security", "security-high", p_privacy), ("System", "preferences-system", p_system),
          ("EasyHelp", "/usr/share/ksnip_20261111-174102-removebg-preview.png", None),
          ("Tweaks", "/usr/share/ksnip_20261111-110114-removebg-preview.png", None),
          ("CacheClean", "/usr/share/icons/cacheclean.png", None)]

CSS = """
* { font-family: 'Pixelify Sans', 'Unifont', sans-serif; border-radius: 0; }
headerbar, .sidebar-box { background-image: linear-gradient(160deg, alpha(#7e22ce,.35), alpha(#c2410c,.25)); }
.sidebar-box list { background: transparent; }
.sidebar-box row:selected, button.suggested-action, switch:checked, scale highlight {
  background-image: linear-gradient(to right, #c2410c, #7e22ce); color: white; }
.light { background: #f3eefc; } .dark { background: #181326; } .bar { background: #8f88a6; }
.acc { background-image: linear-gradient(to right, #c2410c, #7e22ce); }
togglebutton:checked, button.toggle:checked { box-shadow: inset 0 0 0 3px #a855f7; }
button.swatch { border-radius: 50%; min-width: 24px; min-height: 24px; padding: 0; }
button.swatch.blue { background: #3584e4; }
button.swatch.teal { background: #2190a4; }
button.swatch.green { background: #3a944a; }
button.swatch.yellow { background: #c88800; }
button.swatch.orange { background: #ed5b00; }
button.swatch.red { background: #e62d42; }
button.swatch.pink { background: #d56199; }
button.swatch.purple { background: #9141ac; }
button.swatch.slate { background: #6f8396; }
list.boxed-list { border: 2px solid #6b21a8; box-shadow: 4px 4px 0 alpha(black,.3); }
"""


# 16x16 pixel art: R rect, C disc, L line; lowercase erases
ART = {
"network-wireless":"C8,8,8 c8,8,6 C8,9,5 c8,9,3 r0,10,16,6 R7,11,3,3",
"network-wired":"R5,1,6,4 R7,5,2,3 R2,7,12,2 R2,9,2,2 R12,9,2,2 R0,11,6,4 R10,11,6,4 r7,2,2,1",
"bluetooth-active":"R7,1,2,14 L8,1,12,4 L12,4,4,11 L4,4,12,11 L12,11,8,14",
"video-display":"R1,2,14,10 r3,4,10,6 L4,8,7,5 R7,12,2,2 R4,14,8,1",
"audio-volume-high":"R1,6,3,4 R4,5,1,6 R5,4,1,8 R6,3,1,10 R7,2,1,12 L10,5,10,10 L12,3,14,6 L14,6,14,9 L14,9,12,12",
"battery":"R1,4,13,8 r2,5,11,6 R14,6,2,4 R3,6,2,4 R6,6,2,4 R9,6,2,4",
"view-grid":"R1,1,6,6 R9,1,6,6 R1,9,6,6 R9,9,6,6 r3,3,2,2 r11,3,2,2 r3,11,2,2 r11,11,2,2",
"preferences-desktop-appearance":"R10,1,4,3 L11,3,7,8 L12,4,8,9 C5,11,3 R1,13,4,2",
"view-app-grid":"R1,1,3,3 R6,1,3,3 R11,1,3,3 R1,6,3,3 R6,6,3,3 R11,6,3,3 R1,11,3,3 R6,11,3,3 R11,11,3,3",
"preferences-system-notifications":"C8,6,5 R3,6,11,6 R1,12,15,1 R7,14,3,2",
"system-search":"C6,6,6 c6,6,3 L10,10,14,14 L11,10,15,14",
"goa-panel":"C8,8,8 c8,8,6 C8,8,3 c8,8,1 R10,8,2,3 r12,11,4,3",
"avatar-default":"C8,5,3 R4,9,8,5 R3,11,10,4",
"folder-publicshare":"R1,3,6,2 R1,5,14,9 c8,8,1 r6,10,5,3",
"preferences-system-time":"C8,8,8 c8,8,6 R7,4,2,5 R8,7,4,2",
"input-mouse":"C8,6,5 C8,10,5 R3,6,11,5 r8,1,1,6 r3,7,11,1 R7,3,2,3",
"input-keyboard":"R0,4,16,9 r2,6,2,2 r5,6,2,2 r8,6,2,2 r11,6,2,2 r4,10,8,1",
"preferences-color":"C8,8,8 c5,5,2 c11,5,1 c4,10,1 c11,11,3",
"printer":"R4,1,8,4 R1,5,14,7 r3,6,2,1 r4,9,8,3 R5,10,6,5 r6,11,4,1 r6,13,4,1",
"preferences-desktop-accessibility":"C8,2,2 R1,5,15,2 R6,7,4,4 L6,10,4,15 L10,10,12,15",
"security-high":"R2,2,13,6 R3,8,11,3 R5,11,7,2 R7,13,3,2 L5,7,7,9 r5,7,1,1 r6,8,2,1 r8,7,1,1 r9,6,1,1 r10,5,1,1",
"preferences-system":"C8,8,6 R6,0,4,16 R0,6,16,4 c8,8,3",
"go-next":"L5,2,10,7 L10,8,5,13","go-up":"L2,10,7,5 L8,5,13,10","go-down":"L2,5,7,10 L8,10,13,5",
"pan-down":"R3,6,10,1 R4,7,8,1 R5,8,6,1 R6,9,4,1 R7,10,2,1",
"image-remove":"L3,3,11,11 L11,3,3,11",
"user-trash":"R6,1,4,2 R2,3,12,2 R3,6,10,9 r5,7,1,6 r8,7,1,6 r11,7,1,6",
"object-select":"L2,8,6,12 L6,12,13,4","edit-clear":"R4,3,11,10 L1,8,4,5 L1,8,4,11 r6,6,1,1 r8,8,1,1 r10,6,1,1 r10,10,1,1 r6,10,1,1",
}


def pixels(spec):
    px = set()
    for op in spec.split():
        k, a = op[0], [int(v) for v in op[1:].split(",")]
        if k in "Rr":
            new = {(x, y) for x in range(a[0], a[0] + a[2]) for y in range(a[1], a[1] + a[3])}
        elif k in "Cc":
            new = {(x, y) for x in range(16) for y in range(16) if (x - a[0]) ** 2 + (y - a[1]) ** 2 < a[2] ** 2 + 1}
        else:
            x0, y0, x1, y1 = a
            n = max(abs(x1 - x0), abs(y1 - y0)) or 1
            new = {(round(x0 + (x1 - x0) * i / n) + d, round(y0 + (y1 - y0) * i / n)) for i in range(n + 1) for d in (0, 1)}
        px = px | new if k.isupper() else px - new
    return {(x, y) for x, y in px if 0 <= x < 16 and 0 <= y < 16}


def window_glyph(name):
    """64x64 RGBA of a window button glyph; coordinates are in 16ths."""
    star = [(2, 2), (5, 4), (8, 4.3), (11, 4), (14, 2), (12, 5), (11.7, 8), (12, 11),
            (14, 14), (11, 12), (8, 11.7), (5, 12), (2, 14), (4, 11), (4.3, 8), (4, 5)]

    def near(x, y, ax, ay, bx, by):
        dx, dy = bx - ax, by - ay
        t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
        return (x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2 <= 0.65 ** 2

    def inside(x, y):
        if name == "window-close":
            edges = zip(star, star[1:] + star[:1])
            return sum((ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay)
                       for (ax, ay), (bx, by) in edges) % 2 == 1
        end, tip = (5.5, 10.5) if name == "window-minimize" else (10.5, 5.5)
        return near(x, y, 3, end, 8, tip) or near(x, y, 8, tip, 13, end)

    return bytes(v for j in range(64) for i in range(64)
                 for v in (255, 255, 255, 255 if inside((i + .5) / 4, (j + .5) / 4) else 0))


def install_icons(dark=True):
    theme_name = "PixiumPixelDark" if dark else "PixiumPixelLight"
    base = Path(GLib.get_user_cache_dir()) / "pixium-settings" / "icons"
    theme_dir = base / theme_name
    out = theme_dir / "64x64" / "apps"
    out.mkdir(parents=True, exist_ok=True)
    cfg = Gtk.Settings.get_default()
    old = cfg.get_property("gtk-icon-theme-name")
    parents = "Adwaita,hicolor" if old in ("PixiumPixel", "PixiumPixelDark", "PixiumPixelLight", "Adwaita") else old + ",Adwaita,hicolor"
    (theme_dir / "index.theme").write_text(
        f"[Icon Theme]\nName={theme_name}\nInherits={parents}\nDirectories=64x64/apps\n\n"
        "[64x64/apps]\nSize=16\nMinSize=8\nMaxSize=512\nType=Scalable\n")
    fill = bytes((255, 255, 255, 255) if dark else (0, 0, 0, 255))
    for name, spec in ART.items():
        px, data = pixels(spec), bytearray(64 * 64 * 4)
        for x, y in px:
            for j in range(4):
                for i in range(4):
                    p = ((y * 4 + j) * 64 + x * 4 + i) * 4
                    data[p:p + 4] = fill
        Gdk.MemoryTexture.new(64, 64, Gdk.MemoryFormat.R8G8B8A8, GLib.Bytes.new(bytes(data)),
                              256).save_to_png(str(out / f"{name}-symbolic.png"))
    for name in ("window-minimize", "window-maximize", "window-restore", "window-close"):
        Gdk.MemoryTexture.new(64, 64, Gdk.MemoryFormat.R8G8B8A8, GLib.Bytes.new(window_glyph(name)),
                              256).save_to_png(str(out / f"{name}-symbolic.png"))
    Gtk.IconTheme.get_for_display(Gdk.Display.get_default()).add_search_path(str(base))
    cfg.set_property("gtk-icon-theme-name", theme_name)


def palette(dark):
    bg, fg, bar, card = (("#181326", "#e8e3f3", "#1e182f", "#2a2142") if dark
                         else ("#f6f3fb", "#241c3a", "#ece7f6", "#ffffff"))
    names = {"window_bg": bg, "view_bg": bg, "window_fg": fg, "view_fg": fg, "headerbar_fg": fg,
             "headerbar_bg": bar, "card_bg": card, "popover_bg": card, "dialog_bg": card,
             "card_fg": fg, "popover_fg": fg, "dialog_fg": fg, "accent_bg": "#7e22ce"}
    surfaces = (f"window.background {{ background-color: {bg}; color: {fg}; }}\n"
                f"headerbar {{ background-color: {bar}; color: {fg}; }}\n"
                f"list.boxed-list, popover > contents {{ background-color: {card}; color: {fg}; }}\n")
    surfaces += ("popover, popover.background { background: transparent; box-shadow: none; }\n"
                 "popover > contents { border: 1px solid alpha(#a855f7, .5); box-shadow: none; }\n")
    edge, shade = ("#4a3d6e", "#0d0916") if dark else ("#b5a6d6", "#d6cde8")
    tint = "brightness(0) invert(0.9)" if dark else "brightness(0) invert(0.15)"
    surfaces += (
        "windowcontrols { border-spacing: 5px; }\n"
        f"windowcontrols > button {{ min-width: 32px; min-height: 36px; padding: 0; margin: 0;"
        f" background: {card}; border: 2px solid {edge}; box-shadow: 2px 2px 0 {shade}; }}\n"
        "windowcontrols > button > image { min-width: 24px; min-height: 24px; padding: 0;"
        f" border-radius: 50%; background: alpha({fg}, .1); -gtk-icon-size: 16px; -gtk-icon-filter: {tint}; }}\n"
        # hover, as in the reference video: the fill turns purple; border and shadow stay
        "windowcontrols > button { transition: background-color 150ms; }\n"
        f"windowcontrols > button:hover {{ background: {'#34285a' if dark else '#ece4fa'}; }}\n"
        f"windowcontrols > button:hover > image {{ background: alpha({fg}, .15); }}\n")
    swatch_ring = "white" if dark else "black"
    return surfaces + "".join(f"@define-color {k}_color {v};\n" for k, v in names.items()) + (
        ".sidebar-box { background-color: @headerbar_bg_color; }\n"
        f"button.swatch:checked {{ box-shadow: 0 0 0 2px {bg}, 0 0 0 5px {swatch_ring}; }}\n"
        "row:selected image, button.suggested-action image { -gtk-icon-filter: brightness(0) invert(1); }\n"
        "image.custom-tab-icon, row:selected image.custom-tab-icon { -gtk-icon-filter: none; }\n")


def speaker(n):
    try:
        GLib.spawn_async(["speaker-test", "-c", "2", "-t", "wav", "-s", str(n)], flags=GLib.SpawnFlags.SEARCH_PATH)
    except GLib.Error as e:
        print(e)


class Window(Adw.ApplicationWindow):
    def __init__(self, app, current=0):
        super().__init__(application=app, title=_("Settings"), default_width=980, default_height=700)
        self.stack = Gtk.Stack(hexpand=True)
        self.side = Gtk.ListBox()
        for name, icon, _build in PANELS:
            box = Gtk.Box(spacing=12, margin_top=9, margin_bottom=9, margin_start=6)
            if icon.startswith("/"):
                img = Gtk.Image.new_from_file(icon)
                img.set_pixel_size(18)
                img.add_css_class("custom-tab-icon")
                box.append(img)
            else:
                box.append(Gtk.Image(icon_name=icon + "-symbolic"))
            label_text = name if name in ("EasyHelp", "Tweaks", "CacheClean") else _(name)
            box.append(Gtk.Label(label=label_text, xalign=0))
            self.side.append(box)
        search = Gtk.SearchEntry(margin_start=6, margin_end=6, placeholder_text=_("Search"))
        search.connect("search-changed", lambda w: self.side.invalidate_filter())
        self.side.set_filter_func(
            lambda r: search.get_text().lower() in (
                PANELS[r.get_index()][0] if PANELS[r.get_index()][0] in ("EasyHelp", "Tweaks", "CacheClean")
                else _(PANELS[r.get_index()][0])
            ).lower())
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, css_classes=["sidebar-box"])
        codes = list(LANGS)
        lang = Gtk.DropDown.new_from_strings(list(LANGS.values()))
        if load_lang() in codes:
            lang.set_selected(codes.index(load_lang()))
        lang.connect("notify::selected", lambda w, p: GLib.idle_add(app.change, codes[w.get_selected()]))
        head = Adw.HeaderBar(show_end_title_buttons=False,
                             title_widget=Gtk.Label(label=_("Settings")))
        for w in (head, search, Gtk.ScrolledWindow(vexpand=True, child=self.side), lang):
            left.append(w)
        left.set_size_request(260, -1)
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        self.title = Gtk.Label()
        right.append(Adw.HeaderBar(title_widget=self.title))
        right.append(self.stack)
        self.stack.set_vexpand(True)
        root = Gtk.Box()
        root.append(left)
        root.append(right)
        self.set_content(root)
        self._eh_view = None
        self._pt_view = None
        self._cc_view = None
        self.connect("close-request", lambda *_a: (self._shutdown_subapps(), False)[1])
        self.side.connect("row-selected", self.show_panel)
        self.side.select_row(self.side.get_row_at_index(current))

    def _shutdown_subapps(self):
        if getattr(self, "_eh_view", None) is not None:
            self._eh_view.shutdown()

    def show_panel(self, _list, row):
        if not row:
            return
        name, _icon, build = PANELS[row.get_index()]
        if name == "EasyHelp":
            if self._eh_view is None:
                self._eh_view = EasyHelperView()
                self.stack.add_named(self._eh_view, name)
            self.stack.set_visible_child(self._eh_view)
            self.title.set_label("EasyHelp")
            return
        if name == "Tweaks":
            if self._pt_view is None:
                self._pt_view = TweaksView(self)
                self.stack.add_named(self._pt_view, name)
            self.stack.set_visible_child(self._pt_view)
            self.title.set_label("Tweaks")
            return
        if name == "CacheClean":
            if self._cc_view is None:
                self._cc_view = CacheCleanView()
                self.stack.add_named(self._cc_view, name)
            self.stack.set_visible_child(self._cc_view)
            self.title.set_label("CacheClean")
            return
        old = self.stack.get_child_by_name(name)
        if old:
            self.stack.remove(old)
        page = Adw.PreferencesPage()
        try:
            merged = {}
            for title, rows in build() + extra(name) + more(name) + later(name):
                merged.setdefault(title, []).extend(filter(None, rows))
            for title, rows in merged.items():
                if not rows:
                    continue
                group = Adw.PreferencesGroup(title=GLib.markup_escape_text(_(title)))
                for r in rows:
                    group.add(r)
                page.add(group)
        except Exception as e:
            group = Adw.PreferencesGroup()
            group.add(name_row(str(e)))
            page.add(group)
        self.stack.add_named(page, name)
        self.stack.set_visible_child(page)
        self.title.set_label(_(name))


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id="org.pixium.Settings")

    def do_activate(self):
        cur = load_lang()
        set_lang(cur)
        _eh_set_lang(cur)
        _pt_set_lang(_pt_map_lang(cur))
        if not getattr(self, "css", None):
            _eh_register_local_fonts()
            _pt_register_local_fonts()
            self.css = Gtk.CssProvider()
            self.sub_css = Gtk.CssProvider()
            self.watch_theme()
            # above USER priority, so ~/.config/gtk-4.0/gtk.css cannot keep the app light
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), self.css,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), self.sub_css,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_USER + 2)
        (self.props.active_window or Window(self)).present()

    def sync_gtk_theme(self, iface, _key):
        # older GTK3 apps follow gtk-theme, not color-scheme
        if iface.get_string("gtk-theme") in ("Adwaita", "Adwaita-dark"):
            dark = iface.get_string("color-scheme") == "prefer-dark"
            iface.set_string("gtk-theme", "Adwaita-dark" if dark else "Adwaita")

    def watch_theme(self):
        sm = Adw.StyleManager.get_default()
        source = Gio.SettingsSchemaSource.get_default()
        schema = source and source.lookup("org.gnome.desktop.interface", True)
        self.iface = Gio.Settings.new("org.gnome.desktop.interface") if schema else None
        busy = []

        def load(*_a):
            if busy:
                return
            busy.append(True)
            dark = True  # default when the system setting cannot be read
            if self.iface and os.geteuid() != 0 and schema.has_key("color-scheme"):
                dark = self.iface.get_string("color-scheme") == "prefer-dark"
            sm.set_color_scheme(Adw.ColorScheme.FORCE_DARK if dark else Adw.ColorScheme.FORCE_LIGHT)
            install_icons(dark)
            self.css.load_from_data((palette(dark) + CSS).encode())
            self.sub_css.load_from_data(_build_subapp_css(dark).encode())
            busy.clear()

        if self.iface:
            self.iface.connect("changed::color-scheme", load)
            self.iface.connect("changed::color-scheme", self.sync_gtk_theme)
        sm.connect("notify::dark", load)
        load()

    def change(self, code):
        old = self.props.active_window
        current = old.side.get_selected_row().get_index()
        CONF.write_text(json.dumps({"lang": code}))
        set_lang(code)
        _eh_set_lang(code)
        _pt_set_lang(_pt_map_lang(code))
        old._shutdown_subapps()
        Window(self, current).present()
        old.destroy()
        return False


if __name__ == "__main__":
    if "--share" in sys.argv:
        sys.exit(serve())
    if "--uninstall-helper" in sys.argv and core is not None:
        if os.path.exists(core.HELPER_PATH):
            res = core.run_root([{"op": "uninstall_helper"}])
            ok, msg = core.summarize(res)
            print("Помощник удалён." if ok else f"Ошибка: {msg}")
            sys.exit(0 if ok else 1)
        print("Помощник не установлен.")
        sys.exit(0)
    locale.setlocale(locale.LC_ALL, "")
    App().run(None)
