"""EasyHelper: шрифты, палитры и CSS-шаблон."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)


# ════════════════════════════════════════════════════════════════════
#  СТИЛИ
#  Окно прозрачное "в целом", но все части интерфейса, кроме терминала,
#  закрашены непрозрачным цветом (.opaque-bg). Поэтому прозрачным
#  остаётся только терминал.
#  Два набора: тёмный и светлый — выбирается по теме системы.
# ════════════════════════════════════════════════════════════════════
from string import Template  # noqa: E402

# Пиксельные шрифты: интерфейс — Pixelify Sans, моноширинный/запасной — GNU Unifont
PIXEL_UI_FONT = "Pixelify Sans"

PIXEL_MONO_FONT = "Unifont"

_CSS_TPL = Template("""
* { font-family: 'Pixelify Sans', 'Silkscreen', 'Press Start 2P', 'Unifont', 'Unifont Upper', sans-serif; }
window, window.csd, window.csd > decoration, window.background { border-radius:0; }
window.background { background-color: transparent; color:$fg; }
window.background.opaque-bg { background-color:$bg; }
.opaque-bg { background-color:$bg; }
.pad-bar { padding:8px 14px; }
 
headerbar { background:$bar; background-image:linear-gradient(to right, alpha($grad_from, 0.16), alpha($grad_to, 0.16));
  box-shadow:none; border-radius:0; border-bottom:2px solid $edge; color:$fg; }
headerbar button { border-radius:0; border:2px solid $edge; background:$card; background-image:none;
  color:$fg; box-shadow:2px 2px 0 $shadow; padding:4px 10px; }
headerbar button:hover { background:$hover; }
headerbar button:active { box-shadow:none; }
stackswitcher button {
  background:transparent; background-image:none; border:2px solid $edge; border-radius:0;
  padding:6px 18px; margin:0 4px; color:$fg; box-shadow:2px 2px 0 $shadow; }
stackswitcher button:hover { background:$hover; }
stackswitcher button:checked { background:$grad_to; background-image:linear-gradient(to right, $grad_from, $grad_to);
  color:$grad_text; border-color:$accent_edge; box-shadow:none; }
stackswitcher button:checked:hover { background-image:linear-gradient(to right, $grad_from_hover, $grad_to_hover); }
 
.app-title { font-size:26px; font-weight:800; }
.app-sub   { color:$sub; }
.section-title { font-weight:700; font-size:15px; color:$title; margin-top:6px; }
.dim { color:$dim; font-size:12px; }
 
list.card-list { background:$card; border-radius:0; border:2px solid $edge; box-shadow:4px 4px 0 $shadow; }
list.card-list > row { background:transparent; border-radius:0; padding:10px 14px; border-bottom:2px solid $rowline; }
list.card-list > row:last-child { border-bottom:none; }
 
.keycap { background:$keycap; border-radius:0; padding:2px 9px; font-family:'Unifont','Pixelify Sans',monospace;
          font-weight:600; border:2px solid $keycap_edge; border-bottom-width:4px; color:$keycap_fg; }
.cmd { font-family:'Unifont','Pixelify Sans',monospace; font-size:13px; color:$cmd; font-weight:600; }
 
button.accent-btn { background:$grad_to; background-image:linear-gradient(to right, $grad_from, $grad_to);
          color:$grad_text; font-weight:600;
          border-radius:0; padding:6px 14px; border:2px solid $accent_edge; box-shadow:3px 3px 0 $shadow; }
button.accent-btn:hover { background:$grad_to_hover; background-image:linear-gradient(to right, $grad_from_hover, $grad_to_hover); }
button.accent-btn:active { background-image:linear-gradient(to right, $grad_from, $grad_to); box-shadow:none; }
button.accent-btn:disabled { background:$bar; background-image:none; color:$dim; border-color:$edge; box-shadow:none; }
button.ghost-btn { background:transparent; background-image:none; border:2px solid $edge;
          border-radius:0; padding:6px 14px; color:$fg; box-shadow:3px 3px 0 $shadow; }
button.ghost-btn:hover { background:$ghost_hover; }
button.ghost-btn:active { box-shadow:none; }
button.danger-btn { background:#dc2626; background-image:none; color:#fff; border:2px solid #7f1d1d;
          border-radius:0; padding:6px 14px; box-shadow:3px 3px 0 $shadow; }
button.danger-btn:hover { background:#ef4444; }
button.danger-btn:active { box-shadow:none; }
 
entry, searchentry { background:$card; color:$fg; border:2px solid $edge;
          border-radius:0; box-shadow:none; }
entry:focus-within, searchentry:focus-within { border-color:$accent; box-shadow:2px 2px 0 $accent; }
entry.cmd-entry { font-family:'Unifont','Pixelify Sans',monospace; font-size:14px; }
 
popover > contents { background:$card; color:$fg; border:2px solid $edge; border-radius:0; box-shadow:4px 4px 0 $shadow; }
popover > arrow { background:transparent; border:none; box-shadow:none; }
popover list, popover row { background:transparent; border-radius:0; }
popover row:hover { background:$hover; }
tooltip, tooltip.background { background:$card; color:$fg; border:2px solid $edge; border-radius:0; box-shadow:3px 3px 0 $shadow; }
tooltip > box { background:transparent; }
toast { background:$card; color:$fg; border:2px solid $edge; border-radius:0; box-shadow:3px 3px 0 $shadow; }
 
scrollbar trough { background:$card; border-radius:0; }
scrollbar slider { background:$grad_to; background-image:linear-gradient(to right, $grad_from, $grad_to);
          border:2px solid $accent_edge; border-radius:0; min-width:10px; min-height:10px; }
 
.warn { color:$warn; }
.ok   { color:$ok; }
.terminal-frame { border-top:2px solid $edge; border-bottom:2px solid $edge; border-radius:0; }
scrolledwindow, viewport { background:transparent; }

@keyframes eh-flow { from { background-position:0% 50%; } to { background-position:300% 50%; } }
@keyframes eh-glow {
  0% { box-shadow:0 0 4px 0 alpha($grad_from, 0.5); }
  50% { box-shadow:0 0 18px 4px alpha($accent, 0.85); }
  100% { box-shadow:0 0 4px 0 alpha($grad_from, 0.5); } }
.important { padding:10px; margin:8px 6px; border:2px solid $accent_edge; background:$card;
  animation:eh-glow 2.4s ease-in-out infinite; }
.important-title { font-size:20px; font-weight:800; color:$grad_text; padding:8px 12px; margin:0;
  background-image:linear-gradient(90deg, $grad_from, $grad_to, $grad_from);
  background-size:300% 100%; animation:eh-flow 3s linear infinite; }
.important list.card-list { box-shadow:none; }
.important-detail { color:$fg; font-size:13px; }
""")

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
_eh_GRAD = dict(
    grad_from="#c2410c", grad_to="#7e22ce",
    grad_from_hover="#cf4510", grad_to_hover="#9333ea",
    grad_text="#ffffff")

_PAL_DARK.update(_eh_GRAD)

_PAL_LIGHT.update(_eh_GRAD)

CSS_DARK = _CSS_TPL.substitute(_PAL_DARK)

CSS_LIGHT = _CSS_TPL.substitute(_PAL_LIGHT)
