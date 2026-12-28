"""Страница Sound: устройства, громкость, профили и баланс."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import json
import re
from gi.repository import GLib
from pixium_constants import D
from pixium_backend import run
from pixium_widgets import button, choice, scale_row, switch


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


def balance_row():
    v = [int(x) for x in re.findall(r"(\d+)%", run("pactl", "get-sink-volume", "@DEFAULT_SINK@"))]
    if len(v) != 2 or not max(v):
        return None
    top = max(v)
    return scale_row("Balance", (v[1] - v[0]) / top, -1, 1, lambda b: run("pactl", "set-sink-volume", "@DEFAULT_SINK@",
         f"{round(top * min(1, 1 - b))}%", f"{round(top * min(1, 1 + b))}%"))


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


# ── remaining panels from GNOME Settings ─────────────────────────────


def volume_levels():
    try:
        streams = json.loads(run("pactl", "-f", "json", "list", "sink-inputs"))
    except ValueError:
        return []
    return [scale_row(a["properties"].get("application.name", "?"),
                      int(next(iter(a["volume"].values()))["value_percent"].strip(" %")), 0, 100,
                      lambda v, i=a["index"]: run("pactl", "set-sink-input-volume", str(i), f"{int(v)}%")) for a in streams]


def speaker(n):
    try:
        GLib.spawn_async(["speaker-test", "-c", "2", "-t", "wav", "-s", str(n)], flags=GLib.SpawnFlags.SEARCH_PATH)
    except GLib.Error as e:
        print(e)
