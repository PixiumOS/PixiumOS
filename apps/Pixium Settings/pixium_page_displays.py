"""Страница Displays: разрешение, частота и масштаб через Mutter."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
from gi.repository import GLib, Gio
from pixium_widgets import choice, switch


# ── Wi-Fi ────────────────────────────────────────────────────────────




# ── Displays (Mutter DBus, the interface GNOME Settings uses) ────────
def mutter(method, args=None):
    name = "org.gnome.Mutter.DisplayConfig"
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    return bus.call_sync(name, "/org/gnome/Mutter/DisplayConfig", name, method, args, None, 0, 10000, None)


# Применяет новый режим одного монитора, сохраняя конфигурацию остальных.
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
