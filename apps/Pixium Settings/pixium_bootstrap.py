"""Базовые импорты, версии GI и сброс прав root (выполняется до всего остального)."""


#!/usr/bin/env python3
"""Pixium Settings: a lightweight GTK4 settings app for PixiumOSGNOME."""

import grp, signal, zoneinfo, ctypes, datetime, html, http.server, io, math, secrets, socket, sys, time, urllib.parse

import cairo, getpass, gettext, json, locale, os, platform, pwd, re, shutil, subprocess, threading

from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")

gi.require_version("Adw", "1")

import os

os.environ.pop("GTK_THEME", None)  # a forced theme would block dark mode


def leave_root():
    """Under sudo, desktop settings are unreachable: continue as the user who ran sudo."""
    import pwd
    from pathlib import Path
    uid = int(os.environ.get("SUDO_UID") or os.environ.get("PKEXEC_UID") or 0)
    if os.geteuid() != 0 or not uid:
        return
    u, run_dir = pwd.getpwuid(uid), f"/run/user/{uid}"
    # earlier sudo runs may have left root-owned files in the user's home
    for name in (".cache/pixium-settings", ".cache/dconf", ".config/dconf", ".config/pixium-settings.json"):
        top = Path(u.pw_dir) / name
        if top.exists() and top.resolve() == top:
            for item in (top, *top.rglob("*")):
                os.lchown(item, uid, u.pw_gid)
    os.initgroups(u.pw_name, u.pw_gid)
    os.setgid(u.pw_gid)
    os.setuid(uid)
    os.environ.update(HOME=u.pw_dir, USER=u.pw_name, LOGNAME=u.pw_name, XDG_RUNTIME_DIR=run_dir,
                      DBUS_SESSION_BUS_ADDRESS=f"unix:path={run_dir}/bus")
    for key in ("XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
        os.environ.pop(key, None)
    os.environ.setdefault("XDG_CURRENT_DESKTOP", "GNOME")
    if os.path.exists(run_dir + "/wayland-0"):
        os.environ.setdefault("WAYLAND_DISPLAY", "wayland-0")

leave_root()

gi.require_version("GdkPixbuf", "2.0")

from gi.repository import GdkPixbuf, Adw, Gdk, Gio, GLib, Gtk

import ast, glob, hashlib

import xml.etree.ElementTree as ET

from string import Template

try:
    gi.require_version("Vte", "3.91")
    from gi.repository import Pango, Vte
except (ValueError, ImportError):
    from gi.repository import Pango
    Vte = None

try:
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import PangoCairo
except (ValueError, ImportError):
    PangoCairo = None
