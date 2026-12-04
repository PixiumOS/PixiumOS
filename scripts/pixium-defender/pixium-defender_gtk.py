"""Минимальная обёртка над системным GTK3 через ctypes (без PyGObject): виджеты, сигналы, таймеры, картинки."""
import ctypes

from pixium_defender_config import NAME
from pixium_defender_utils import clean


class Gtk:
    """Загружает libgtk-3 и соседние библиотеки, описывает сигнатуры нужных функций и даёт удобные хелперы.
    Все ctypes-колбэки и буферы хранятся в self.keep, чтобы их не собрал сборщик мусора."""

    def __init__(self):
        P, I, S, B = ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int
        self.g = ctypes.CDLL("libgtk-3.so.0")
        self.gdk = ctypes.CDLL("libgdk-3.so.0")
        self.pb = ctypes.CDLL("libgdk_pixbuf-2.0.so.0")
        self.glib = ctypes.CDLL("libglib-2.0.so.0")
        self.gobj = ctypes.CDLL("libgobject-2.0.so.0")

        def sig(lib, name, res, *args):
            f = getattr(lib, name)
            f.restype, f.argtypes = res, list(args)

        g = self.g
        # функции без возвращаемого значения
        for name, args in dict(
                gtk_window_set_title=(P, S), gtk_window_set_resizable=(P, B), gtk_window_set_keep_above=(P, B),
                gtk_window_set_position=(P, I), gtk_window_set_urgency_hint=(P, B), gtk_window_present=(P,),
                gtk_window_resize=(P, I, I), gtk_container_add=(P, P), gtk_container_set_border_width=(P, ctypes.c_uint),
                gtk_box_pack_start=(P, P, B, B, ctypes.c_uint), gtk_box_pack_end=(P, P, B, B, ctypes.c_uint),
                gtk_box_set_homogeneous=(P, B), gtk_label_set_xalign=(P, ctypes.c_float), gtk_label_set_line_wrap=(P, B),
                gtk_label_set_line_wrap_mode=(P, I), gtk_label_set_max_width_chars=(P, I), gtk_label_set_selectable=(P, B),
                gtk_label_set_justify=(P, I), gtk_label_set_text=(P, S), gtk_button_set_label=(P, S),
                gtk_style_context_add_class=(P, S), gtk_widget_show_all=(P,), gtk_widget_show=(P,), gtk_widget_hide=(P,),
                gtk_widget_set_halign=(P, I), gtk_widget_set_no_show_all=(P, B), gtk_widget_grab_focus=(P,),
                gtk_widget_set_size_request=(P, I, I), gtk_image_set_from_pixbuf=(P, P),
                gtk_style_context_add_provider_for_screen=(P, P, ctypes.c_uint), gtk_main=(), gtk_main_quit=(),
                gtk_menu_button_set_popover=(P, P), gtk_popover_popdown=(P,), gtk_widget_set_tooltip_text=(P, S),
                gtk_entry_set_placeholder_text=(P, S), gtk_list_box_set_selection_mode=(P, I),
                gtk_list_box_set_activate_on_single_click=(P, B), gtk_list_box_set_filter_func=(P, P, P, P),
                gtk_list_box_invalidate_filter=(P,), gtk_scrolled_window_set_policy=(P, I, I),
                gtk_scrolled_window_set_min_content_height=(P, I), gtk_scrolled_window_set_min_content_width=(P, I),
                gtk_widget_set_margin_top=(P, I), gtk_widget_set_margin_bottom=(P, I),
                gtk_widget_set_margin_start=(P, I), gtk_widget_set_margin_end=(P, I), gtk_widget_set_hexpand=(P, B),
                gtk_widget_set_default_direction=(I,)).items():
            sig(g, name, None, *args)
        # функции с возвращаемым значением
        sig(g, "gtk_init_check", B, P, P)
        sig(g, "gtk_window_new", P, I)
        sig(g, "gtk_box_new", P, I, I)
        sig(g, "gtk_label_new", P, S)
        sig(g, "gtk_button_new_with_label", P, S)
        sig(g, "gtk_image_new", P)
        sig(g, "gtk_menu_button_new", P)
        sig(g, "gtk_popover_new", P, P)
        sig(g, "gtk_search_entry_new", P)
        sig(g, "gtk_entry_get_text", S, P)
        sig(g, "gtk_list_box_new", P)
        sig(g, "gtk_list_box_row_get_index", I, P)
        sig(g, "gtk_scrolled_window_new", P, P, P)
        sig(g, "gtk_widget_get_style_context", P, P)
        sig(g, "gtk_css_provider_new", P)
        sig(g, "gtk_css_provider_load_from_data", B, P, S, ctypes.c_ssize_t, P)
        sig(self.gdk, "gdk_screen_get_default", P)
        sig(self.gdk, "gdk_set_program_class", None, S)
        sig(self.pb, "gdk_pixbuf_new_from_data", P, P, I, B, I, I, I, I, P, P)
        sig(self.pb, "gdk_pixbuf_copy", P, P)
        sig(self.glib, "g_set_prgname", None, S)
        sig(self.glib, "g_timeout_add", ctypes.c_uint, ctypes.c_uint, P, P)
        sig(self.glib, "g_idle_add", ctypes.c_uint, P, P)
        sig(self.gobj, "g_signal_connect_data", ctypes.c_ulong, P, S, P, P, P, I)
        self.keep = []
        self.glib.g_set_prgname(NAME.encode())
        self.gdk.gdk_set_program_class(NAME.encode())
        if not g.gtk_init_check(None, None):
            raise RuntimeError("no display")

    # ── сигналы и таймеры ──
    def connect(self, widget, signal_name, fn):
        """Сигнал с возвратом gboolean (например, delete-event): fn()."""
        def tramp(*_):
            fn()
            return 0
        cb = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(tramp)
        self.keep.append(cb)
        self.gobj.g_signal_connect_data(widget, signal_name.encode(), ctypes.cast(cb, ctypes.c_void_p), None, None, 0)

    def clicked(self, widget, fn):
        cb = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)(lambda *_: fn())
        self.keep.append(cb)
        self.gobj.g_signal_connect_data(widget, b"clicked", ctypes.cast(cb, ctypes.c_void_p), None, None, 0)

    def signal(self, widget, name, fn):
        """Сигнал без аргументов-значений: fn() (например, search-changed)."""
        cb = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)(lambda *_: fn())
        self.keep.append(cb)
        self.gobj.g_signal_connect_data(widget, name.encode(), ctypes.cast(cb, ctypes.c_void_p), None, None, 0)

    def row_activated(self, listbox, fn):
        """row-activated: fn(индекс_строки)."""
        cb = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(
            lambda _lb, row, _d: fn(self.g.gtk_list_box_row_get_index(row)))
        self.keep.append(cb)
        self.gobj.g_signal_connect_data(listbox, b"row-activated", ctypes.cast(cb, ctypes.c_void_p), None, None, 0)

    def idle(self, fn):
        """Однократный вызов fn() в главном цикле, когда он свободен."""
        cb = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p)(lambda *_: (fn(), 0)[1])
        self.keep.append(cb)
        self.glib.g_idle_add(ctypes.cast(cb, ctypes.c_void_p), None)

    def every(self, ms, fn):
        """Периодический вызов fn() каждые ms миллисекунд."""
        cb = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p)(lambda *_: (fn(), 1)[1])
        self.keep.append(cb)
        self.glib.g_timeout_add(ms, ctypes.cast(cb, ctypes.c_void_p), None)

    # ── картинки ──
    def pixbuf(self, c):
        """Canvas → GdkPixbuf (буфер пикселей удерживается в self.keep)."""
        raw = (ctypes.c_ubyte * len(c.px)).from_buffer_copy(c.px)
        self.keep.append(raw)
        return self.pb.gdk_pixbuf_new_from_data(raw, 0, 1, 8, c.w, c.h, c.w * 4, None, None)

    def image(self, canvas):
        w = self.g.gtk_image_new()
        self.g.gtk_image_set_from_pixbuf(w, self.pixbuf(canvas))
        return w

    # ── виджеты ──
    def css_class(self, w, name):
        self.g.gtk_style_context_add_class(self.g.gtk_widget_get_style_context(w), name.encode())

    def label(self, text="", cls=None, center=False, select=False):
        """Метка с переносом строк; текст очищается от опасных символов."""
        w = self.g.gtk_label_new(clean(text).encode() if text else b"")
        self.g.gtk_label_set_line_wrap(w, 1)
        self.g.gtk_label_set_line_wrap_mode(w, 2)
        self.g.gtk_label_set_max_width_chars(w, 48)
        self.g.gtk_label_set_xalign(w, 0.5 if center else 0.0)
        self.g.gtk_label_set_justify(w, 2 if center else 0)
        if select:
            self.g.gtk_label_set_selectable(w, 1)
        if cls:
            self.css_class(w, cls)
        return w

    def set_text(self, w, text):
        self.g.gtk_label_set_text(w, text.encode("utf-8", "replace"))

    def button(self, cls=None):
        w = self.g.gtk_button_new_with_label(b"")
        if cls:
            self.css_class(w, cls)
        return w

    def box(self, vertical=True, spacing=0):
        return self.g.gtk_box_new(1 if vertical else 0, spacing)

    def pack(self, box, *widgets, expand=False):
        for w in widgets:
            self.g.gtk_box_pack_start(box, w, expand, 1, 0)
