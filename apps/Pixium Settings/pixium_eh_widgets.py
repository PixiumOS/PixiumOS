"""EasyHelper: общие элементы интерфейса (логотип, карточки, клавиши)."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import os
from gi.repository import Adw, Gdk, GdkPixbuf, Gtk
from pixium_eh_config import LOGO_PATH
from pixium_eh_analyzer import pretty_accel


# ════════════════════════════════════════════════════════════════════
#  ЛОГОТИП
# ════════════════════════════════════════════════════════════════════
def load_logo(height=64):
    """Картинка-логотип. Если файла нет или он битый — возвращает None."""
    try:
        if not os.path.isfile(LOGO_PATH):
            return None
        pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(LOGO_PATH, -1, height, True)
        pic = Gtk.Picture.new_for_paintable(Gdk.Texture.new_for_pixbuf(pb))
        pic.set_can_shrink(False)
        pic.set_halign(Gtk.Align.START)
        pic.set_valign(Gtk.Align.CENTER)
        return pic
    except Exception as e:  # noqa
        print("logo error:", e)
        return None


# ════════════════════════════════════════════════════════════════════
#  UI-КОМПОНЕНТЫ
# ════════════════════════════════════════════════════════════════════
def make_card():
    lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
    lb.add_css_class("card-list")
    return lb


def make_section(title):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    box.append(Gtk.Label(label=title, xalign=0, css_classes=["section-title"]))
    lb = make_card()
    box.append(lb)
    return box, lb


def keycaps_box(accel):
    box = Gtk.Box(spacing=4, halign=Gtk.Align.END)
    parts = pretty_accel(accel)
    for i, p in enumerate(parts):
        if i:
            box.append(Gtk.Label(label="+", css_classes=["dim"]))
        box.append(Gtk.Label(label=p, css_classes=["keycap"]))
    return box


def page_scaffold(search_placeholder):
    """Вертикальный контейнер: поиск сверху + прокручиваемый список по центру."""
    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    search = Gtk.SearchEntry(placeholder_text=search_placeholder)
    status = Gtk.Label(xalign=0, wrap=True, css_classes=["dim"])
    top = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_start=12, margin_end=12, margin_top=6)
    top.append(search)
    top.append(status)
    outer.append(Adw.Clamp(maximum_size=760, child=top))
    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin_start=12, margin_end=12,
                      margin_top=6, margin_bottom=20)
    scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
    scroll.set_child(Adw.Clamp(maximum_size=760, child=content))
    outer.append(scroll)
    return outer, search, status, content
