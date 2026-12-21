# -*- coding: utf-8 -*-
"""Перевод уже построенных виджетов и замена отсутствующих иконок.
"""
from pixeltweak_bootstrap import core  # noqa: F401  (задаёт версии gi)
from gi.repository import Gtk, Adw, Gdk
from pixeltweak_i18n import tr


# ── Перевод виджетов страниц (заголовки, подписи, кнопки, списки)
def _bind(obj, prop, getter, setter):
    """Переводит текущее значение и все последующие (асинхронные обновления статусов)."""
    key = "_pt_last_" + prop      # последнее значение, которое мы сами записали
    flag = "_pt_bound_" + prop    # обработчик уже подключён (localize вызывается повторно)

    def apply(*_a):
        try:
            cur = getter()
        except Exception:  # noqa: BLE001
            return
        if not cur or cur == getattr(obj, key, None):
            return
        new = tr(cur)
        setattr(obj, key, new)
        if new != cur:
            setter(new)

    apply()
    if not getattr(obj, flag, False):
        setattr(obj, flag, True)
        obj.connect("notify::" + prop, apply)


def _bind_label(lbl):
    """Динамические подписи (статусы, интервал, «Демон: …» и т. п.), которые ядро
    обновляет само, уже после построения страницы."""
    if {"title", "subtitle"} & set(lbl.get_css_classes()):
        return  # внутренние подписи строк Adw — переводятся через свойства строки
    parent = lbl.get_parent()
    if isinstance(parent, Gtk.Button) and parent.get_label():
        return  # внутренняя подпись кнопки — переводится через label кнопки
    if lbl.get_use_markup() and "<" in (lbl.get_label() or ""):
        return  # не ломаем разметку Pango
    _bind(lbl, "label", lbl.get_label, lbl.set_label)


# Переводит пункты выпадающего списка, сохраняя выбор.
def _translate_combo(row):
    model = row.get_model()
    if not isinstance(model, Gtk.StringList):
        return
    items = [model.get_string(i) for i in range(model.get_n_items())]
    new = [tr(t) for t in items]
    if new == items:
        return
    selected = row.get_selected()
    row.freeze_notify()  # без промежуточных «selected = 0» для обработчиков ядра
    try:
        row.set_model(Gtk.StringList.new(new))
        row.set_selected(selected)
    finally:
        row.thaw_notify()


_FALLBACK_ICONS = (
    "dialog-information-symbolic", "help-about-symbolic",
    "emblem-system-symbolic", "preferences-system-symbolic",
    "applications-system-symbolic", "view-more-symbolic",
)


def _icon_theme():
    try:
        return Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
    except Exception:  # noqa: BLE001
        return None


# Первая из запасных иконок, которая есть в теме.
def _fallback_icon_name():
    theme = _icon_theme()
    if theme is None:
        return None
    for name in _FALLBACK_ICONS:
        try:
            if theme.has_icon(name):
                return name
        except Exception:  # noqa: BLE001
            pass
    return None


def _fix_missing_icon(img):
    """Если иконки нет в теме — подставляем запасную (или прячем), чтобы не было белого квадрата."""
    if getattr(img, "_pt_fixing", False):
        return
    try:
        name = img.get_icon_name()
    except Exception:  # noqa: BLE001
        return
    if not name:
        return
    theme = _icon_theme()
    if theme is None:
        return
    try:
        if theme.has_icon(name):
            return
    except Exception:  # noqa: BLE001
        return
    img._pt_fixing = True
    try:
        fb = _fallback_icon_name()
        if fb:
            img.set_from_icon_name(fb)
        else:
            img.set_visible(False)
    finally:
        img._pt_fixing = False


# Обходит дерево виджетов и переводит всё найденное; повторный вызов безопасен.
def localize(root):
    def visit(w):
        if isinstance(w, Adw.PreferencesGroup):
            _bind(w, "title", w.get_title, w.set_title)
            _bind(w, "description", w.get_description, w.set_description)
        elif isinstance(w, Adw.PreferencesRow):
            _bind(w, "title", w.get_title, w.set_title)
            if isinstance(w, Adw.ActionRow):
                _bind(w, "subtitle", w.get_subtitle, w.set_subtitle)
                try:
                    ico = w.get_icon_name()
                    theme = _icon_theme()
                    if ico and theme is not None and not theme.has_icon(ico):
                        fb = _fallback_icon_name()
                        if fb:
                            w.set_icon_name(fb)
                except Exception:  # noqa: BLE001
                    pass
            if isinstance(w, Adw.ComboRow):
                _translate_combo(w)
        elif isinstance(w, Gtk.Button):
            if w.get_label():
                _bind(w, "label", w.get_label, w.set_label)
        elif isinstance(w, Gtk.Label):
            _bind_label(w)
        elif isinstance(w, Gtk.Image):
            _fix_missing_icon(w)
            if not getattr(w, "_pt_icon_hooked", False):
                w._pt_icon_hooked = True
                w.connect("notify::icon-name", lambda img, _p: _fix_missing_icon(img))
        child = w.get_first_child()
        while child is not None:
            visit(child)
            child = child.get_next_sibling()

    visit(root)
