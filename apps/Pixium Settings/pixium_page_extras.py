"""Дополнительные группы и строки, добавляемые на страницы настроек."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import os
import re
import shutil
import subprocess
import zoneinfo
from pathlib import Path
from gi.repository import Adw, GLib, Gio, Gtk
from pixium_i18n import _
from pixium_utils import read, settings
from pixium_constants import D, NM, NMP, TD
from pixium_dbus import dbus, prop, set_prop
from pixium_backend import ntp_on, timezone
from pixium_widgets import button, choice, combo, dswitch, form, list_switch, switch
from pixium_page_sound import balance_row, profile_rows, volume_levels
from pixium_page_power import chart_row
from pixium_page_appearance import wallpaper_row
from pixium_page_input import mouse_test, xkb
from pixium_shortcuts import reset_shortcuts, shortcuts_window
from pixium_sharing import sharing_rows


def proxy_form(row):
    s = settings("org.gnome.system.proxy.http", "host")
    if s:
        form(row.get_root(), "HTTP Proxy", [("Address", s.get_string("host")), ("Port", str(s.get_int("port")))],
             lambda h, p: (s.set_string("host", h), s.set_int("port", int(p) if p.isdigit() else 0)))


# Набор дополнительных переключателей по разделам.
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


# Дополнительные группы для указанной панели.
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


def overview_row():
    s = settings("org.gnome.mutter", "overlay-key")
    if not s:
        return None
    r = Adw.SwitchRow(title=_("Overview Shortcut"), active=bool(s.get_string("overlay-key")))
    r.connect("notify::active", lambda w, p: s.set_string("overlay-key", "Super_L" if w.get_active() else ""))
    return r


# Группы, добавляемые на страницу после основных.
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
