"""Мышь, клавиатура и раскладки ввода."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import re
from gi.repository import Adw, GLib, Gtk
from pixium_i18n import _
from pixium_utils import settings
from pixium_constants import D
from pixium_widgets import button, choice, form, scale, switch
from pixium_page_appearance import LEFT_BUTTON, RIGHT_BUTTON, SCROLL_DOWN, SCROLL_UP, art_row


def p_mouse():
    m, t = D + "peripherals.mouse", D + "peripherals.touchpad"
    return [("Mouse", [art_row(m, "left-handed", [(False, "Left", LEFT_BUTTON), (True, "Right", RIGHT_BUTTON)]),
                       scale("Pointer Speed", m, "speed", -1, 1),
                       art_row(m, "natural-scroll", [(False, "Traditional", SCROLL_UP), (True, "Natural", SCROLL_DOWN)])]),
            ("Touchpad", [switch("Tap to Click", t, "tap-to-click"),
                          switch("Natural Scrolling", t, "natural-scroll"),
                          scale("Pointer Speed", t, "speed", -1, 1)])]


def p_keyboard():
    s = settings(D + "input-sources", "sources")
    src = [source_row(s, kind, code) for kind, code in s.get_value("sources").unpack()] if s else []
    k = D + "peripherals.keyboard"
    return [("Input Sources", src + [button("Add Input Source…", add_source)]),
            ("Typing", [switch("Repeat Keys", k, "repeat"),
                        switch("Per-Window Input Sources", D + "input-sources", "per-window")])]


def add_source(row):
    win = row.get_root()

    def done(code):
        s = settings("org.gnome.desktop.input-sources", "sources")
        if s and re.fullmatch(r"[\w+-]+", code):
            s.set_value("sources", GLib.Variant("a(ss)", s.get_value("sources").unpack() + [("xkb", code)]))
            win.show_panel(None, win.side.get_selected_row())

    form(win, "Keyboard", [("Name", "us")], done)


def xkb(title, prefix, options):
    s = settings(D + "input-sources", "xkb-options")
    if not s:
        return None
    opts = s.get_strv("xkb-options")
    cur = next((o for o in opts if o.startswith(prefix)), "")
    return choice(title, [""] + [prefix + k for k in options], ["Default"] + list(options.values()), cur,
                  lambda v: s.set_strv("xkb-options", [o for o in s.get_strv("xkb-options")
                                                       if not o.startswith(prefix)] + ([v] if v else [])))


def mouse_test(row):
    win = Adw.Window(transient_for=row.get_root(), modal=True, default_width=460, default_height=520,
                     title=_("Test Settings"))
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    out = Gtk.Label(label="—", css_classes=["title-2"])
    pad = Gtk.Button(label=_("Click here"), height_request=150, margin_start=12, margin_end=12)
    click = Gtk.GestureClick(button=0, propagation_phase=Gtk.PropagationPhase.CAPTURE)
    click.connect("pressed", lambda g, n, x, y: out.set_label(
        _({1: "Left", 2: "Middle", 3: "Right"}.get(g.get_current_button(), "Other")) + f" × {n}"))
    pad.add_controller(click)
    lines = Gtk.Label(label="\n".join(f"▒▒▒▒ {i} ▒▒▒▒" for i in range(1, 80)))
    for w in (Adw.HeaderBar(), pad, out, Gtk.ScrolledWindow(vexpand=True, child=lines)):
        box.append(w)
    win.set_content(box)
    win.present()


# ── input source order, wallpapers, app permissions and storage ──────
def source_row(s, kind, code):
    r = Adw.ActionRow(title=code, subtitle=kind, use_markup=False)

    def change(b, step):
        items, win = s.get_value("sources").unpack(), b.get_root()
        i = items.index((kind, code))
        if step:
            j = max(0, min(len(items) - 1, i + step))
            items[i], items[j] = items[j], items[i]
        else:
            del items[i]
        s.set_value("sources", GLib.Variant("a(ss)", items))
        win.show_panel(None, win.side.get_selected_row())

    for icon, tip, step in (("go-up", "Move Up", -1), ("go-down", "Move Down", 1), ("user-trash", "Remove", 0)):
        b = Gtk.Button(icon_name=icon + "-symbolic", tooltip_text=_(tip), valign=Gtk.Align.CENTER)
        b.connect("clicked", change, step)
        r.add_suffix(b)
    return r
