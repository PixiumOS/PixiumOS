"""Tweaks: пиксельные шрифты, палитры и CSS."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import sys
from gi.repository import GLib
from pixium_tweaks_core import core

# Код ниже ожидает, что __file__ указывает на файл запуска приложения.
__file__ = sys.modules["__main__"].__file__


# ── Пиксельные шрифты: Pixelify Sans (интерфейс) + GNU Unifont (запасной/моно)
def _pt_register_local_fonts():
    """Подключает .ttf/.otf из папок fonts/:
       ~/.local/share/pixeltweak/fonts, fonts/ рядом с программой,
       ~/.local/share/easyhelper/fonts (если шрифты уже лежат у EasyHelper)."""
    try:
        import ctypes
        import ctypes.util
        from pathlib import Path
        lib = ctypes.util.find_library("fontconfig")
        if not lib:
            return
        fc = ctypes.CDLL(lib)
        fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        fc.FcConfigAppFontAddFile.restype = ctypes.c_int
        data = Path(GLib.get_user_data_dir())
        for d in (data / "pixeltweak" / "fonts",
                  Path(__file__).resolve().parent / "fonts",
                  data / "easyhelper" / "fonts"):
            if d.is_dir():
                for p in sorted(list(d.glob("*.ttf")) + list(d.glob("*.otf"))):
                    fc.FcConfigAppFontAddFile(None, str(p).encode())
    except Exception as e:  # noqa: BLE001
        print("font register error:", e)

_pt_register_local_fonts()

# ── Палитры. Тёмная — ровно как в оригинале; светлая — под системную светлую тему.
DARK = dict(getattr(core, "COLORS", None) or {
    "window_bg": "#181326", "panel_bg": "#2a2142", "panel_bg2": "#1e182f",
    "border_color": "#4a3d6e", "accent_purple": "#a855f7", "accent_orange": "#c2410c",
    "text_neutral": "#e8e3f3", "text_muted": "#8f88a6", "shadow": "#0d0916",
    "hover": "#34285a", "checked": "#3b2d63", "accent_edge": "#6b21a8",
    "rowline": "#3a3058", "title": "#d8b4fe",
})

DARK.update(
    lang_bg="#0f1a3d", lang_fg="#ffffff", lang_hover="#1a2a68", lang_pop="#141f45",
    pop_bg="#2b2b2d", pop_list="#232325",
    wc_bg="rgba(255,255,255,0.10)", wc_hover="rgba(255,255,255,0.17)",
)

LIGHT = {
    "window_bg":     "#f3eefa",
    "panel_bg":      "#ffffff",
    "panel_bg2":     "#ece6f6",
    "border_color":  "#c8bbdc",
    "accent_purple": "#8a45f5",
    "accent_orange": "#e07000",
    "text_neutral":  "#241c34",
    "text_muted":    "#5d5070",
    "lang_bg":       "#e3eaff",
    "lang_fg":       "#14204a",
    "lang_hover":    "#d0dcff",
    "lang_pop":      "#ffffff",
    "pop_bg":        "#f6f4fa",
    "pop_list":      "#ffffff",
    "wc_bg":         "rgba(0,0,0,0.08)",
    "wc_hover":      "rgba(0,0,0,0.14)",
}

# ══════════════════════════════════════════════════════════════════════
#  ПИКСЕЛЬНЫЙ ДИЗАЙН (скопирован из EasyHelper)
#  Шрифт интерфейса: «Pixelify Sans», запасные: Silkscreen, Press Start 2P,
#  «Unifont» / «Unifont Upper» (покрывает CJK, хинди, корейский и т. д.)
# ══════════════════════════════════════════════════════════════════════
DARK.update(dict(
    window_bg="#181326", panel_bg="#2a2142", panel_bg2="#1e182f", border_color="#4a3d6e",
    accent_purple="#a855f7", text_neutral="#e8e3f3", text_muted="#a29bb8",
    shadow="#0d0916", hover="#34285a", checked="#3b2d63", accent_edge="#6b21a8",
    rowline="#3a3058", title="#d8b4fe",
    lang_bg="#2a2142", lang_fg="#e8e3f3", lang_hover="#34285a", lang_pop="#2a2142",
    pop_bg="#2a2142", pop_list="#1e182f", wc_bg="#2a2142", wc_hover="#34285a",
))

LIGHT.update(dict(
    window_bg="#f6f3fb", panel_bg="#ffffff", panel_bg2="#ece7f6", border_color="#b5a6d6",
    accent_purple="#a855f7", text_neutral="#241c3a", text_muted="#5f5778",
    shadow="#d6cde8", hover="#ece4fa", checked="#e3d6fb", accent_edge="#7e22ce",
    rowline="#e3dcf0", title="#7e22ce",
    lang_bg="#ffffff", lang_fg="#241c3a", lang_hover="#ece4fa", lang_pop="#ffffff",
    pop_bg="#ffffff", pop_list="#f6f3fb", wc_bg="#ffffff", wc_hover="#ece4fa",
))

PIXEL_CSS = """
* { font-family: 'Pixelify Sans', 'Silkscreen', 'Press Start 2P', 'Unifont', 'Unifont Upper', sans-serif; }
window, window.csd, window.csd > decoration, window.background,
window.dialog, window.messagedialog, dialog, dialog.csd { border-radius: 0; }
window.background { background-color: @window_bg; color: @text_neutral; }
 
