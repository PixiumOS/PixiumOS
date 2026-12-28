"""Оформление главного окна: CSS, палитра и пиксельные значки."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
from pathlib import Path
from gi.repository import GLib, Gdk, Gtk


CSS = """
* { font-family: 'Pixelify Sans', 'Unifont', sans-serif; border-radius: 0; }
headerbar, .sidebar-box { background-image: linear-gradient(160deg, alpha(#7e22ce,.35), alpha(#c2410c,.25)); }
.sidebar-box list { background: transparent; }
.sidebar-box row:selected, button.suggested-action, switch:checked, scale highlight {
  background-image: linear-gradient(to right, #c2410c, #7e22ce); color: white; }
.light { background: #f3eefc; } .dark { background: #181326; } .bar { background: #8f88a6; }
.acc { background-image: linear-gradient(to right, #c2410c, #7e22ce); }
togglebutton:checked, button.toggle:checked { box-shadow: inset 0 0 0 3px #a855f7; }
button.swatch { border-radius: 50%; min-width: 24px; min-height: 24px; padding: 0; }
button.swatch.blue { background: #3584e4; }
button.swatch.teal { background: #2190a4; }
button.swatch.green { background: #3a944a; }
button.swatch.yellow { background: #c88800; }
button.swatch.orange { background: #ed5b00; }
button.swatch.red { background: #e62d42; }
button.swatch.pink { background: #d56199; }
button.swatch.purple { background: #9141ac; }
button.swatch.slate { background: #6f8396; }
list.boxed-list { border: 2px solid #6b21a8; box-shadow: 4px 4px 0 alpha(black,.3); }
"""

# 16x16 pixel art: R rect, C disc, L line; lowercase erases
ART = {
"network-wireless":"C8,8,8 c8,8,6 C8,9,5 c8,9,3 r0,10,16,6 R7,11,3,3",
"network-wired":"R5,1,6,4 R7,5,2,3 R2,7,12,2 R2,9,2,2 R12,9,2,2 R0,11,6,4 R10,11,6,4 r7,2,2,1",
"bluetooth-active":"R7,1,2,14 L8,1,12,4 L12,4,4,11 L4,4,12,11 L12,11,8,14",
"video-display":"R1,2,14,10 r3,4,10,6 L4,8,7,5 R7,12,2,2 R4,14,8,1",
"audio-volume-high":"R1,6,3,4 R4,5,1,6 R5,4,1,8 R6,3,1,10 R7,2,1,12 L10,5,10,10 L12,3,14,6 L14,6,14,9 L14,9,12,12",
"battery":"R1,4,13,8 r2,5,11,6 R14,6,2,4 R3,6,2,4 R6,6,2,4 R9,6,2,4",
"view-grid":"R1,1,6,6 R9,1,6,6 R1,9,6,6 R9,9,6,6 r3,3,2,2 r11,3,2,2 r3,11,2,2 r11,11,2,2",
"preferences-desktop-appearance":"R10,1,4,3 L11,3,7,8 L12,4,8,9 C5,11,3 R1,13,4,2",
"view-app-grid":"R1,1,3,3 R6,1,3,3 R11,1,3,3 R1,6,3,3 R6,6,3,3 R11,6,3,3 R1,11,3,3 R6,11,3,3 R11,11,3,3",
"preferences-system-notifications":"C8,6,5 R3,6,11,6 R1,12,15,1 R7,14,3,2",
"system-search":"C6,6,6 c6,6,3 L10,10,14,14 L11,10,15,14",
"goa-panel":"C8,8,8 c8,8,6 C8,8,3 c8,8,1 R10,8,2,3 r12,11,4,3",
"avatar-default":"C8,5,3 R4,9,8,5 R3,11,10,4",
"folder-publicshare":"R1,3,6,2 R1,5,14,9 c8,8,1 r6,10,5,3",
"preferences-system-time":"C8,8,8 c8,8,6 R7,4,2,5 R8,7,4,2",
"input-mouse":"C8,6,5 C8,10,5 R3,6,11,5 r8,1,1,6 r3,7,11,1 R7,3,2,3",
"input-keyboard":"R0,4,16,9 r2,6,2,2 r5,6,2,2 r8,6,2,2 r11,6,2,2 r4,10,8,1",
"preferences-color":"C8,8,8 c5,5,2 c11,5,1 c4,10,1 c11,11,3",
"printer":"R4,1,8,4 R1,5,14,7 r3,6,2,1 r4,9,8,3 R5,10,6,5 r6,11,4,1 r6,13,4,1",
"preferences-desktop-accessibility":"C8,2,2 R1,5,15,2 R6,7,4,4 L6,10,4,15 L10,10,12,15",
"security-high":"R2,2,13,6 R3,8,11,3 R5,11,7,2 R7,13,3,2 L5,7,7,9 r5,7,1,1 r6,8,2,1 r8,7,1,1 r9,6,1,1 r10,5,1,1",
"preferences-system":"C8,8,6 R6,0,4,16 R0,6,16,4 c8,8,3",
"go-next":"L5,2,10,7 L10,8,5,13","go-up":"L2,10,7,5 L8,5,13,10","go-down":"L2,5,7,10 L8,10,13,5",
"pan-down":"R3,6,10,1 R4,7,8,1 R5,8,6,1 R6,9,4,1 R7,10,2,1",
"image-remove":"L3,3,11,11 L11,3,3,11",
"user-trash":"R6,1,4,2 R2,3,12,2 R3,6,10,9 r5,7,1,6 r8,7,1,6 r11,7,1,6",
"object-select":"L2,8,6,12 L6,12,13,4","edit-clear":"R4,3,11,10 L1,8,4,5 L1,8,4,11 r6,6,1,1 r8,8,1,1 r10,6,1,1 r10,10,1,1 r6,10,1,1",
}


def pixels(spec):
    px = set()
    for op in spec.split():
        k, a = op[0], [int(v) for v in op[1:].split(",")]
        if k in "Rr":
            new = {(x, y) for x in range(a[0], a[0] + a[2]) for y in range(a[1], a[1] + a[3])}
        elif k in "Cc":
            new = {(x, y) for x in range(16) for y in range(16) if (x - a[0]) ** 2 + (y - a[1]) ** 2 < a[2] ** 2 + 1}
        else:
            x0, y0, x1, y1 = a
            n = max(abs(x1 - x0), abs(y1 - y0)) or 1
            new = {(round(x0 + (x1 - x0) * i / n) + d, round(y0 + (y1 - y0) * i / n)) for i in range(n + 1) for d in (0, 1)}
        px = px | new if k.isupper() else px - new
    return {(x, y) for x, y in px if 0 <= x < 16 and 0 <= y < 16}


def window_glyph(name):
    """64x64 RGBA of a window button glyph; coordinates are in 16ths."""
    star = [(2, 2), (5, 4), (8, 4.3), (11, 4), (14, 2), (12, 5), (11.7, 8), (12, 11),
            (14, 14), (11, 12), (8, 11.7), (5, 12), (2, 14), (4, 11), (4.3, 8), (4, 5)]

    def near(x, y, ax, ay, bx, by):
        dx, dy = bx - ax, by - ay
        t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
        return (x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2 <= 0.65 ** 2

    def inside(x, y):
        if name == "window-close":
            edges = zip(star, star[1:] + star[:1])
            return sum((ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay)
                       for (ax, ay), (bx, by) in edges) % 2 == 1
        end, tip = (5.5, 10.5) if name == "window-minimize" else (10.5, 5.5)
        return near(x, y, 3, end, 8, tip) or near(x, y, 8, tip, 13, end)

    return bytes(v for j in range(64) for i in range(64)
                 for v in (255, 255, 255, 255 if inside((i + .5) / 4, (j + .5) / 4) else 0))


def install_icons(dark=True):
    theme_name = "PixiumPixelDark" if dark else "PixiumPixelLight"
    base = Path(GLib.get_user_cache_dir()) / "pixium-settings" / "icons"
    theme_dir = base / theme_name
    out = theme_dir / "64x64" / "apps"
    out.mkdir(parents=True, exist_ok=True)
    cfg = Gtk.Settings.get_default()
    old = cfg.get_property("gtk-icon-theme-name")
    parents = "Adwaita,hicolor" if old in ("PixiumPixel", "PixiumPixelDark", "PixiumPixelLight", "Adwaita") else old + ",Adwaita,hicolor"
    (theme_dir / "index.theme").write_text(
        f"[Icon Theme]\nName={theme_name}\nInherits={parents}\nDirectories=64x64/apps\n\n"
        "[64x64/apps]\nSize=16\nMinSize=8\nMaxSize=512\nType=Scalable\n")
    fill = bytes((255, 255, 255, 255) if dark else (0, 0, 0, 255))
    for name, spec in ART.items():
        px, data = pixels(spec), bytearray(64 * 64 * 4)
        for x, y in px:
            for j in range(4):
                for i in range(4):
                    p = ((y * 4 + j) * 64 + x * 4 + i) * 4
                    data[p:p + 4] = fill
        Gdk.MemoryTexture.new(64, 64, Gdk.MemoryFormat.R8G8B8A8, GLib.Bytes.new(bytes(data)),
                              256).save_to_png(str(out / f"{name}-symbolic.png"))
    for name in ("window-minimize", "window-maximize", "window-restore", "window-close"):
        Gdk.MemoryTexture.new(64, 64, Gdk.MemoryFormat.R8G8B8A8, GLib.Bytes.new(window_glyph(name)),
                              256).save_to_png(str(out / f"{name}-symbolic.png"))
    Gtk.IconTheme.get_for_display(Gdk.Display.get_default()).add_search_path(str(base))
    cfg.set_property("gtk-icon-theme-name", theme_name)


def palette(dark):
    bg, fg, bar, card = (("#181326", "#e8e3f3", "#1e182f", "#2a2142") if dark
                         else ("#f6f3fb", "#241c3a", "#ece7f6", "#ffffff"))
    names = {"window_bg": bg, "view_bg": bg, "window_fg": fg, "view_fg": fg, "headerbar_fg": fg,
             "headerbar_bg": bar, "card_bg": card, "popover_bg": card, "dialog_bg": card,
             "card_fg": fg, "popover_fg": fg, "dialog_fg": fg, "accent_bg": "#7e22ce"}
    surfaces = (f"window.background {{ background-color: {bg}; color: {fg}; }}\n"
                f"headerbar {{ background-color: {bar}; color: {fg}; }}\n"
                f"list.boxed-list, popover > contents {{ background-color: {card}; color: {fg}; }}\n")
    surfaces += ("popover, popover.background { background: transparent; box-shadow: none; }\n"
                 "popover > contents { border: 1px solid alpha(#a855f7, .5); box-shadow: none; }\n")
    edge, shade = ("#4a3d6e", "#0d0916") if dark else ("#b5a6d6", "#d6cde8")
    tint = "brightness(0) invert(0.9)" if dark else "brightness(0) invert(0.15)"
    surfaces += (
        "windowcontrols { border-spacing: 5px; }\n"
        f"windowcontrols > button {{ min-width: 32px; min-height: 36px; padding: 0; margin: 0;"
        f" background: {card}; border: 2px solid {edge}; box-shadow: 2px 2px 0 {shade}; }}\n"
        "windowcontrols > button > image { min-width: 24px; min-height: 24px; padding: 0;"
        f" border-radius: 50%; background: alpha({fg}, .1); -gtk-icon-size: 16px; -gtk-icon-filter: {tint}; }}\n"
        # hover, as in the reference video: the fill turns purple; border and shadow stay
        "windowcontrols > button { transition: background-color 150ms; }\n"
        f"windowcontrols > button:hover {{ background: {'#34285a' if dark else '#ece4fa'}; }}\n"
        f"windowcontrols > button:hover > image {{ background: alpha({fg}, .15); }}\n")
    swatch_ring = "white" if dark else "black"
    return surfaces + "".join(f"@define-color {k}_color {v};\n" for k, v in names.items()) + (
        ".sidebar-box { background-color: @headerbar_bg_color; }\n"
        f"button.swatch:checked {{ box-shadow: 0 0 0 2px {bg}, 0 0 0 5px {swatch_ring}; }}\n"
        "row:selected image, button.suggested-action image { -gtk-icon-filter: brightness(0) invert(1); }\n"
        "image.custom-tab-icon, row:selected image.custom-tab-icon { -gtk-icon-filter: none; }\n")
