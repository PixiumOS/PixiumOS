#~ pixium_defender_notify.py: графическое окружение и уведомления
def gui_env():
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
    payload = json.dumps(dict(f, index=index, total=total))
    return subprocess.Popen(["/usr/bin/env", "bash", SELF, "__alert", payload], env=env)


def notify(env, f):
    if shutil.which("notify-send"):
        try:
            subprocess.run(["notify-send", "-u", "critical" if f["level"] >= 3 else "normal", "-a", "Pixium Defender",
                            "Pixium Defender: " + tx("lv%d" % f["level"]), clean(f["path"])], env=env, timeout=5)
        except (OSError, subprocess.SubprocessError):
            pass


