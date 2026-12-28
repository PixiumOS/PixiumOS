"""Обёртки над системной и сессионной шинами D-Bus."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
from gi.repository import GLib, Gio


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


def sbus(name, path, iface, method, sig=None, *args):
    r = Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(
        name, path, iface, method, GLib.Variant(sig, args) if sig else None, None, 0, 30000, None).unpack()
    return r[0] if len(r) == 1 else r
