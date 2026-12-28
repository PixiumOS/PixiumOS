"""Страница System: сведения о компьютере, регион, SSH и удалённый рабочий стол."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import ctypes
import getpass
import os
import platform
import re
import time
from pathlib import Path
from gi.repository import GLib
from pixium_utils import read, settings
from pixium_constants import D, SD, SDP
from pixium_dbus import dbus, prop, sbus
from pixium_backend import gpus, run, timezone
from pixium_widgets import button, choice, combo, dswitch, form, info, switch, task


def about_rows():
    os_info = dict(re.findall(r'^(\w+)="?(.*?)"?$', read("/etc/os-release"), re.M))
    cpu = re.search(r"model name\s*:\s*(.+)", read("/proc/cpuinfo"))
    mem = re.search(r"MemTotal:\s*(\d+)", read("/proc/meminfo"))
    disks = sum(int(read(b / "size") or 0) * 512 for b in Path("/sys/block").iterdir()
                if (b / "device").exists() and read(b / "removable") != "1")
    gpu = gpus()
    dmi = "/sys/class/dmi/id/"
    return [button("Device Name", rename_device, platform.node()),
            info("Operating System", os_info.get("PRETTY_NAME")),
            info("Hardware Model", f"{read(dmi + 'sys_vendor')} {read(dmi + 'product_name')}".strip()),
            info("Processor", cpu and cpu[1]),
            info("Memory", mem and f"{int(mem[1]) / 1048576:.1f} GiB"),
            info("Graphics", ", ".join(gpu)),
            info("Disk Capacity", disks and f"{disks / 1e9:.1f} GB"),
            info("OS Type", platform.architecture()[0]),
            info("GNOME Version", run("gnome-shell", "--version").replace("GNOME Shell ", "")),
            info("Windowing System", os.environ.get("XDG_SESSION_TYPE", "").title()),
            info("Kernel Version", f"{platform.system()} {platform.release()}")]


def p_system():
    tz = timezone()
    i = D + "interface"
    return [("Region & Language", region_rows()),
            ("Date & Time", [
                             combo("Time Format", i, "clock-format", {"24h": "24-hour", "12h": "AM / PM"}),
                             switch("Week Day", i, "clock-show-weekday"),
                             switch("Seconds", i, "clock-show-seconds")]),
            ("Remote Desktop", remote_rows()),
            ("Secure Shell", [ssh_row()]),
            ("About", about_rows())]


def rename_device(row):
    win = row.get_root()
    form(win, "Device Name", [("Name", platform.node())],
         lambda name: name and task(win, lambda: dbus("org.freedesktop.hostname1", "/org/freedesktop/hostname1",
                                           "org.freedesktop.hostname1", "SetStaticHostname", "(sb)", name, True) and None))


def region_rows():
    codes = [c.replace("utf8", "UTF-8") for c in run("locale", "-a").split() if "utf" in c.lower()]
    acc = "org.freedesktop.Accounts"
    rows = []
    try:
        user = dbus(acc, "/org/freedesktop/Accounts", acc, "FindUserById", "(x)", os.getuid())
        rows.append(choice("Language", codes, codes, prop(acc, user, acc + ".User", "Language"),
                           lambda v: dbus(acc, user, acc + ".User", "SetLanguage", "(s)", v)))
    except GLib.Error:
        pass
    s = settings("org.gnome.system.locale", "region")
    if s:
        rows.append(choice("Formats", codes, codes, s.get_string("region"), lambda v: s.set_string("region", v)))
    return rows


def unit_active(call, name):
    try:
        path = call(SD, SDP, SD + ".Manager", "GetUnit", "(s)", name)
        return call(SD, path, "org.freedesktop.DBus.Properties", "Get", "(ss)", SD + ".Unit",
                    "ActiveState") == "active"
    except GLib.Error:
        return False


def set_unit(call, name, on):
    def manager(method, sig=None, *args):
        call(SD, SDP, SD + ".Manager", method, sig, *args)

    if on:
        manager("EnableUnitFiles", "(asbb)", [name], False, True)
        manager("Reload")
        manager("StartUnit", "(ss)", name, "replace")
    else:
        manager("StopUnit", "(ss)", name, "replace")
        manager("DisableUnitFiles", "(asb)", [name], False)
        manager("Reload")


def ssh_row():
    return dswitch("Secure Shell", unit_active(dbus, "ssh.service"),
                   lambda on: set_unit(dbus, "ssh.service", on))


def make_cert(crt, key):
    """Self-signed certificate for Remote Desktop, made with the system crypto library."""
    lib, ct = ctypes.CDLL("libcrypto.so.3"), ctypes

    def c(name, *a, ptr=False):
        f = getattr(lib, name)
        f.restype = ct.c_void_p if ptr else ct.c_int
        r = f(*a)
        return ct.c_void_p(r) if ptr else r

    pkey = c("EVP_PKEY_Q_keygen", None, None, b"RSA", ct.c_size_t(2048), ptr=True)
    x = c("X509_new", ptr=True)
    c("X509_set_version", x, ct.c_long(2))
    c("ASN1_INTEGER_set", c("X509_get_serialNumber", x, ptr=True), ct.c_long(int(time.time())))
    c("X509_gmtime_adj", c("X509_getm_notBefore", x, ptr=True), ct.c_long(0), ptr=True)
    c("X509_gmtime_adj", c("X509_getm_notAfter", x, ptr=True), ct.c_long(63072000), ptr=True)
    c("X509_set_pubkey", x, pkey)
    name = c("X509_get_subject_name", x, ptr=True)
    c("X509_NAME_add_entry_by_txt", name, b"CN", 0x1001, b"pixium", -1, -1, 0)
    c("X509_set_issuer_name", x, name)
    c("X509_sign", x, pkey, c("EVP_sha256", ptr=True))
    for path, func, args in ((key, "PEM_write_bio_PrivateKey", (pkey, None, None, 0, None, None)),
                             (crt, "PEM_write_bio_X509", (x,))):
        bio = c("BIO_new_file", path.encode(), b"w", ptr=True)
        c(func, bio, *args)
        c("BIO_free", bio)
    os.chmod(key, 0o600)


def save_rdp_login(user, password):
    """Store the login in the keyring, where gnome-remote-desktop looks for it."""
    bus, root = "org.freedesktop.secrets", "/org/freedesktop/secrets"
    session = sbus(bus, root, "org.freedesktop.Secret.Service", "OpenSession", "(sv)",
                   "plain", GLib.Variant("s", ""))[1]
    value = GLib.Variant("a{sv}", {"username": GLib.Variant("s", user),
                                   "password": GLib.Variant("s", password)}).print_(False)
    item = "org.freedesktop.Secret.Item."
    attrs = {"xdg:schema": "org.gnome.RemoteDesktop.RdpCredentials"}
    sbus(bus, root + "/aliases/default", "org.freedesktop.Secret.Collection", "CreateItem",
         "(a{sv}(oayays)b)", {item + "Label": GLib.Variant("s", "GNOME Remote Desktop RDP credentials"),
                              item + "Attributes": GLib.Variant("a{ss}", attrs)},
         (session, b"", value.encode(), "text/plain"), True)


def remote_rows():
    s = settings(D + "remote-desktop.rdp", "enable")
    if not s:
        return []

    def toggle(on):
        if on:
            d = Path(GLib.get_user_data_dir()) / "gnome-remote-desktop"
            d.mkdir(parents=True, exist_ok=True)
            crt, key = str(d / "rdp-tls.crt"), str(d / "rdp-tls.key")
            if not os.path.exists(crt):
                make_cert(crt, key)
            s.set_string("tls-cert", crt)
            s.set_string("tls-key", key)
            s.set_boolean("view-only", False)
        s.set_boolean("enable", on)
        if on:
            set_unit(sbus, "gnome-remote-desktop.service", True)

    def login(row):
        win = row.get_root()
        form(win, "Remote Desktop", [("Username", getpass.getuser()), ("Password", "")],
             lambda u, p: task(win, lambda: save_rdp_login(u, p)))

    return [dswitch("Remote Desktop", s.get_boolean("enable"), toggle), button("Password", login)]
