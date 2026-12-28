"""Страница Bluetooth (BlueZ)."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import time
from gi.repository import GLib
from pixium_i18n import _
from pixium_constants import BZ
from pixium_dbus import dbus, set_prop
from pixium_widgets import button, dswitch, task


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