/* ── шапка */
headerbar, window headerbar {
    background-image: none; background-color: @panel_bg2; box-shadow: none; border-radius: 0;
    border: none; border-bottom: 2px solid @border_color; color: @text_neutral; }
 
/* ── кнопки */
button, window headerbar button {
    border-radius: 0; border: 2px solid @border_color; background-image: none;
    background-color: @panel_bg; color: @text_neutral; box-shadow: 2px 2px 0 @shadow;
    padding: 4px 10px; outline: none; }
button:hover, window headerbar button:hover { background-image: none; background-color: @hover; }
button:active, button:checked, window headerbar button:active { box-shadow: none; background-color: @checked; }
button.suggested-action, button.accent-btn {
    background-image: none; background-color: @accent_purple; color: #ffffff; font-weight: 600;
    border: 2px solid @accent_edge; border-radius: 0; box-shadow: 3px 3px 0 @shadow; }
button.suggested-action:hover { background-color: #b66cfa; }
button.suggested-action:active { box-shadow: none; }
button.destructive-action, window headerbar button.destructive-action {
    background-image: none; background-color: #dc2626; color: #ffffff;
    border: 2px solid #7f1d1d; border-radius: 0; box-shadow: 3px 3px 0 @shadow; }
button.destructive-action:hover { background-color: #ef4444; }
button.destructive-action:active { box-shadow: none; }
 
/* ── «Журнал» и вкладки */
window headerbar button.log-btn {
    background-image: none; background-color: @panel_bg; color: @text_neutral;
    border: 2px solid @border_color; border-radius: 0; padding: 4px 12px; min-height: 28px;
    font-weight: 700; box-shadow: 2px 2px 0 @shadow; }
window headerbar button.log-btn:hover { background-image: none; background-color: @hover; }
window headerbar button.log-btn:active { box-shadow: none; }
.tab-switcher button, window headerbar .tab-switcher button {
    background-image: none; background-color: transparent; color: @text_neutral;
    border: 2px solid @border_color; border-radius: 0; margin: 0 4px; padding: 4px 14px;
    min-height: 28px; font-weight: 600; box-shadow: 2px 2px 0 @shadow; }
.tab-switcher button:hover, window headerbar .tab-switcher button:hover {
    background-image: none; background-color: @hover; }
.tab-switcher button:checked, window headerbar .tab-switcher button:checked {
    background-image: none; background-color: @checked; border-color: @accent_purple; box-shadow: none; }
.tab-bar { background-color: @panel_bg2; border-bottom: 2px solid @border_color; padding: 6px 8px; }
 
/* ── кнопка языка */
.lang-menu > button {
    background-image: none; background-color: @lang_bg; color: @lang_fg;
    border: 2px solid @border_color; border-radius: 0; padding: 4px 10px; min-height: 28px;
    box-shadow: 2px 2px 0 @shadow; }
.lang-menu > button:hover, .lang-menu > button:checked {
    background-image: none; background-color: @lang_hover; color: @lang_fg; }
.lang-menu > button:active { box-shadow: none; }
 
/* ── кнопки окна (свернуть / развернуть / закрыть) */
window headerbar windowcontrols button, window headerbar windowcontrols button.titlebutton {
    background-image: none; background-color: @wc_bg; color: @text_neutral;
    border: 2px solid @border_color; border-radius: 0; box-shadow: 2px 2px 0 @shadow;
    min-width: 22px; min-height: 22px; padding: 2px 4px; outline: none; }
window headerbar windowcontrols button:hover, window headerbar windowcontrols button:focus,
window headerbar windowcontrols button:focus-visible {
    background-image: none; background-color: @wc_hover; border-radius: 0; }
window headerbar windowcontrols button:active, window headerbar windowcontrols button:checked {
    background-image: none; background-color: @checked; box-shadow: none; border-radius: 0; }
 
/* ── поп-ап меню, выбор языка, подсказки, тосты */
popover > contents, popover.lang-pop > contents, popover.menu > contents {
    background-color: @panel_bg; color: @text_neutral; border: 2px solid @border_color;
    border-radius: 0; box-shadow: 4px 4px 0 @shadow; padding: 8px; }
popover > arrow { background: transparent; border: none; box-shadow: none; }
popover list, popover row, popover modelbutton { background: transparent; border-radius: 0; }
popover row:hover, popover modelbutton:hover { background-color: @hover; }
.lang-search, searchentry.lang-search {
    background-image: none; background-color: @panel_bg; color: @text_neutral;
    border: 2px solid @border_color; border-radius: 0; box-shadow: none; min-height: 36px; margin-bottom: 8px; }
.lang-search:focus-within { border-color: @accent_purple; box-shadow: 2px 2px 0 @accent_purple; }
.lang-list { background-color: @pop_list; color: @text_neutral; border: 2px solid @border_color; border-radius: 0; }
.lang-list > row { background-color: transparent; color: @text_neutral; border-radius: 0;
    border-bottom: 2px solid @rowline; padding: 7px 12px; font-weight: 500; }
.lang-list > row:last-child { border-bottom: none; }
.lang-list > row:hover { background-color: @hover; }
.lang-list > row:active, .lang-list > row:selected { background-color: @checked; }
.lang-list > row.active { background-color: @checked; }
tooltip, tooltip.background {
    background-color: @panel_bg; color: @text_neutral; border: 2px solid @border_color;
    border-radius: 0; box-shadow: 3px 3px 0 @shadow; }
tooltip > box { background: transparent; }
toast { background-color: @panel_bg; color: @text_neutral; border: 2px solid @border_color;
    border-radius: 0; box-shadow: 3px 3px 0 @shadow; }
 
/* ── диалоги (Adw.MessageDialog / AlertDialog) */
window.messagedialog, window.dialog, dialog.alert, .alert-sheet {
    background-color: @window_bg; color: @text_neutral; border: 2px solid @border_color;
    border-radius: 0; box-shadow: 4px 4px 0 @shadow; }
 
/* ── карточки, списки, строки */
list.boxed-list, list.card, .card, .boxed-list {
    background-color: @panel_bg; color: @text_neutral; border: 2px solid @border_color;
    border-radius: 0; box-shadow: 4px 4px 0 @shadow; }
list.boxed-list > row, list.card > row, row, row.activatable, row.card {
    border-radius: 0; background-color: transparent; }
list.boxed-list > row, list.card > row { border-bottom: 2px solid @rowline; }
list.boxed-list > row:last-child, list.card > row:last-child { border-bottom: none; }
row:hover { background-color: @hover; }
preferencesgroup > box > label.heading, preferencesgroup > box > box > label.heading,
.title-1, .title-2, .title-3, .title-4, .heading { color: @title; font-weight: 700; }
.dim-label, .dim, .caption, row subtitle, row .subtitle { color: @text_muted; }
 
/* ── поля ввода, выпадающие списки, счётчики */
entry, searchentry, spinbutton, spinbutton text, dropdown > button, combobox > box > button,
row.entry, row.spin, row.combo {
    background-image: none; background-color: @panel_bg; color: @text_neutral;
    border: 2px solid @border_color; border-radius: 0; box-shadow: none; }
entry:focus-within, searchentry:focus-within, spinbutton:focus-within {
    border-color: @accent_purple; box-shadow: 2px 2px 0 @accent_purple; }
spinbutton button { border-radius: 0; box-shadow: none; border-width: 0 0 0 2px; }
 
/* ── переключатели, чекбоксы, ползунки, прогресс */
switch { border-radius: 0; border: 2px solid @border_color; background-color: @panel_bg2; box-shadow: none; }
switch:checked { background-color: @accent_purple; border-color: @accent_edge; }
switch slider { border-radius: 0; background-color: @text_neutral; background-image: none;
    border: 2px solid @shadow; box-shadow: none; }
check, radio { border-radius: 0; border: 2px solid @border_color; background-color: @panel_bg; background-image: none; }
check:checked, radio:checked { background-color: @accent_purple; border-color: @accent_edge; color: #ffffff; }
scale trough, scale highlight, progressbar trough, progressbar progress, levelbar trough, levelbar block {
    border-radius: 0; }
scale trough, progressbar trough { background-color: @panel_bg2; border: 2px solid @border_color; min-height: 8px; }
scale highlight, progressbar progress { background-color: @accent_purple; border: none; }
scale slider { border-radius: 0; background-color: @accent_purple; background-image: none;
    border: 2px solid @accent_edge; box-shadow: none; min-width: 14px; min-height: 14px; }
 
/* ── полосы прокрутки */
scrollbar trough { background-color: @panel_bg; border-radius: 0; }
scrollbar slider { background-color: @accent_purple; border: 2px solid @accent_edge; border-radius: 0;
    min-width: 10px; min-height: 10px; }
scrolledwindow, viewport { background-color: transparent; }
"""

# ── Градиент «оранжевый → фиолетовый». Края подобраны так, чтобы белый текст читался
#    (контраст ≥ 4.5:1) на обоих концах; в тёмной и светлой теме значения одинаковы.
_pt_GRAD = dict(
    grad_from="#c2410c", grad_to="#7e22ce",
    grad_from_hover="#cf4510", grad_to_hover="#9333ea",
    grad_text="#ffffff",
)

DARK.update(_pt_GRAD)

LIGHT.update(_pt_GRAD)

GRADIENT_CSS = """
/* ── главные кнопки */
button.suggested-action, button.accent-btn {
    background-image: linear-gradient(to right, @grad_from, @grad_to);
    background-color: @grad_to; color: @grad_text; border-color: @accent_edge; }
button.suggested-action:hover, button.accent-btn:hover {
    background-image: linear-gradient(to right, @grad_from_hover, @grad_to_hover); }
button.suggested-action:active, button.accent-btn:active {
    background-image: linear-gradient(to right, @grad_from, @grad_to); }
/* заблокированная (например, во время задачи) — без градиента, текст остаётся читаемым */
button.suggested-action:disabled, button.accent-btn:disabled {
    background-image: none; background-color: @panel_bg2; color: @text_muted;
    border-color: @border_color; box-shadow: none; }

/* ── переключатели */
switch:checked {
    background-image: linear-gradient(to right, @grad_from, @grad_to);
    background-color: @grad_to; border-color: @accent_edge; }
switch:checked slider { background-color: #ffffff; border-color: @accent_edge; }

/* ── активная вкладка */
.tab-switcher button:checked, window headerbar .tab-switcher button:checked {
    background-image: linear-gradient(to right, @grad_from, @grad_to);
    background-color: @grad_to; color: @grad_text; border-color: @accent_edge; }

/* ── шапка и вторая строка вкладок: едва заметный оттенок */
headerbar, window headerbar, .tab-bar {
    background-image: linear-gradient(to right, alpha(@grad_from, 0.16), alpha(@grad_to, 0.16)); }

/* ── ползунки и прогресс */
scale highlight, progressbar progress {
    background-image: linear-gradient(to right, @grad_from, @grad_to); background-color: @grad_to; }
"""

# Оформление поверх ядра:
#  • кнопка языка — компактная, тёмно-синяя, как на фото;
#  • окно выбора языка — с поиском и двумя колонками (родное и английское название);
#  • «Журнал» и вкладки сверху — скруглённые, с фиолетовой обводкой;
#  • кнопки окна (свернуть / развернуть / закрыть) — без фиолетового свечения;
#  • вторая строка со вкладками для узкого окна.
LANG_CSS = """
/* ── кнопка языка ── */
.lang-menu > button {
    background-image: none;
    background-color: @lang_bg;
    color: @lang_fg;
    border: none;
    border-radius: 10px;
    padding: 2px 10px;
    min-height: 28px;
    box-shadow: none;
    outline: none;
}
.lang-menu > button:hover,
.lang-menu > button:checked {
    background-image: none;
    background-color: @lang_hover;
    color: @lang_fg;
}
.lang-menu .lang-name {
    font-weight: 700;
    color: @lang_fg;
}
.lang-menu .lang-globe {
    font-size: 15px;
}
.lang-menu image {
    color: @lang_fg;
}
 
/* ── окно выбора языка ── */
popover.lang-pop > contents {
    background-color: @pop_bg;
    color: @text_neutral;
    border-radius: 16px;
    border: 1px solid @border_color;
    padding: 10px;
}
.lang-search {
    background-image: none;
    background-color: @pop_list;
    color: @text_neutral;
    border: 1px solid @border_color;
    border-radius: 9px;
    min-height: 36px;
    margin-bottom: 8px;
    box-shadow: none;
}
.lang-search:focus-within {
    border-color: @accent_purple;
    box-shadow: 0 0 0 1px @accent_purple;
}
.lang-list {
    background-color: @pop_list;
    color: @text_neutral;
    border-radius: 6px;
}
.lang-list > row {
    background-color: transparent;
    color: @text_neutral;
    padding: 7px 12px;
    font-weight: 500;
}
.lang-list > row:hover {
    background-color: alpha(@text_neutral, 0.10);
}
.lang-list > row:active,
.lang-list > row:selected {
    background-color: alpha(@text_neutral, 0.16);
}
.lang-list > row.active {
    background-color: alpha(@text_neutral, 0.06);
}
.lang-sub {
    font-size: 11px;
    color: @text_muted;
}
.lang-check {
    color: @text_neutral;
}
 
/* ── «Журнал» и вкладки сверху ── */
window headerbar button.log-btn {
    background-image: none;
    background-color: alpha(@accent_purple, 0.20);
    color: @text_neutral;
    border: 1px solid @accent_purple;
    border-radius: 9px;
    padding: 2px 12px;
    min-height: 28px;
    font-weight: 700;
    box-shadow: inset 0 0 0 1px alpha(@accent_purple, 0.25);
    outline: none;
}
window headerbar button.log-btn:hover {
    background-image: none;
    background-color: alpha(@accent_purple, 0.32);
}
.tab-switcher button,
window headerbar .tab-switcher button {
    background-image: none;
    background-color: alpha(@accent_purple, 0.12);
    color: @text_neutral;
    border: 1px solid alpha(@accent_purple, 0.70);
    border-radius: 9px;
    margin: 0 3px;
    padding: 2px 12px;
    min-height: 28px;
    font-weight: 600;
    box-shadow: none;
    outline: none;
}
.tab-switcher button:hover,
window headerbar .tab-switcher button:hover {
    background-image: none;
    background-color: alpha(@accent_purple, 0.24);
}
.tab-switcher button:checked,
window headerbar .tab-switcher button:checked {
    background-image: none;
    background-color: alpha(@accent_purple, 0.40);
    border-color: @accent_purple;
    box-shadow: inset 0 0 0 1px alpha(@accent_purple, 0.30);
}
.tab-bar {
    background-color: @panel_bg;
    border-bottom: 1px solid @border_color;
    padding: 5px 8px;
}
 
/* ── кнопки окна: просто серые кружки, без фиолетового ── */
window headerbar windowcontrols button,
window headerbar windowcontrols button.titlebutton {
    background-image: none;
    background-color: @wc_bg;
    color: @text_neutral;
    border: none;
    box-shadow: none;
    outline: none;
}
window headerbar windowcontrols button:hover,
window headerbar windowcontrols button:active,
window headerbar windowcontrols button:focus,
window headerbar windowcontrols button:focus-visible,
window headerbar windowcontrols button:checked {
    background-image: none;
    background-color: @wc_hover;
    color: @text_neutral;
    border: none;
    box-shadow: none;
    outline: none;
}
"""
