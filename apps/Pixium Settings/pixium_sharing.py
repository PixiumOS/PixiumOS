"""Общий доступ к папкам по сети: настройки и HTTP-сервер только для чтения."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import html
import http.server
import io
import json
import os
import secrets
import signal
import socket
import subprocess
import sys
import urllib.parse
from pathlib import Path
from gi.repository import GLib, Gtk
from pixium_i18n import _
from pixium_utils import read
from pixium_widgets import button, dswitch, form, info
from pixium_page_network import network_rows, networks

# Код ниже ожидает, что __file__ указывает на файл запуска приложения.
__file__ = sys.modules["__main__"].__file__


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
