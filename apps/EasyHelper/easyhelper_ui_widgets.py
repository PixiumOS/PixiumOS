"""Переиспользуемые виджеты интерфейса: логотип, карточки, «кнопки» клавиш, каркас страницы, выбор языка."""
import os

from easyhelper_config import LOGO_PATH
from easyhelper_gi import Adw, Gdk, GdkPixbuf, GLib, Gtk
from easyhelper_i18n import L, current_lang
from easyhelper_languages import LANGUAGES, LANG_INDEX
from easyhelper_shortcuts_utils import pretty_accel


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


def make_card():
    """Список-карточка (ListBox со стилем card-list)."""
    lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
    lb.add_css_class("card-list")
    return lb


def make_section(title):
    """Секция: заголовок + карточка. Возвращает (контейнер, ListBox)."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    box.append(Gtk.Label(label=title, xalign=0, css_classes=["section-title"]))
    lb = make_card()
    box.append(lb)
    return box, lb


def keycaps_box(accel):
    """Сочетание клавиш в виде набора «кнопок»: Ctrl + Shift + C."""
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


def make_lang_button(on_pick):
    """Кнопка выбора языка со списком и поиском."""
    cur_code = current_lang()
    cur = LANG_INDEX[cur_code]
    btn = Gtk.MenuButton()
    btn.set_label("🌐 " + cur[1])
    btn.set_tooltip_text(L("Язык интерфейса", "Interface language", "界面语言"))

    pop = Gtk.Popover()
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=8, margin_bottom=8,
                  margin_start=8, margin_end=8)
    search = Gtk.SearchEntry(placeholder_text=L("Поиск языка…", "Search language…", "搜索语言…"))
    lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
    for code, native, eng, _g in LANGUAGES:
        row = Gtk.ListBoxRow()
        h = Gtk.Box(spacing=10, margin_top=4, margin_bottom=4, margin_start=6, margin_end=6)
        h.append(Gtk.Label(label=native, xalign=0, hexpand=True))
        if eng != native:
            h.append(Gtk.Label(label=eng, css_classes=["dim"]))
        h.append(Gtk.Label(label="✓" if code == cur_code else "  "))
        row.set_child(h)
        lb.append(row)

    def flt(row):
        q = search.get_text().strip().lower()
        if not q:
            return True
        code, native, eng, _g = LANGUAGES[row.get_index()]
        return q in (native + " " + eng + " " + code).lower()

    lb.set_filter_func(flt)
    search.connect("search-changed", lambda *_: lb.invalidate_filter())

    def activated(_lb, row):
        code = LANGUAGES[row.get_index()][0]
        pop.popdown()
        GLib.idle_add(lambda: (on_pick(code), False)[1])

    lb.connect("row-activated", activated)
    lb.set_activate_on_single_click(True)

    sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, min_content_height=360, min_content_width=320)
    sw.set_child(lb)
    box.append(search)
    box.append(sw)
    pop.set_child(box)
    btn.set_popover(pop)
    return btn, "🌐 " + cur[1]
