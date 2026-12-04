"""Связь с графическим сеансом: окружение дисплея, запуск окна предупреждения отдельным процессом, notify-send."""
import json
import os
import shutil
import subprocess

from pixium_defender_config import LAUNCHER
from pixium_defender_utils import clean
from pixium_defender_i18n import tx


def gui_env():
    """Окружение с DISPLAY/WAYLAND/DBUS из пользовательского systemd — нужно фоновой службе для показа окон."""
    env = dict(os.environ)
    env.setdefault("XDG_RUNTIME_DIR", "/run/user/%d" % os.getuid())
    try:
        out = subprocess.run(["systemctl", "--user", "show-environment"], capture_output=True, text=True,
                             timeout=5, env=env).stdout
    except (OSError, subprocess.SubprocessError):
        out = ""
    for line in out.splitlines():
        k, _, v = line.partition("=")
        if k in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS"):
            env[k] = v[2:-1] if v.startswith("$'") else v
    return env


def has_display(env):
    return bool(env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"))


def alert_process(f, env, index=1, total=1):
    """Открывает окно предупреждения в отдельном процессе (команда __alert)."""
    payload = json.dumps(dict(f, index=index, total=total))
    return subprocess.Popen(["/usr/bin/env", "bash", LAUNCHER, "__alert", payload], env=env)


def notify(env, f):
    """Системное уведомление через notify-send, если оно есть."""
    if shutil.which("notify-send"):
        try:
            subprocess.run(["notify-send", "-u", "critical" if f["level"] >= 3 else "normal", "-a", "Pixium Defender",
                            "Pixium Defender: " + tx("lv%d" % f["level"]), clean(f["path"])], env=env, timeout=5)
        except (OSError, subprocess.SubprocessError):
            pass
