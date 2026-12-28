"""Страница Apps: приложения по умолчанию, разрешения и занимаемое место."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import os
import re
import shutil
from pathlib import Path
from gi.repository import Adw, GLib, Gio, Gtk
from pixium_i18n import _
from pixium_utils import read
from pixium_dbus import sbus
from pixium_widgets import button, choice, form, info, name_row


def installed_apps():
    rows = []
    for a in sorted(Gio.AppInfo.get_all(), key=lambda a: a.get_display_name().lower()):
        if a.should_show():
            r = name_row(a.get_display_name(), a.get_description() or "")
            r.add_prefix(Gtk.Image(gicon=a.get_icon(), pixel_size=32))
            r.set_activatable(True)
            r.connect("activated", lambda w, a=a: app_page(w, a))
            rows.append(r)
    find = Gtk.SearchEntry(placeholder_text=_("Search"))
    apps = list(rows)
    find.connect("search-changed", lambda w: [r.set_visible(w.get_text().lower() in r.get_title().lower())
                                              for r in apps])
    return [("Apps", [Adw.PreferencesRow(child=find, activatable=False)] + rows)]


def p_apps():
    rows = []
    for title, mime in (("Web", "x-scheme-handler/http"), ("Mail", "x-scheme-handler/mailto"),
                        ("Calendar", "text/calendar"), ("Music", "audio/mpeg"),
                        ("Video", "video/mp4"), ("Photos", "image/jpeg")):
        apps = {a.get_id(): a for a in Gio.AppInfo.get_all_for_type(mime) if a.get_id()}
        if not apps:
            continue
        cur = Gio.AppInfo.get_default_for_type(mime, False)

        def pick(i, apps=apps, mime=mime):
            extra = ["x-scheme-handler/https", "text/html"] if mime.endswith("/http") else []
            for m in [mime] + extra:
                apps[i].set_as_default_for_type(m)

        rows.append(choice(title, list(apps), [a.get_display_name() for a in apps.values()],
                           cur and cur.get_id(), pick))
    return [("Default Apps", rows)] + installed_apps()


# ── app details, shared networks, printer search ─────────────────────


def settings_at(schema, path):
    if Gio.SettingsSchemaSource.get_default().lookup(schema, True):
        return Gio.Settings.new_with_path(schema, path)


def tree_size(path):
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
    return total


def storage_paths(app_id):
    """(program size, data folder, cache folder) for Flatpak, Snap and .deb apps."""
    home = Path.home()
    flat = home / ".var/app" / app_id
    for base in (Path("/var/lib/flatpak/app"), home / ".local/share/flatpak/app"):
        if (base / app_id).exists():
            return tree_size(base / app_id), flat / "data", flat / "cache"
    size, desktop = 0, f"/{app_id}.desktop\n"
    for listing in Path("/var/lib/dpkg/info").glob("*.list"):
        if desktop in read(listing) + "\n":
            pkg = listing.stem.split(":")[0]
            m = re.search(rf"^Package: {re.escape(pkg)}\n(?:.+\n)*?Installed-Size: (\d+)",
                          read("/var/lib/dpkg/status"), re.M)
            size = int(m[1]) * 1024 if m else 0
            break
    return size, Path(GLib.get_user_data_dir()) / app_id, Path(GLib.get_user_cache_dir()) / app_id

PERMS = (("Camera", "devices", "camera", ["yes"], ["no"]),
         ("Microphone", "devices", "microphone", ["yes"], ["no"]),
         ("Location Services", "location", "location", ["EXACT", "0"], ["NONE", "0"]),
         ("Run in Background", "background", "background", ["yes"], ["no"]),
         ("Screenshots", "screenshot", "screenshot", ["yes"], ["no"]))


def permission_rows(app_id):
    store = ("org.freedesktop.impl.portal.PermissionStore", "/org/freedesktop/impl/portal/PermissionStore",
             "org.freedesktop.impl.portal.PermissionStore")
    rows = []
    for title, table, key, yes, no in PERMS:
        try:
            have = sbus(*store, "Lookup", "(ss)", table, key)[0].get(app_id)
        except GLib.Error:
            have = None
        if have is None:
            continue  # GNOME lists only what the app has asked for
        r = Adw.SwitchRow(title=_(title), active=have[0] not in ("no", "NONE"))
        r.connect("notify::active", lambda w, p, t=table, k=key, y=yes, n=no: sbus(
            *store, "SetPermission", "(sbssas)", t, True, k, app_id, y if w.get_active() else n))
        rows.append(r)
    meta = next((read(b / app_id / "current/active/metadata") for b in (
        Path("/var/lib/flatpak/app"), Path.home() / ".local/share/flatpak/app") if (b / app_id).exists()), "")
    for key, title in (("shared", "Network"), ("sockets", "Devices"), ("filesystems", "Files")):
        m = re.search(rf"^{key}=(.+)$", meta, re.M)
        if m:
            rows.append(info(title, m[1].strip(";").replace(";", ", ")))
    return rows


# Окно сведений о приложении: разрешения и занимаемое место.
def app_page(row, app):
    app_id = (app.get_id() or "").removesuffix(".desktop")
    win = Adw.PreferencesWindow(transient_for=row.get_root(), modal=True, title=app.get_display_name())
    page = Adw.PreferencesPage()
    top = Adw.PreferencesGroup(description=GLib.markup_escape_text(app.get_description() or ""))
    top.add(button("Open", lambda r: app.launch([], None)))
    notes = []
    key = re.sub(r"[^a-z0-9]", "-", app_id.lower())
    s = key and settings_at("org.gnome.desktop.notifications.application",
                            f"/org/gnome/desktop/notifications/application/{key}/")
    if s:
        for title, k in (("Notifications", "enable"), ("Sound Alerts", "enable-sound-alerts"),
                         ("Notification Popups", "show-banners"),
                         ("Lock Screen Notifications", "show-in-lock-screen"),
                         ("Show Content", "force-expanded"), ("Lock Screen Content", "details-in-lock-screen")):
            w = Adw.SwitchRow(title=_(title))
            s.bind(k, w, "active", Gio.SettingsBindFlags.DEFAULT)
            notes.append(w)
    size, data, cache = storage_paths(app_id)
    fmt = GLib.format_size
    cached = info("Cache", fmt(tree_size(cache)))

    def clear(r):
        def done():
            for p in cache.glob("*"):
                shutil.rmtree(p) if p.is_dir() and not p.is_symlink() else p.unlink()
            r.set_sensitive(False)

        form(win, "Clear Cache…", [], done)

    storage = [info("App", fmt(size)), info("Data", fmt(tree_size(data))), cached]
    if app_id and cache.is_dir():
        storage.append(button("Clear Cache…", clear))
    types = []
    for mime in (app.get_supported_types() or [])[:40]:
        cur = Gio.AppInfo.get_default_for_type(mime, False)
        r = Adw.SwitchRow(title=Gio.content_type_get_description(mime), subtitle=mime, use_markup=False,
                          active=bool(cur and cur.get_id() == app.get_id()))
        r.connect("notify::active", lambda w, p, m=mime: app.set_as_default_for_type(m)
                  if w.get_active() else Gio.AppInfo.reset_type_associations(m))
        types.append(r)
    page.add(top)
    for title, rows in (("Permissions", permission_rows(app_id)), ("Notifications", notes),
                        ("Storage", storage), ("Default Apps", types)):
        if rows:
            group = Adw.PreferencesGroup(title=_(title))
            for r in rows:
                group.add(r)
            page.add(group)
    win.add(page)
    win.present()
