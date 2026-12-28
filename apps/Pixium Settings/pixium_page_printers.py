"""Страница Printers (CUPS)."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import ctypes
import re
from pixium_i18n import _
from pixium_constants import PK
from pixium_dbus import dbus
from pixium_widgets import button, form, task


# ── printers (libcups to list, cups-pk-helper to change) ─────────────
# Список принтеров через libcups (ctypes).
def printers():
    class Opt(ctypes.Structure):
        _fields_ = [("name", ctypes.c_char_p), ("value", ctypes.c_char_p)]

    class Dest(ctypes.Structure):
        _fields_ = [("name", ctypes.c_char_p), ("instance", ctypes.c_char_p), ("default", ctypes.c_int),
                    ("n", ctypes.c_int), ("options", ctypes.POINTER(Opt))]

    cups = ctypes.CDLL("libcups.so.2")
    ptr = ctypes.POINTER(Dest)()
    count = cups.cupsGetDests(ctypes.byref(ptr))
    found = [(ptr[i].name.decode(), {ptr[i].options[j].name: ptr[i].options[j].value.decode()
              for j in range(ptr[i].n)}.get(b"device-uri", "")) for i in range(count)]
    cups.cupsFreeDests(count, ptr)
    return found


def pk(method, sig, *args):
    r = dbus(PK, "/", PK, method, sig, *args)
    err = r if isinstance(r, str) else r[0]
    if err:
        raise RuntimeError(err)
    return r


def add_printer(row, uri="ipp://"):
    win = row.get_root()

    def done(name, address):
        def apply():
            n = re.sub(r"[^\w-]", "_", name) or "Printer"
            pk("PrinterAdd", "(sssss)", n, address, "everywhere", name, "")
            pk("PrinterSetEnabled", "(sb)", n, True)
            pk("PrinterSetAcceptJobs", "(sb)", n, True)

        task(win, apply)

    form(win, "Add Printer…", [("Name", "Printer"), ("Address", uri)], done)


def edit_printer(row, name, address):
    win = row.get_root()

    def done(new, default):
        def apply():
            if new != address:
                pk("PrinterSetUri", "(ss)", name, new)
            if default:
                pk("PrinterSetDefault", "(s)", name)

        task(win, apply)

    form(win, name, [("Address", address), ("Default", False)], done,
         lambda: form(win, f"{_('Remove')}: {name}", [], lambda: task(win, lambda: pk("PrinterDelete", "(s)", name) and None)))


def p_printers():
    rows = [button(n, lambda r, n=n, a=a: edit_printer(r, n, a), a) for n, a in printers()]
    rows += [button(u, lambda r, a=u: add_printer(r, a)) for u in FOUND]
    return [("Printers", rows + [button("Search", find_printers), button("Add Printer…", add_printer)])]

FOUND = []


def find_printers(row):
    def search():
        reply = pk("DevicesGet", "(iiasas)", 8, 0, [], [])
        FOUND[:] = sorted({v for k, v in reply[1].items() if k.startswith("device-uri") and "://" in v})

    task(row.get_root(), search)
