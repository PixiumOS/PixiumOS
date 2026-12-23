#~ pixium_defender_config.py: импорты, константы, пути
import base64, binascii, bz2, ctypes, fcntl, gzip, hashlib, io, json, lzma
import multiprocessing, os, pwd, random, re, select, shutil, signal, stat
import struct, subprocess, sys, tarfile, time, zipfile, zlib
from collections import OrderedDict

VERSION = "1.0"
SELF = sys.argv[0]
NAME = "pixium-defender"
INSTALL_DIR = "/usr/share/pixium-defender"
INSTALLED = INSTALL_DIR + "/pixium-defender.sh"
BIN_LINK = "/usr/bin/pixium-defender"
UNIT_FILE = "/etc/systemd/user/pixium-defender.service"
AUTOSTART = "/etc/xdg/autostart/pixium-defender.desktop"

HOME = os.path.expanduser("~")
USER = pwd.getpwuid(os.getuid()).pw_name


def xdg(var, default):
    return os.environ.get(var) or os.path.join(HOME, default)


CONF_DIR = os.path.join(xdg("XDG_CONFIG_HOME", ".config"), NAME)
DATA_DIR = os.path.join(xdg("XDG_DATA_HOME", ".local/share"), NAME)
STATE_DIR = os.path.join(xdg("XDG_STATE_HOME", ".local/state"), NAME)
QUAR_DIR = os.path.join(DATA_DIR, "quarantine")
# Язык общий с EasyHelper: тот же файл ~/.local/share/easyhelper/settings.json (ключ "lang")
SETTINGS = os.path.join(xdg("XDG_DATA_HOME", ".local/share"), "easyhelper", "settings.json")
ALLOW = os.path.join(CONF_DIR, "allow.json")
PENDING = os.path.join(STATE_DIR, "pending.json")
HEARTBEAT = os.path.join(STATE_DIR, "heartbeat")
LOG = os.path.join(STATE_DIR, "defender.log")

