#~ pixium_defender_styles.py: CSS окна
CSS = """
* { font-family: 'Pixelify Sans', 'Silkscreen', 'Unifont', 'DejaVu Sans Mono', monospace; }
window { background-color:#181326; color:#e8e3f3; }
label { color:#e8e3f3; font-size:14px; }
.level { font-size:22px; font-weight:bold; color:@LV@; }
.dim { color:#8f88a6; font-size:12px; }
.card { background-color:#2a2142; border:2px solid #4a3d6e; border-left:6px solid @LV@; box-shadow:4px 4px 0 #0d0916; padding:10px 12px; }
.name { color:#d8b4fe; font-weight:bold; }
.cmdbox { background-color:#1e182f; border:2px solid #4a3d6e; border-bottom-width:4px; padding:8px 10px; }
.cmd { font-family:'Unifont','DejaVu Sans Mono',monospace; font-size:13px; color:#e9d5ff; }
button { background-image:none; background-color:#181326; color:#e8e3f3; border:2px solid #4a3d6e; border-radius:0;
         box-shadow:3px 3px 0 #0d0916; padding:7px 12px; text-shadow:none; -gtk-icon-shadow:none; }
button label { color:inherit; }
button:hover { background-color:#34285a; }
button:active { box-shadow:none; }
button:focus { border-color:#d8b4fe; }
button.danger { background-color:#dc2626; border-color:#7f1d1d; }
button.danger:hover { background-color:#ef4444; }
button.danger label { color:#ffffff; }
button.accent { background-color:#a855f7; border-color:#6b21a8; }
button.accent:hover { background-color:#b66cfa; }
button.accent label { color:#ffffff; }
button.danger:focus, button.accent:focus { border-color:#ffffff; }
popover, popover.background { background-color:#3c3c3c; color:#ececec; border:1px solid #6e6e6e; }
popover label { color:#ececec; font-size:14px; }
popover .dim { color:#a8a8a8; font-size:12px; }
popover list, popover row, popover scrolledwindow, popover viewport { background-color:transparent; border-radius:0; }
popover row:hover { background-color:#555555; }
popover entry { background-color:#2b2b2b; color:#ececec; border:2px solid #6e6e6e; border-radius:0; box-shadow:none; }
popover entry:focus { border-color:#bdbdbd; }
window { background-image:linear-gradient(to bottom right, alpha(#c2410c,0.22), alpha(#7e22ce,0.22)); }
.card { border-image:linear-gradient(to bottom, #f97316, #a855f7) 1; }
.cmdbox { border-image:linear-gradient(to right, #f97316, #a855f7) 1; }
button { border-image:linear-gradient(to right, #f97316, #a855f7) 1; }
button:hover { background-image:linear-gradient(to right, alpha(#c2410c,0.45), alpha(#7e22ce,0.45)); }
button.danger, button.accent { background-image:linear-gradient(to right, #c2410c, #7e22ce); border-image:none; }
button.danger { border-color:#fdba74; }
button.accent { border-color:#6b21a8; }
button.danger:hover, button.accent:hover { background-image:linear-gradient(to right, #cf4510, #9333ea); }
button:focus { border-image:none; border-color:#ffffff; }
popover, popover.background { background-color:#181326; border-color:#7e22ce;
    background-image:linear-gradient(to bottom right, alpha(#c2410c,0.25), alpha(#7e22ce,0.25)); }
popover row:hover { background-image:linear-gradient(to right, #c2410c, #7e22ce); }
popover entry { background-color:#2a2142; border-color:#4a3d6e; }
popover entry:focus { border-color:#f97316; }
popover scrollbar slider { background-image:linear-gradient(to bottom, #c2410c, #7e22ce); }
tooltip, tooltip.background { background-color:#2a2142; border:2px solid #7e22ce; }
"""


