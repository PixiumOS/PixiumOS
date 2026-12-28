"""Страницы Appearance и Multitasking: темы, акцент, обои и иллюстрации."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import shutil
from pathlib import Path
from gi.repository import Adw, GLib, Gdk, GdkPixbuf, Gio, Gtk
from pixium_i18n import _
from pixium_utils import settings
from pixium_constants import D
from pixium_widgets import button, combo, switch


def p_multitasking():
    m = "org.gnome.mutter"
    return [("General", [switch("Hot Corner", D + "interface", "enable-hot-corners"),
                         switch("Active Screen Edges", m, "edge-tiling")]),
            ("Workspaces", [art_row(m, "dynamic-workspaces", [(True, "Dynamic workspaces", DYNAMIC),
                                                              (False, "Fixed number of workspaces", FIXED)]),
                            combo("Number of Workspaces", D + "wm.preferences", "num-workspaces",
                                  {n: str(n) for n in range(1, 11)}),
                            switch("Workspaces on primary display only", m, "workspaces-only-on-primary")]),
            ("App Switching", [switch("Include apps from the current workspace only",
                                      "org.gnome.shell.app-switcher", "current-workspace-only")])]


def p_appearance():
    i, b = D + "interface", D + "background"
    rows = [art_row(i, "color-scheme", [("default", "Default", window_art("light")),
                                       ("prefer-dark", "Dark", window_art("dark"))]),
            accent_row()]
    s = settings(b, "picture-uri")
    if s:
        rows.append(button("Add Picture…", add_picture))
    return [("Appearance", rows)]


# ── illustrated choices (plain widgets and CSS, no image files) ──────
def window_art(tone):
    return [(15, 10, 120, 70, tone), (15, 10, 120, 14, "bar"), (25, 34, 45, 36, "acc"), (78, 34, 47, 8, "bar")]

SCROLL_UP = [(20, 8, 70, 74, "light"), (30, 14, 50, 26, "acc"), (108, 20, 14, 50, "bar"), (108, 20, 14, 16, "acc")]

SCROLL_DOWN = SCROLL_UP[:3] + [(108, 54, 14, 16, "acc")]

LEFT_BUTTON = [(50, 8, 50, 74, "bar"), (50, 8, 24, 30, "acc")]

RIGHT_BUTTON = [(50, 8, 50, 74, "bar"), (76, 8, 24, 30, "acc")]

DYNAMIC = [(10, 25, 55, 40, "acc"), (72, 25, 55, 40, "bar"), (134, 40, 10, 10, "bar")]

FIXED = [(8, 25, 40, 40, "acc"), (54, 25, 40, 40, "bar"), (100, 25, 40, 40, "bar")]


def art_row(schema, key, options):
    s = settings(schema, key)
    if not s:
        return None
    var = s.get_value(key)
    box = Gtk.Box(spacing=12, homogeneous=True, margin_top=10, margin_bottom=10, margin_start=10, margin_end=10)
    first = None
    for value, label, parts in options:
        art = Gtk.Fixed(halign=Gtk.Align.CENTER)
        art.set_size_request(150, 90)
        for x, y, w, h, css in parts:
            piece = Gtk.Box(css_classes=[css])
            piece.set_size_request(w, h)
            art.put(piece, x, y)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        col.append(art)
        col.append(Gtk.Label(label=_(label), wrap=True))
        b = Gtk.ToggleButton(child=col, active=value == var.unpack())
        if first:
            b.set_group(first)
        first = first or b
        b.connect("toggled", lambda w, v=value: w.get_active() and s.set_value(
            key, GLib.Variant(var.get_type_string(), v)))
        box.append(b)
    return Adw.PreferencesRow(child=box, activatable=False)

ACCENTS = {"blue": "#3584e4", "teal": "#2190a4", "green": "#3a944a", "yellow": "#c88800", "orange": "#ed5b00",
           "red": "#e62d42", "pink": "#d56199", "purple": "#9141ac", "slate": "#6f8396"}


def accent_row():
    s = settings(D + "interface", "accent-color")
    if not s:
        return None
    box = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER, margin_top=14, margin_bottom=14)
    first = None
    for name in ACCENTS:
        b = Gtk.ToggleButton(css_classes=["swatch", name], tooltip_text=_(name.title()),
                             active=s.get_string("accent-color") == name, valign=Gtk.Align.CENTER)
        if first:
            b.set_group(first)
        first = first or b
        b.connect("toggled", lambda w, n=name: w.get_active() and s.set_string("accent-color", n))
        box.append(b)
    return Adw.PreferencesRow(child=box, activatable=False)

WALLPAPERS = Path("/home/pixiumuser/wallpapers")


def set_wallpaper(uri):
    s = Gio.Settings.new(D + "background")
    for key in ("picture-uri", "picture-uri-dark"):
        if settings(D + "background", key):
            s.set_string(key, uri)
    if s.get_string("picture-options") == "none":
        s.set_string("picture-options", "zoom")
    Gio.Settings.sync()


def wallpaper_row():
    s = settings(D + "background", "picture-uri")
    if not s:
        return None
    grid = Gtk.Grid(column_homogeneous=True, row_spacing=10, column_spacing=10,
                    margin_top=10, margin_bottom=10, margin_start=10, margin_end=10)
    mine, count = WALLPAPERS / "added", 0
    for p in sorted(WALLPAPERS.rglob("*")):
        if p.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp", ".jxl", ".svg"):
            continue
        try:  # scaled to fit, never cropped
            thumb = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(p), 230, 160, True)
        except GLib.Error:
            continue
        fmt = Gdk.MemoryFormat.R8G8B8A8 if thumb.get_has_alpha() else Gdk.MemoryFormat.R8G8B8
        pic = Gtk.Picture.new_for_paintable(Gdk.MemoryTexture.new(
            thumb.get_width(), thumb.get_height(), fmt, thumb.read_pixel_bytes(), thumb.get_rowstride()))
        pic.set_size_request(thumb.get_width(), thumb.get_height())
        pic.set_halign(Gtk.Align.CENTER)
        pic.set_valign(Gtk.Align.CENTER)
        b = Gtk.Button(child=pic, tooltip_text=p.name)
        b.connect("clicked", lambda w, u=p.as_uri(): set_wallpaper(u))
        cell = Gtk.Overlay(child=b)
        if mine in p.parents:  # only pictures added here can be removed
            x = Gtk.Button(icon_name="image-remove-symbolic", tooltip_text=_("Remove"),
                           halign=Gtk.Align.END, valign=Gtk.Align.START)

            def drop(w, p=p):
                win = w.get_root()
                if s.get_string("picture-uri") == p.as_uri():
                    s.reset("picture-uri")
                    s.reset("picture-uri-dark")
                p.unlink(missing_ok=True)
                win.show_panel(None, win.side.get_selected_row())

            x.connect("clicked", drop)
            cell.add_overlay(x)
        grid.attach(cell, count % 2, count // 2, 1, 1)
        count += 1
    child = grid if count else Gtk.Label(label=str(WALLPAPERS), margin_top=12, margin_bottom=12)
    return Adw.PreferencesRow(child=child, activatable=False)


def add_picture(row):
    win = row.get_root()

    def done(dlg, res):
        try:
            src = Path(dlg.open_finish(res).get_path())
            mine = WALLPAPERS / "added"
            mine.mkdir(parents=True, exist_ok=True)
            set_wallpaper(Path(shutil.copy(src, mine / src.name)).as_uri())
        except (GLib.Error, OSError) as e:
            print(e)
            return
        win.show_panel(None, win.side.get_selected_row())

    Gtk.FileDialog().open(win, None, done)
