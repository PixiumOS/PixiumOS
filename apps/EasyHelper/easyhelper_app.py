"""Приложение Adw.Application: тема, CSS, смена языка, пересоздание окна."""
from easyhelper_config import APP_ID
from easyhelper_gi import Adw, Gdk, Gtk
from easyhelper_i18n import current_lang, set_lang
from easyhelper_languages import LANG_INDEX, RTL_LANGS
from easyhelper_settings import save_lang
from easyhelper_styles import CSS_DARK, CSS_LIGHT
from easyhelper_window import MainWindow


def apply_direction():
    """Направление текста интерфейса (LTR/RTL) по выбранному языку."""
    rtl = current_lang().split("_")[0] in RTL_LANGS
    Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL if rtl else Gtk.TextDirection.LTR)


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self._css_ready = False
        self._prov = None
        self.main_win = None
        self.journal_entries = []

    def _apply_css(self, *_):
        """Загружает тёмный или светлый CSS по теме системы."""
        sm = Adw.StyleManager.get_default()
        css = CSS_DARK if sm.get_dark() else CSS_LIGHT
        if hasattr(self._prov, "load_from_string"):
            self._prov.load_from_string(css)
        else:
            self._prov.load_from_data(css.encode())

    def make_window(self, page=None, size=(900, 800)):
        win = MainWindow(self, page, size)
        self.main_win = win
        return win

    # ── смена языка (мгновенно, всё встроено, интернет не нужен)
    def set_language(self, code):
        if code not in LANG_INDEX or code == current_lang():
            return
        set_lang(code)
        save_lang(code)
        apply_direction()
        self.rebuild()

    def rebuild(self):
        """Пересоздаёт окно на новом языке, сохраняя страницу и размер."""
        old = self.main_win
        page, size = None, (900, 800)
        if old is not None:
            page = old.stack.get_visible_child_name()
            if page == "sandbox":       # сессия песочницы всё равно будет закрыта
                page = "keys"
            w, h = old.get_width(), old.get_height()
            if w > 0 and h > 0:
                size = (w, h)
        win = self.make_window(page, size)
        win.present()
        if old is not None:
            old.close()

    def on_ui_ready(self):
        """Интерфейс построен. Переводы встроены, догружать ничего не нужно."""
        return None

    def do_activate(self):
        apply_direction()
        if not self._css_ready:
            self._css_ready = True
            sm = Adw.StyleManager.get_default()
            # тема приложения = тема системы (светлая/тёмная), без принудительной тёмной
            sm.set_color_scheme(Adw.ColorScheme.DEFAULT)
            self._prov = Gtk.CssProvider()
            self._apply_css()
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), self._prov,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            sm.connect("notify::dark", self._apply_css)
        win = self.props.active_window or self.make_window()
        win.present()
