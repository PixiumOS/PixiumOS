"""Страница Users: учётные записи, аватары и пароли."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import cairo
import grp
import math
import os
import pwd
import re
import subprocess
from pathlib import Path
from gi.repository import Adw, GLib, Gdk, GdkPixbuf, Gio, Gtk
from pixium_i18n import _
from pixium_utils import read
from pixium_constants import ACC, AP
from pixium_dbus import dbus, prop
from pixium_backend import hashed
from pixium_widgets import button, dswitch, form, message, task


# ── accounts, users, printers, input sources ─────────────────────────
def user_path(uid):
    return dbus(ACC, AP, ACC, "FindUserById", "(x)", uid)


def user_prop(path, key, default=None):
    try:
        return prop(ACC, path, ACC + ".User", key)
    except GLib.Error:
        return default


def avatar_widget(icon_file, size=48):
    if icon_file and os.path.isfile(icon_file):
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file(icon_file).apply_embedded_orientation()
            iw, ih = pb.get_width(), pb.get_height()
            s = size / min(iw, ih)
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
            cr = cairo.Context(surf)
            cr.arc(size / 2, size / 2, size / 2, 0, 2 * math.pi)
            cr.clip()
            cr.translate((size - iw * s) / 2, (size - ih * s) / 2)
            cr.scale(s, s)
            Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
            cr.paint()
            surf.flush()
            tex = Gdk.MemoryTexture.new(size, size, Gdk.MemoryFormat.B8G8R8A8_PREMULTIPLIED,
                                        GLib.Bytes.new(bytes(surf.get_data())), surf.get_stride())
            img = Gtk.Image.new_from_paintable(tex)
            img.set_pixel_size(size)
            return img
        except GLib.Error:
            pass
    return Gtk.Image(icon_name="avatar-default-symbolic", pixel_size=size)


# Диалог обрезки изображения перед установкой аватара.
def crop_avatar_dialog(win, src, path):
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file(src).apply_embedded_orientation()
    except GLib.Error as e:
        return message(win, e.message)
    iw, ih = pb.get_width(), pb.get_height()
    VIEW, R = 280, 116
    cx = cy = VIEW / 2
    base = (2 * R) / min(iw, ih)
    st = {"zoom": 1.0, "ox": 0.0, "oy": 0.0, "dx": 0.0, "dy": 0.0}

    def clamp():
        s = base * st["zoom"]
        mx, my = iw * s / 2, ih * s / 2
        st["ox"] = max(-mx, min(mx, st["ox"]))
        st["oy"] = max(-my, min(my, st["oy"]))

    def draw(_a, cr, w, h):
        clamp()
        s = base * st["zoom"]
        cr.set_source_rgb(0.08, 0.06, 0.12)
        cr.paint()
        cr.save()
        cr.translate(cx + st["ox"] - iw * s / 2, cy + st["oy"] - ih * s / 2)
        cr.scale(s, s)
        Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
        cr.paint()
        cr.restore()
        cr.set_source_rgba(0, 0, 0, 0.58)
        cr.rectangle(0, 0, w, h)
        cr.arc(cx, cy, R, 0, 2 * math.pi)
        cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        cr.fill()
        cr.set_source_rgba(1, 1, 1, 0.9)
        cr.set_line_width(2)
        cr.arc(cx, cy, R, 0, 2 * math.pi)
        cr.stroke()

    area = Gtk.DrawingArea(content_width=VIEW, content_height=VIEW, halign=Gtk.Align.CENTER)
    area.set_draw_func(draw)
    drag = Gtk.GestureDrag()
    drag.connect("drag-begin", lambda _g, _x, _y: st.update(dx=st["ox"], dy=st["oy"]))
    drag.connect("drag-update", lambda _g, x, y: (st.update(ox=st["dx"] + x, oy=st["dy"] + y), area.queue_draw()))
    area.add_controller(drag)

    def nudge(dx, dy):
        st["ox"] += dx
        st["oy"] += dy
        area.queue_draw()

    pan_row = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER)
    for label, dx, dy in (("←", 12, 0), ("↑", 0, 12), ("↓", 0, -12), ("→", -12, 0)):
        b = Gtk.Button(label=label)
        b.connect("clicked", lambda _b, x=dx, y=dy: nudge(x, y))
        pan_row.append(b)
    reset_b = Gtk.Button(label="⌖")
    reset_b.connect("clicked", lambda _b: (st.update(ox=0.0, oy=0.0), area.queue_draw()))
    pan_row.append(reset_b)

    slider = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1.0, 4.0, 0.05)
    slider.set_value(1.0)
    slider.set_draw_value(False)
    slider.connect("value-changed", lambda w: (st.update(zoom=w.get_value()), area.queue_draw()))

    scroll = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.VERTICAL)
    scroll.connect("scroll", lambda _c, _dx, dy: slider.set_value(slider.get_value() - dy * 0.15) or True)
    area.add_controller(scroll)

    zoom_row = Gtk.Box(spacing=8)
    zoom_row.append(Gtk.Label(label=_("Zoom")))
    slider.set_hexpand(True)
    zoom_row.append(slider)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    box.append(area)
    box.append(pan_row)
    box.append(zoom_row)

    def save():
        clamp()
        s = base * st["zoom"]
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 512, 512)
        cr = cairo.Context(surf)
        cr.scale(512 / (2 * R), 512 / (2 * R))
        cr.translate(-(cx - R), -(cy - R))
        cr.translate(cx + st["ox"] - iw * s / 2, cy + st["oy"] - ih * s / 2)
        cr.scale(s, s)
        Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
        cr.paint()
        cache = Path(GLib.get_user_cache_dir()) / "pixium-settings"
        cache.mkdir(parents=True, exist_ok=True)
        out = cache / "avatar-upload.png"
        surf.write_to_png(str(out))
        task(win, lambda: dbus(ACC, path, ACC + ".User", "SetIconFile", "(s)", str(out)) and None)

    d = Adw.MessageDialog(transient_for=win, heading=_("Crop Avatar"))
    keys = Gtk.EventControllerKey()
    arrows = {Gdk.KEY_Left: (12, 0), Gdk.KEY_Right: (-12, 0), Gdk.KEY_Up: (0, 12), Gdk.KEY_Down: (0, -12)}
    keys.connect("key-pressed", lambda _c, kv, _kc, _s: kv in arrows and (nudge(*arrows[kv]) or True))
    d.add_controller(keys)
    d.set_extra_child(box)
    d.add_response("no", _("Cancel"))
    d.add_response("ok", _("OK"))
    d.connect("response", lambda _w, res: res == "ok" and save())
    d.present()


def pick_avatar(win, path):
    dlg = Gtk.FileDialog()
    flt = Gtk.FileFilter()
    flt.set_name(_("Images"))
    flt.add_mime_type("image/*")
    dlg.set_default_filter(flt)

    def done(d, res):
        try:
            src = d.open_finish(res).get_path()
        except GLib.Error:
            return
        if src:
            crop_avatar_dialog(win, src, path)

    dlg.open(win, None, done)


def change_fullname(win, path, current):
    form(win, "Full Name", [("Full Name", current)],
         lambda full: task(win, lambda: dbus(ACC, path, ACC + ".User", "SetRealName", "(s)", full) and None))


def change_username(win, path, current):
    def done(name):
        if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", name):
            return message(win, _("Username") + ": a-z 0-9 _ -")
        if name != current:
            task(win, lambda: dbus(ACC, path, ACC + ".User", "SetUserName", "(s)", name) and None)

    form(win, "Username", [("Username", current)], done)


def change_password(win, path):
    form(win, "Set Password…", [("Password", "")],
         lambda pw: pw and task(win, lambda: dbus(ACC, path, ACC + ".User", "SetPassword", "(ss)", hashed(pw), "") and None))


def p_accounts():
    uid = os.getuid()
    u = pwd.getpwuid(uid)
    path = user_path(uid)
    full = user_prop(path, "RealName", "") or u.pw_gecos.split(",")[0] or u.pw_name
    uname = user_prop(path, "UserName", u.pw_name)
    icon_file = user_prop(path, "IconFile", "")
    is_admin = bool(user_prop(path, "AccountType", 0))
    auto_login = bool(user_prop(path, "AutomaticLogin", False))

    role = _("Administrator") if is_admin else _("Standard")
    profile = Adw.ActionRow(title=full, subtitle=f"{uname} · {role}", use_markup=False)
    profile.add_prefix(avatar_widget(icon_file, 48))
    ava_btn = Gtk.Button(label=_("Change Avatar…"), valign=Gtk.Align.CENTER)
    ava_btn.connect("clicked", lambda b: pick_avatar(b.get_root(), path))
    profile.add_suffix(ava_btn)
    if icon_file and os.path.isfile(icon_file):
        rm_btn = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER,
                            tooltip_text=_("Remove Avatar"))
        rm_btn.connect("clicked", lambda b: task(
            b.get_root(), lambda: dbus(ACC, path, ACC + ".User", "SetIconFile", "(s)", "") and None))
        profile.add_suffix(rm_btn)

    my_rows = [
        profile,
        button("Full Name", lambda r: change_fullname(r.get_root(), path, full), full),
        button("Username", lambda r: change_username(r.get_root(), path, uname), uname),
        button("Password", lambda r: change_password(r.get_root(), path), "•••••"),
        dswitch("Administrator", is_admin,
                lambda on: dbus(ACC, path, ACC + ".User", "SetAccountType", "(i)", int(on)) and None),
        dswitch("Automatic Login", auto_login,
                lambda on: dbus(ACC, path, ACC + ".User", "SetAutomaticLogin", "(b)", bool(on)) and None),
    ]

    text = read(Path(GLib.get_user_config_dir()) / "goa-1.0/accounts.conf")
    goa_rows = [account_row(*x) for x in re.findall(r"^\[Account (\w+)\](?:\n(?!\[).*)*?\nPresentationIdentity=(.*)$", text, re.M)]
    goa_add = button("Add Account…", lambda r: subprocess.Popen(["gnome-control-center", "online-accounts"]))

    return [("My Account", my_rows),
            ("Other Users", users_rows(exclude_uid=uid)),
            ("Online Accounts", goa_rows + [goa_add])]


def users_rows(exclude_uid=None):
    rows = []
    for u in pwd.getpwall():
        if not (1000 <= u.pw_uid < 60000) or u.pw_uid == exclude_uid:
            continue
        r = button(u.pw_gecos.split(",")[0] or u.pw_name, lambda row, u=u: edit_user(row, u), u.pw_name)
        try:
            r.add_prefix(avatar_widget(user_prop(user_path(u.pw_uid), "IconFile", ""), 32))
        except GLib.Error:
            pass
        rows.append(r)
    return rows + [button("Add User…", add_user)]


def account_row(uid, name):
    def drop(row):
        def done():
            try:
                Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(
                    "org.gnome.OnlineAccounts", f"/org/gnome/OnlineAccounts/Accounts/{uid}",
                    "org.gnome.OnlineAccounts.Account", "Remove", None, None, 0, 10000, None)
            except GLib.Error as e:
                message(row.get_root(), e.message)

        form(row.get_root(), f"{_('Remove')}: {name}", [], done)

    return button(name, drop)


# Создание пользователя через AccountsService.
def add_user(row):
    win = row.get_root()

    def done(full, user, password, admin):
        if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", user) or not password:
            return message(win, _("Username") + ": a-z 0-9 _ -  /  " + _("Password"))

        def apply():
            path = dbus(ACC, AP, ACC, "CreateUser", "(ssi)", user, full, int(admin))
            dbus(ACC, path, ACC + ".User", "SetPassword", "(ss)", hashed(password), "")

        task(win, apply)

    form(win, "Add User…", [("Full Name", ""), ("Username", ""), ("Password", ""),
                            ("Administrator", False)], done)


def edit_user(row, u):
    win, me = row.get_root(), u.pw_uid == os.getuid()
    try:
        is_admin = u.pw_name in grp.getgrnam("sudo").gr_mem
    except KeyError:
        is_admin = False

    def done(full, user, password, admin=None):
        if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", user):
            return message(win, _("Username") + ": a-z 0-9 _ -")

        def apply():
            path = dbus(ACC, AP, ACC, "FindUserById", "(x)", u.pw_uid)
            dbus(ACC, path, ACC + ".User", "SetRealName", "(s)", full)
            if user != u.pw_name:
                dbus(ACC, path, ACC + ".User", "SetUserName", "(s)", user)
            if admin is not None and admin != is_admin:
                dbus(ACC, path, ACC + ".User", "SetAccountType", "(i)", int(admin))
            if password:
                dbus(ACC, path, ACC + ".User", "SetPassword", "(ss)", hashed(password), "")

        task(win, apply)

    def remove():
        form(win, f"{_('Remove')}: {u.pw_name}", [("Delete Files", False)], lambda files: task(
            win, lambda: dbus(ACC, AP, ACC, "DeleteUser", "(xb)", u.pw_uid, files) and None))

    fields = [("Full Name", u.pw_gecos.split(",")[0]), ("Username", u.pw_name), ("Password", "")]
    if not me:
        fields.append(("Administrator", is_admin))
    form(win, u.pw_name, fields, done, None if me else remove)
