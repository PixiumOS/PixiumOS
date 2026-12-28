"""Страницы Wi-Fi и Network: подключения, проводные сети и VPN (NetworkManager)."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import getpass
import gi
from gi.repository import Adw, GLib, Gio, Gtk
from pixium_i18n import _
from pixium_constants import NM, NMP
from pixium_dbus import dbus, prop, set_prop
from pixium_widgets import button, combo, dswitch, form, task


# ── network (NetworkManager) ─────────────────────────────────────────
def devices(kind):
    return [d for d in dbus(NM, NMP, NM, "GetDevices") if prop(NM, d, NM + ".Device", "DeviceType") == kind]


def saved():
    for c in dbus(NM, NMP + "/Settings", NM + ".Settings", "ListConnections"):
        yield c, dbus(NM, c, NM + ".Settings.Connection", "GetSettings")


# Подключение к Wi-Fi: по сохранённому профилю или с запросом пароля.
def join(row, dev, ap, ssid, sae=False):
    win = row.get_root()
    known = next((c for c, v in saved() if v["connection"]["id"] == ssid), None)
    if known:
        return task(win, lambda: dbus(NM, NMP, NM, "ActivateConnection", "(ooo)", known, dev, ap) and None)

    def done(name, password):
        conf = {}
        if ap == "/":
            conf["802-11-wireless"] = {"ssid": GLib.Variant("ay", name.encode()),
                                       "hidden": GLib.Variant("b", True)}
            conf["connection"] = {"id": GLib.Variant("s", name)}
        if password:
            conf["802-11-wireless-security"] = {"key-mgmt": GLib.Variant("s", "sae" if sae else "wpa-psk"),
                                                "psk": GLib.Variant("s", password)}
        task(win, lambda: dbus(NM, NMP, NM, "AddAndActivateConnection", "(a{sa{sv}}oo)", conf, dev, ap) and None)

    form(win, "Connect", [("Name", ssid), ("Password", "")], done)


def p_wifi():
    rows = [dswitch("Wi-Fi", prop(NM, NMP, NM, "WirelessEnabled"),
                    lambda on: set_prop(NM, NMP, NM, "WirelessEnabled", GLib.Variant("b", on)))]
    for dev in devices(2):
        seen = set()
        try:
            dbus(NM, dev, NM + ".Device.Wireless", "RequestScan", "(a{sv})", {})
        except GLib.Error:
            pass
        for ap in dbus(NM, dev, NM + ".Device.Wireless", "GetAllAccessPoints"):
            i = NM + ".AccessPoint"
            ssid = bytes(prop(NM, ap, i, "Ssid")).decode(errors="replace")
            if ssid and ssid not in seen:
                seen.add(ssid)
                rsn = prop(NM, ap, i, "RsnFlags")
                rows.append(button(ssid, lambda r, a=(dev, ap, ssid, bool(rsn & 0x400 and not rsn & 0x100)):
                                   join(r, *a), f"{prop(NM, ap, i, 'Strength')} %"))
        rows.append(button("Hidden Network", lambda r, d=dev: join(r, d, "/", "")))
    return [("Wi-Fi", rows)]


def p_network():
    wired = []
    for d in devices(1):
        wired.append(dswitch(prop(NM, d, NM + ".Device", "Interface"), prop(NM, d, NM + ".Device", "State") == 100,
                             lambda on, d=d: (dbus(NM, NMP, NM, "ActivateConnection", "(ooo)", "/", d, "/")
                                              if on else dbus(NM, d, NM + ".Device", "Disconnect")) and None))
    known = [button(v["connection"]["id"], lambda r, c=c: edit_connection(r, c)) for c, v in saved()
             if v["connection"]["type"] != "loopback"]
    proxy = combo("Network Proxy", "org.gnome.system.proxy", "mode",
                  {"none": "Disabled", "manual": "Manual", "auto": "Automatic"})
    return [("Wired", wired + [button("Add Connection…", add_wired)]), ("VPN", vpn_rows()), ("Proxy", [proxy]), ("Saved Networks", known)]


def edit_connection(row, path):
    win, iface = row.get_root(), NM + ".Settings.Connection"
    raw = Gio.bus_get_sync(Gio.BusType.SYSTEM).call_sync(
        NM, path, iface, "GetSettings", None, None, 0, 10000, None).get_child_value(0)
    conf = {}
    for i in range(raw.n_children()):
        entry = raw.get_child_value(i)
        inner = entry.get_child_value(1)
        conf[entry.get_child_value(0).get_string()] = {
            inner.get_child_value(j).get_child_value(0).get_string():
            inner.get_child_value(j).get_child_value(1).get_variant() for j in range(inner.n_children())}
    old = dbus(NM, path, iface, "GetSettings")
    name, ip4 = old["connection"]["id"], old.get("ipv4", {})
    addr = " ".join(f"{a['address']}/{a['prefix']}" for a in ip4.get("address-data", []))

    def done(new, auto, ip, gw, dns):
        def apply():
            v4 = conf.setdefault("ipv4", {})
            conf["connection"].update(id=GLib.Variant("s", new), autoconnect=GLib.Variant("b", auto))
            for key in ("addresses", "address-data", "gateway", "dns", "dns-data"):
                v4.pop(key, None)
            if ip:
                pairs = [x.partition("/") for x in ip.split()]
                v4["address-data"] = GLib.Variant("aa{sv}", [
                    {"address": GLib.Variant("s", a), "prefix": GLib.Variant("u", int(p or 24))}
                    for a, _sep, p in pairs])
                if gw:
                    v4["gateway"] = GLib.Variant("s", gw)
            if ip or ip4.get("method") == "manual":
                v4["method"] = GLib.Variant("s", "manual" if ip else "auto")
            v4["dns-data"] = GLib.Variant("as", dns.replace(",", " ").split())
            for sec in ("802-11-wireless-security", "802-1x", "wireguard", "vpn"):
                if sec in conf:  # Update() would otherwise drop the stored keys
                    conf[sec].update(nm_dicts(path, "GetSecrets", "(s)", sec).get(sec, {}))
            dbus(NM, path, iface, "Update", "(a{sa{sv}})", conf)

        task(win, apply)

    form(win, name, [("Name", name), ("Connect Automatically", bool(old["connection"].get("autoconnect", True))),
                     ("IP Address", addr), ("Gateway", ip4.get("gateway", "")),
                     ("DNS", " ".join(ip4.get("dns-data", [])))], done,
         lambda: form(win, f"{_('Remove')}: {name}", [], lambda: task(win, lambda: dbus(NM, path, iface, "Delete") and None)))


# ── VPN, new connections, accent colours ─────────────────────────────
def nm_dicts(path, method, sig=None, *args):
    """Settings or secrets of a connection, keeping the D-Bus types."""
    raw = Gio.bus_get_sync(Gio.BusType.SYSTEM).call_sync(
        NM, path, NM + ".Settings.Connection", method, GLib.Variant(sig, args) if sig else None,
        None, 0, 10000, None).get_child_value(0)
    out = {}
    for i in range(raw.n_children()):
        entry = raw.get_child_value(i)
        inner = entry.get_child_value(1)
        out[entry.get_child_value(0).get_string()] = {
            inner.get_child_value(j).get_child_value(0).get_string():
            inner.get_child_value(j).get_child_value(1).get_variant() for j in range(inner.n_children())}
    return out


def ip_data(text):
    pairs = [x.partition("/") for x in text.split()]
    return GLib.Variant("aa{sv}", [{"address": GLib.Variant("s", a), "prefix": GLib.Variant("u", int(p or 24))}
                                   for a, _sep, p in pairs])


def add_wired(row):
    win = row.get_root()

    def done(name, mac, auto, everyone, metered, ip, gw, dns):
        def apply():
            text = lambda v: GLib.Variant("s", v)
            con = {"id": text(name or "Ethernet"), "type": text("802-3-ethernet"),
                   "autoconnect": GLib.Variant("b", auto), "metered": GLib.Variant("i", int(metered))}
            if not everyone:
                con["permissions"] = GLib.Variant("as", [f"user:{getpass.getuser()}:"])
            v4 = {"method": text("manual" if ip else "auto"),
                  "dns-data": GLib.Variant("as", dns.replace(",", " ").split())}
            if ip:
                v4["address-data"] = ip_data(ip)
                if gw:
                    v4["gateway"] = text(gw)
            eth = {"assigned-mac-address": text(mac)} if mac else {}
            dbus(NM, NMP + "/Settings", NM + ".Settings", "AddConnection", "(a{sa{sv}})",
                 {"connection": con, "802-3-ethernet": eth, "ipv4": v4, "ipv6": {"method": text("auto")}})

        task(win, apply)

    form(win, "Add Connection…", [("Name", "Ethernet"), ("MAC Address", ""), ("Connect Automatically", True),
                                  ("Available to All Users", True), ("Metered Connection", False),
                                  ("IP Address", ""), ("Gateway", ""), ("DNS", "")], done)


def add_vpn(path):
    """Import with libnm and the installed VPN plugins, as GNOME Settings does."""
    gi.require_version("NM", "1.0")
    from gi.repository import NM as libnm
    conn = None
    if path.endswith(".conf"):
        try:
            conn = libnm.conn_wireguard_import(path)
        except GLib.Error:
            pass
    for plugin in libnm.VpnPluginInfo.list_load():
        if conn:
            break
        try:
            conn = plugin.load_editor_plugin().import_(path)
        except GLib.Error:
            pass
    if not conn:
        return _("Cannot import this file")
    conn.normalize(None)
    Gio.bus_get_sync(Gio.BusType.SYSTEM).call_sync(
        NM, NMP + "/Settings", NM + ".Settings", "AddConnection",
        GLib.Variant.new_tuple(conn.to_dbus(libnm.ConnectionSerializationFlags.ALL)), None, 0, 10000, None)


def import_vpn(row):
    win = row.get_root()

    def done(dlg, res):
        try:
            path = dlg.open_finish(res).get_path()
        except GLib.Error:
            return
        task(win, lambda: add_vpn(path))

    Gtk.FileDialog().open(win, None, done)


def vpn_rows():
    active = {prop(NM, a, NM + ".Connection.Active", "Connection"): a
              for a in prop(NM, NMP, NM, "ActiveConnections")}
    rows = []
    for c, v in saved():
        if v["connection"]["type"] in ("vpn", "wireguard"):
            def toggle(on, c=c, a=active.get(c)):
                if on:
                    dbus(NM, NMP, NM, "ActivateConnection", "(ooo)", c, "/", "/")
                elif a:
                    dbus(NM, NMP, NM, "DeactivateConnection", "(o)", a)

            rows.append(dswitch(v["connection"]["id"], c in active, toggle))
    return rows + [button("Add VPN…", import_vpn)]


def networks():
    out, active = [], NM + ".Connection.Active"
    for a in prop(NM, NMP, NM, "ActiveConnections"):
        if prop(NM, a, active, "Type") in ("802-3-ethernet", "802-11-wireless"):
            cfg = prop(NM, a, active, "Ip4Config")
            ips = [x["address"] for x in prop(NM, cfg, NM + ".IP4Config", "AddressData")] if cfg != "/" else []
            out.append((prop(NM, a, active, "Uuid"), prop(NM, a, active, "Id"), ips))
    return out


def network_rows(conf, save):
    rows = []
    try:
        found = networks()
    except GLib.Error:
        return rows
    for uid, name, _ips in found:
        allowed = conf.get("networks")
        r = Adw.SwitchRow(title=name, use_markup=False, active=allowed is None or uid in allowed)

        def toggle(w, _p, uid=uid):
            cur = conf.get("networks")
            cur = [n[0] for n in found] if cur is None else cur
            save(networks=[x for x in cur if x != uid] + ([uid] if w.get_active() else []))

        r.connect("notify::active", toggle)
        rows.append(r)
    return rows
