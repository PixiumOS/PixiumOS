# -*- coding: utf-8 -*-
"""Цветовые палитры тёмной и светлой темы.
"""
from pixeltweak_bootstrap import core


# ── Палитры. Тёмная — ровно как в оригинале; светлая — под системную светлую тему.
DARK = dict(core.COLORS)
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


# Цвета пиксельного дизайна (как в EasyHelper) перекрывают значения выше.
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


# ── Градиент «оранжевый → фиолетовый». Края подобраны так, чтобы белый текст читался
#    (контраст ≥ 4.5:1) на обоих концах; в тёмной и светлой теме значения одинаковы.
_GRAD = dict(
    grad_from="#c2410c", grad_to="#7e22ce",
    grad_from_hover="#cf4510", grad_to_hover="#9333ea",
    grad_text="#ffffff",
)
DARK.update(_GRAD)
LIGHT.update(_GRAD)
