"""Уведомления, поиск, общий доступ, Wellbeing, спец. возможности и приватность."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import platform
import re
from gi.repository import Adw, Gio
from pixium_i18n import _
from pixium_utils import read
from pixium_constants import D
from pixium_widgets import combo, info, switch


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
