"""Системный бэкенд: run(), звук через libpulse и запросы к службам вместо внешних команд."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import ctypes
import json
import os
import re
import secrets
import sys
import time
from pathlib import Path
from gi.repository import GLib
from pixium_utils import read
from pixium_constants import PP, TD
from pixium_dbus import prop, set_prop


# Единая точка для «командных» запросов: pactl уходит в libpulse, остальное в native().
def run(*cmd):
    """Command-style requests, answered by libraries and system services."""
    try:
        return pulse(cmd[1:]) if cmd[0] == "pactl" else native(cmd)
    except Exception:
        return ""


# ── sound through libpulse itself, no command-line tool ──────────────
# Замена pactl: те же аргументы, но прямые вызовы libpulse.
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


# Замена внешних команд обращениями к D-Bus и системным файлам.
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
