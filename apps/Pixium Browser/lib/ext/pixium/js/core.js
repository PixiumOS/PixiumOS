const DEFAULTS={blur:22,tint:.12,saturate:1.6,refraction:8,highlight:.6,radius:8,speed:1,ease:"snappy",bg:"dusk"};
const EASES={fluid:["cubic-bezier(.22,1,.36,1)",.5],balanced:["cubic-bezier(.4,0,.2,1)",.35],snappy:["cubic-bezier(.3,1.5,.5,1)",.28]};
const SLIDERS=[
  ["blur","Blur",0,80,1,v=>v+" px"],["tint","Tint",0,.6,.01,v=>Math.round(v*100)+"%"],
  ["saturate","Saturation",1,2.8,.05,v=>Math.round(v*100)+"%"],["refraction","Refraction",0,80,1,v=>v==0?"off":v],
  ["highlight","Edge light",0,1,.01,v=>Math.round(v*100)+"%"],["radius","Pixel corners",0,20,2,v=>v==0?"square":v+" px"],
  ["speed","Animation speed",0,3,.05,v=>v==0?"paused":v.toFixed(2)+"×"]
];
const PAL={
  dusk:["#000000","#0d0618","#1c0b38","#341466","#5b21b6","#a3441a","#ff8a1f"],
  ember:["#000000","#140604","#2c0d08","#5a1a0c","#a3330f","#e8650f","#ffb347"],
  violet:["#000000","#0a0616","#170d33","#2a1766","#4c2fa8","#7c4dff","#c4a3ff"],
  mono:["#000000","#0c0c0c","#1a1a1a","#2b2b2b","#444444","#6a6a6a","#9a9a9a"]
};
const SWATCH={dusk:"linear-gradient(135deg,#5b21b6 50%,#ff8a1f 50%)",ember:"linear-gradient(135deg,#a3330f 50%,#ffb347 50%)",violet:"linear-gradient(135deg,#2a1766 50%,#c4a3ff 50%)",mono:"linear-gradient(135deg,#2b2b2b 50%,#9a9a9a 50%)"};
const TILE=["#8b5cf6","#ff8a1f","#c026d3","#f97316","#6d28d9","#fb923c"];
const root=document.documentElement, body=document.body;
let g={...DEFAULTS}, engines={}, engine="google", saveTimer=0;
const isGecko=("mozInnerScreenX" in window)||CSS.supports("-moz-appearance","none"); /* UA is spoofed as Chrome, so sniff the engine */
const refractOK=!isGecko&&((window.CSS&&CSS.supports)?CSS.supports("backdrop-filter","url(#liquid) blur(4px)"):false); /* SVG-filter backdrops are Chromium-only */
