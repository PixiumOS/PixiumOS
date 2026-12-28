"""Палитра и сборка итогового CSS (без @define-color)."""
import re

from pixeltweak_assets import CSS_TEMPLATE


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

CSS = re.sub(r"@(\w+)", lambda m: COLORS[m.group(1)], CSS_TEMPLATE)
