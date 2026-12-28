"""Редактор сочетаний клавиш GNOME."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
from gi.repository import Adw, GLib, Gdk, Gio, Gtk
from pixium_i18n import _
from pixium_utils import settings
from pixium_widgets import button, form


SCHEMA_IDS = ("org.gnome.desktop.wm.keybindings", "org.gnome.shell.keybindings",
              "org.gnome.mutter.keybindings", "org.gnome.settings-daemon.plugins.media-keys")

CUSTOM = "org.gnome.settings-daemon.plugins.media-keys"


def capture(win, apply):
    d = Adw.MessageDialog(transient_for=win, heading=_("Press the new shortcut"), body="Esc / ⌫")
    d.add_response("no", _("Cancel"))
    d.add_response("reset", _("Reset"))
    d.connect("response", lambda w, r: r == "reset" and apply(None))
    keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)

    def pressed(_c, val, _code, state):
        if (Gdk.keyval_name(val) or "").endswith(("_L", "_R", "_Shift")):
            return True
        mods = state & Gtk.accelerator_get_default_mod_mask()
        if val != Gdk.KEY_Escape:
            apply("" if val == Gdk.KEY_BackSpace and not mods else Gtk.accelerator_name(val, mods))
        d.close()
        return True

    keys.connect("key-pressed", pressed)
    d.add_controller(keys)
    d.present()
    d.get_surface().inhibit_system_shortcuts(None)


def shortcut_row(title, s, key):
    def show():
        v = s.get_value(key).unpack()
        out = []
        for a in ([v] if isinstance(v, str) else v):
            ok, val, mods = Gtk.accelerator_parse(a)
            if ok and val:
                out.append(Gtk.accelerator_get_label(val, mods))
        return ", ".join(out) or _("Disabled")

    def apply(a):
        if a is None:
            s.reset(key)
        elif s.get_value(key).get_type_string() == "s":
            s.set_string(key, a)
        else:
            s.set_strv(key, [a] if a else [])
        label.set_label(show())

    r = Adw.ActionRow(title=title, activatable=True, use_markup=False)
    label = Gtk.Label(label=show())
    r.add_suffix(label)
    r.connect("activated", lambda w: capture(w.get_root(), apply))
    return r


def custom_rows(group):
    base = settings(CUSTOM, "custom-keybindings")
    if not base:
        return
    for path in base.get_strv("custom-keybindings"):
        s = Gio.Settings.new_with_path(CUSTOM + ".custom-keybinding", path)
        group.add(shortcut_row(s.get_string("name"), s, "binding"))

    def add(row):
        def done(name, command):
            paths = base.get_strv("custom-keybindings")
            n = 0
            while (path := f"/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom{n}/") in paths:
                n += 1
            s = Gio.Settings.new_with_path(CUSTOM + ".custom-keybinding", path)
            s.set_string("name", name)
            s.set_string("command", command)
            base.set_strv("custom-keybindings", paths + [path])
            capture(win, lambda a: s.set_string("binding", a or ""))

        win = row.get_root()
        form(win, "Add Custom Shortcut…", [("Name", ""), ("Command", "")], done)

    group.add(button("Add Custom Shortcut…", add))


def shortcuts_window(row):
    w = Adw.PreferencesWindow(transient_for=row.get_root(), title=_("Keyboard Shortcuts"), modal=True,
                              search_enabled=True)
    page = Adw.PreferencesPage()
    seen = set()
    for title, entries in KEYBINDINGS:
        group = Adw.PreferencesGroup(title=GLib.markup_escape_text(_(title)))
        for schema, key, label in entries:
            x = schema and settings(schema, key)
            if x and (schema, key) not in seen:
                seen.add((schema, key))
                group.add(shortcut_row(_(label), x, key))
        page.add(group)
    group = Adw.PreferencesGroup(title=_("Custom Shortcuts"))
    custom_rows(group)
    page.add(group)
    w.add(page)
    w.present()

KEYBINDINGS = [('Sound and Media', [('org.gnome.settings-daemon.plugins.media-keys', 'volume-mute', 'Volume mute/unmute'), ('org.gnome.settings-daemon.plugins.media-keys', 'volume-down', 'Volume down'), ('org.gnome.settings-daemon.plugins.media-keys', 'volume-up', 'Volume up'), ('org.gnome.settings-daemon.plugins.media-keys', 'mic-mute', 'Microphone mute/unmute'), ('org.gnome.settings-daemon.plugins.media-keys', 'media', 'Launch media player'), ('org.gnome.settings-daemon.plugins.media-keys', 'play', 'Play (or play/pause)'), ('org.gnome.settings-daemon.plugins.media-keys', 'pause', 'Pause playback'), ('org.gnome.settings-daemon.plugins.media-keys', 'stop', 'Stop playback'), ('org.gnome.settings-daemon.plugins.media-keys', 'previous', 'Previous track'), ('org.gnome.settings-daemon.plugins.media-keys', 'next', 'Next track'), ('org.gnome.settings-daemon.plugins.media-keys', 'eject', 'Eject')]), ('Typing', [('org.gnome.desktop.wm.keybindings', 'switch-input-source', 'Switch to next input source'), ('org.gnome.desktop.wm.keybindings', 'switch-input-source-backward', 'Switch to previous input source')]), ('Launchers', [('org.gnome.settings-daemon.plugins.media-keys', 'help', 'Launch help browser'), ('org.gnome.settings-daemon.plugins.media-keys', 'control-center', 'Settings'), ('org.gnome.settings-daemon.plugins.media-keys', 'calculator', 'Launch calculator'), ('org.gnome.settings-daemon.plugins.media-keys', 'email', 'Launch email client'), ('org.gnome.settings-daemon.plugins.media-keys', 'www', 'Launch web browser'), ('org.gnome.settings-daemon.plugins.media-keys', 'home', 'Home folder'), ('org.gnome.settings-daemon.plugins.media-keys', 'search', 'Search')]), ('System', [('org.gnome.settings-daemon.plugins.media-keys', 'logout', 'Log out'), ('org.gnome.settings-daemon.plugins.media-keys', 'screensaver', 'Lock screen')]), ('Accessibility', [('org.gnome.settings-daemon.plugins.media-keys', 'magnifier', 'Turn zoom on or off'), ('org.gnome.settings-daemon.plugins.media-keys', 'magnifier-zoom-in', 'Zoom in'), ('org.gnome.settings-daemon.plugins.media-keys', 'magnifier-zoom-out', 'Zoom out'), ('org.gnome.settings-daemon.plugins.media-keys', 'screenreader', 'Turn screen reader on or off'), ('org.gnome.settings-daemon.plugins.media-keys', 'on-screen-keyboard', 'Turn on-screen keyboard on or off'), ('org.gnome.settings-daemon.plugins.media-keys', 'increase-text-size', 'Increase text size'), ('org.gnome.settings-daemon.plugins.media-keys', 'decrease-text-size', 'Decrease text size'), ('org.gnome.settings-daemon.plugins.media-keys', 'toggle-contrast', 'High contrast on or off')])]


def reset_shortcuts(row):
    def done():
        for _title, entries in KEYBINDINGS:
            for schema, key, _label in entries:
                s = schema and settings(schema, key)
                if s:
                    s.reset(key)

    form(row.get_root(), "Reset All…", [], done)
