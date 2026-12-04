"""
Пиксельная тема оформления: палитра и CSS для GTK4.
Цвета подставляются Python'ом вместо @имя (без @define-color).
"""
import re

COLORS = {
    "window_bg":     "#191424",
    "panel_bg":      "#241c34",
    "panel_bg2":     "#2b2140",
    "border_color":  "#4a3d5a",
    "accent_purple": "#a259ff",
    "accent_orange": "#ff8800",
    "text_neutral":  "#e4dcf0",
    "text_muted":    "#b5a8c8",
}

CSS_TEMPLATE = """
/* ─── База окна ─────────────────────────────────────────────── */
window, .background {
    background-color: @window_bg;
    color: @text_neutral;
}

headerbar {
    background-color: @panel_bg;
    border-bottom: 2px solid @border_color;
    box-shadow: none;
}

/* ─── Квадратные элементы ──────────────────────────────────── */
button, entry, spinbutton, dropdown, row, .card,
preferencesgroup, preferencespage, listbox, menubutton > button {
    border-radius: 0;
    box-shadow: none;
}

button {
    border: 1px solid @border_color;
    background-color: @panel_bg2;
    color: @text_neutral;
    font-weight: 600;
    transition: 80ms ease;
    box-shadow: none;
    outline: none;
}

button:hover {
    background-color: @accent_purple;
    color: #ffffff;
    border-color: @accent_purple;
}

button:disabled {
    opacity: 0.5;
}

button.suggested-action {
    background-color: @accent_purple;
    color: #ffffff;
    border-color: @accent_purple;
}
button.suggested-action:hover {
    background-color: @accent_orange;
    color: #000000;
    border-color: @accent_orange;
}

button.destructive-action {
    background-color: @accent_orange;
    color: #000000;
    border-color: @accent_orange;
}

/* ─── Switch (ползунок) ────────────────────────────────────── */
switch {
    background-color: @panel_bg2;
    border: 1px solid @border_color;
    border-radius: 0;
    box-shadow: none;
    outline: none;
    min-width: 46px;
    min-height: 24px;
}
switch:checked {
    background-color: @accent_purple;
    border-color: @accent_purple;
}
switch > slider, switch > image, switch > * {
    background-color: @text_neutral;
    border-radius: 0;
    border: none;
    box-shadow: none;
    min-width: 18px;
    min-height: 18px;
}
switch:checked > slider,
switch:checked > image,
switch:checked > * {
    background-color: #ffffff;
}

/* ─── Entry / SpinButton ───────────────────────────────────── */
entry, spinbutton {
    background-color: @panel_bg2;
    border: 1px solid @border_color;
    color: @text_neutral;
    font-family: monospace;
    box-shadow: none;
    outline: none;
}

entry > text, spinbutton > text {
    background-color: transparent;
    color: @text_neutral;
    box-shadow: none;
    outline: none;
    border: none;
}

entry:focus, entry:focus-within,
spinbutton:focus, spinbutton:focus-within,
entry:focus-visible, spinbutton:focus-visible {
    outline: none;
    box-shadow: none;
    border: 1px solid @accent_purple;
}

/* ─── SpinButton: кнопки +/− ───────────────────────────────── */
spinbutton > button, spinbutton button {
    background-color: @panel_bg;
    border: 1px solid @border_color;
    color: @text_neutral;
    border-radius: 0;
    box-shadow: none;
    outline: none;
    min-width: 24px;
    min-height: 24px;
}
spinbutton > button:hover, spinbutton button:hover {
    background-color: @accent_purple;
    color: #ffffff;
    border-color: @accent_purple;
}
spinbutton > button > image, spinbutton > button image {
    color: @text_neutral;
    background: transparent;
}

/* ─── Popover ──────────────────────────────────────────────── */
popover,
popover.background,
popover.menu,
popover.menu.background,
.background.popover,
dropdown popover,
dropdown.popover,
.combo popover,
.combo.popover,
menubutton popover,
menubutton.popover,
spinbutton popover,
spinbutton.popover {
    background-color: @panel_bg2;
    color: @text_neutral;
    border: 1px solid @border_color;
    border-radius: 0;
    box-shadow: none;
    padding: 0;
}

popover > contents,
popover.background > contents {
    background-color: transparent;
    border: none;
    border-radius: 0;
    box-shadow: none;
    padding: 4px;
}

/* Стрелка поповера (скрыта через CSS + set_has_arrow(False)) */
popover > arrow,
popover.background > arrow,
popover.menu > arrow {
    opacity: 0;
    min-width: 0;
    min-height: 0;
    padding: 0;
    margin: 0;
    border: none;
    background: transparent;
}

popover *,
popover.background *,
dropdown popover *,
.combo popover * {
    box-shadow: none;
    outline: none;
}

/* Строки внутри поповера */
popover modelbutton,
popover menuitem,
popover listview,
popover listview row,
popover list,
popover list row,
dropdown popover row,
.combo popover row {
    background-color: transparent;
    color: @text_neutral;
    border-radius: 0;
    box-shadow: none;
    padding: 6px 10px;
}

popover modelbutton:hover,
popover menuitem:hover,
popover listview row:hover,
popover list row:hover,
dropdown popover row:hover,
.combo popover row:hover {
    background-color: @accent_purple;
    color: #ffffff;
}

popover modelbutton:checked,
popover menuitem:checked,
popover listview row:selected,
popover list row:selected,
dropdown popover row:selected,
.combo popover row:selected {
    background-color: @accent_purple;
    color: #ffffff;
}

/* ─── Чекбоксы / радио ─────────────────────────────────────── */
checkbutton check,
check,
radio {
    background-color: @panel_bg;
    border: 2px solid @border_color;
    border-radius: 0;
    box-shadow: none;
    color: transparent;
    min-width: 14px;
    min-height: 14px;
}

checkbutton check:checked,
check:checked,
radio:checked {
    background-color: @accent_purple;
    border-color: @accent_purple;
    color: #ffffff;
}

checkbutton check:indeterminate,
check:indeterminate {
    background-color: @accent_orange;
    border-color: @accent_orange;
    color: #000000;
}

/* ─── Скроллбар ────────────────────────────────────────────── */
scrollbar, scrollbar > range, scrollbar > range > trough {
    background-color: transparent;
    border-radius: 0;
    box-shadow: none;
}
scrollbar slider {
    background-color: @border_color;
    border-radius: 0;
    border: none;
    box-shadow: none;
    min-width: 6px;
    min-height: 6px;
}
scrollbar slider:hover {
    background-color: @accent_purple;
}

/* ─── Строки и группы ──────────────────────────────────────── */
row {
    background-color: @panel_bg;
    border-bottom: 1px solid @border_color;
}

row.activatable:hover,
row:focus {
    background-color: @panel_bg2;
    outline: none;
    box-shadow: none;
}

preferencesgroup > box > label {
    color: @accent_purple;
    font-weight: 700;
}

/* Строка статуса */
row.status-row {
    background-color: @panel_bg2;
}
row.status-row > box > label.subtitle {
    color: @accent_purple;
    font-family: monospace;
    font-weight: 600;
}
row.status-row > box > label.title {
    color: @text_muted;
    font-size: 0.85em;
    font-weight: 500;
}

/* ─── Выделение текста ─────────────────────────────────────── */
selection, *:selected {
    background-color: @accent_purple;
    color: #ffffff;
}

/* ─── Тост / tooltip / окно диалога ────────────────────────── */
toast, toast > widget {
    background-color: @panel_bg2;
    color: @text_neutral;
    border: 1px solid @accent_purple;
    border-radius: 0;
    box-shadow: none;
}

tooltip, tooltip > box, tooltip > box > label {
    background-color: @panel_bg2;
    color: @text_neutral;
    border: 1px solid @border_color;
    border-radius: 0;
    box-shadow: none;
}

dialog, .dialog, window.dialog, window.dialog .background {
    background-color: @window_bg;
    border-radius: 0;
    box-shadow: none;
}

/* ─── Кнопки управления окном ──────────────────────────────── */
windowcontrols > button {
    border-radius: 0;
    background-color: transparent;
    border: 1px solid transparent;
}
windowcontrols > button:hover {
    background-color: @accent_purple;
    border-color: @accent_purple;
}
windowcontrols > button > image {
    color: @text_neutral;
}
"""

CSS = re.sub(r"@(\w+)", lambda m: COLORS[m.group(1)], CSS_TEMPLATE)
