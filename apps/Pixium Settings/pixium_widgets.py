"""Переиспользуемые строки, диалоги и фоновые задачи для страниц настроек."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import threading
from gi.repository import Adw, GLib, Gtk
from pixium_i18n import _
from pixium_utils import settings


# ── rows ─────────────────────────────────────────────────────────────
def info(title, value):
    r = Adw.ActionRow(title=_(title), use_markup=False)
    r.add_suffix(Gtk.Label(label=str(value or _("Unknown")), wrap=True, selectable=True,
                           xalign=1, max_width_chars=34))
    return r


def name_row(title, subtitle=""):
    return Adw.ActionRow(title=title, subtitle=subtitle, use_markup=False)


def switch(title, schema, key, invert=False):
    s = settings(schema, key)
    if not s:
        return None
    r = Adw.SwitchRow(title=_(title), active=s.get_boolean(key) != invert)
    r.connect("notify::active", lambda w, p: s.set_boolean(key, w.get_active() != invert))
    return r


# Выпадающий список; неизвестное текущее значение добавляется в начало.
def choice(title, values, labels, current, apply):
    values, labels = list(values), list(labels)
    if current not in values and current not in (None, ""):
        values, labels = [current] + values, [str(current)] + labels
    r = Adw.ComboRow(title=_(title), model=Gtk.StringList.new([_(x) for x in labels]))
    if current in values:
        r.set_selected(values.index(current))
    r.connect("notify::selected", lambda w, p: apply(values[w.get_selected()]))
    return r


def combo(title, schema, key, options):
    s = settings(schema, key)
    if not s:
        return None
    var = s.get_value(key)
    values, labels = list(options), list(options.values())
    if var.unpack() not in values:
        values.append(var.unpack())
        labels.append(str(var.unpack()))
    return choice(title, values, labels, var.unpack(),
                  lambda v: s.set_value(key, GLib.Variant(var.get_type_string(), v)))


def scale_row(title, value, lo, hi, apply):
    r = Adw.ActionRow(title=_(title))
    w = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, (hi - lo) / 100)
    w.set_value(value)
    w.set_size_request(220, -1)
    w.connect("value-changed", lambda x: apply(x.get_value()))
    r.add_suffix(w)
    return r


def scale(title, schema, key, lo, hi):
    s = settings(schema, key)
    return s and scale_row(title, s.get_double(key), lo, hi, lambda v: s.set_double(key, v))


# ── dialogs and background jobs ──────────────────────────────────────
def message(win, text):
    d = Adw.MessageDialog(transient_for=win, body=text)
    d.add_response("ok", _("OK"))
    d.present()


def button(title, click, subtitle=""):
    r = Adw.ActionRow(title=_(title), subtitle=subtitle, activatable=True, use_markup=False)
    r.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
    r.connect("activated", click)
    return r


# Модальный диалог-форма для ввода нескольких значений.
def form(win, title, fields, done, remove=None):
    d = Adw.MessageDialog(transient_for=win, heading=_(title))
    box = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
    rows = []
    for label, value in fields:
        if isinstance(value, bool):
            r = Adw.SwitchRow(title=_(label), active=value)
        else:
            r = (Adw.PasswordEntryRow if label == "Password" else Adw.EntryRow)(title=_(label))
            r.set_text(value)
        box.append(r)
        rows.append(r)
    if rows:
        d.set_extra_child(box)
    if remove:
        d.add_response("rm", _("Remove"))
        d.set_response_appearance("rm", Adw.ResponseAppearance.DESTRUCTIVE)
    d.add_response("no", _("Cancel"))
    d.add_response("ok", _("OK"))
    d.connect("response", lambda w, res: res == "rm" and remove() or res == "ok" and done(
        *[r.get_active() if isinstance(r, Adw.SwitchRow) else r.get_text() for r in rows]))
    d.present()


def list_switch(title, schema, key, item):
    s = settings(schema, key)
    if not s:
        return None
    r = Adw.SwitchRow(title=_(title), active=item in s.get_strv(key))
    r.connect("notify::active", lambda w, p: s.set_strv(
        key, [x for x in s.get_strv(key) if x != item] + ([item] if w.get_active() else [])))
    return r


# Выполняет операцию в фоне, затем обновляет страницу и показывает ошибку.
def task(win, fn):
    def finish(err):
        win.show_panel(None, win.side.get_selected_row())
        if err:
            message(win, err)

    def work():
        try:
            err = fn()
        except Exception as e:
            err = str(e)
        GLib.idle_add(finish, err if isinstance(err, str) else "")

    threading.Thread(target=work, daemon=True).start()


def dswitch(title, active, fn):
    r = Adw.SwitchRow(title=_(title), active=active, use_markup=False)
    r.connect("notify::active", lambda w, p: task(w.get_root(), lambda: fn(w.get_active())))
    return r
