# -*- coding: utf-8 -*-
"""CSS поверх ядра и подстановка в него цветов палитры.
"""
import re

from pixeltweak_bootstrap import core
from pixeltweak_theme import DARK


# ══════════════════════════════════════════════════════════════════════
#  ПИКСЕЛЬНЫЙ ДИЗАЙН (скопирован из EasyHelper)
#  Шрифт интерфейса: «Pixelify Sans», запасные: Silkscreen, Press Start 2P,
#  «Unifont» / «Unifont Upper» (покрывает CJK, хинди, корейский и т. д.)
# ══════════════════════════════════════════════════════════════════════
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


def build_css(palette):
    """Склеивает CSS ядра и слоя интерфейса, заменяя @имя на цвет из palette.
    Чего нет в palette, берётся из тёмной палитры."""
    return re.sub(
        r"@(\w+)",
        lambda m: palette.get(m.group(1)) or DARK[m.group(1)],
        core.CSS_TEMPLATE + LANG_CSS + PIXEL_CSS + GRADIENT_CSS,
    )
