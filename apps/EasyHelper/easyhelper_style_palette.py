from easyhelper_style_template import _CSS_TPL


 
_PAL_DARK = dict(
    bg="#181326", fg="#e8e3f3", bar="#1e182f", edge="#4a3d6e", shadow="#0d0916", accent="#a855f7",
    accent_edge="#6b21a8", sub="#a29bb8", title="#d8b4fe", dim="#8f88a6", card="#2a2142", rowline="#3a3058",
    keycap="#3f3162", keycap_edge="#1b1430", keycap_fg="#f3e8ff", cmd="#e9d5ff", ghost_hover="#34285a",
    hover="#34285a", checked="#3b2d63", warn="#fca5a5", ok="#86efac")
_PAL_LIGHT = dict(
    bg="#f6f3fb", fg="#241c3a", bar="#ece7f6", edge="#b5a6d6", shadow="#d6cde8", accent="#a855f7",
    accent_edge="#7e22ce", sub="#5f5778", title="#7e22ce", dim="#6b6482", card="#ffffff", rowline="#e3dcf0",
    keycap="#ece4fa", keycap_edge="#c9bde3", keycap_fg="#3b1f6b", cmd="#581c87", ghost_hover="#ece4fa",
    hover="#ece4fa", checked="#e3d6fb", warn="#b91c1c", ok="#15803d")
 
# Градиент «оранжевый → фиолетовый» (как в PixelTweak). Края подобраны так, чтобы белый текст
# читался (контраст ≥ 4.5:1) на обоих концах; в тёмной и светлой теме значения одинаковы.
_GRAD = dict(
    grad_from="#c2410c", grad_to="#7e22ce",
    grad_from_hover="#cf4510", grad_to_hover="#9333ea",
    grad_text="#ffffff")
_PAL_DARK.update(_GRAD)
_PAL_LIGHT.update(_GRAD)

CSS_DARK = _CSS_TPL.substitute(_PAL_DARK)
CSS_LIGHT = _CSS_TPL.substitute(_PAL_LIGHT)
