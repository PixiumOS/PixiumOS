/* Opened straight from disk (file://) there are no extension APIs: fall back to localStorage (or memory) and no top sites. */
if(typeof chrome==="undefined"||!chrome.storage){(()=>{const mem={};const ls=()=>{try{return Object.assign({},mem,JSON.parse(localStorage.getItem("pixium")||"{}"))}catch(e){return Object.assign({},mem)}};const lw=o=>{const d=Object.assign(ls(),o);try{localStorage.setItem("pixium",JSON.stringify(d))}catch(e){Object.assign(mem,o)}};let rid=0;const bget=()=>new Promise(res=>{const id=++rid;let n=0,done=false,t=0;const fin=v=>{if(done)return;done=true;window.removeEventListener("message",h);clearInterval(t);res(v)};const h=ev=>{const m=ev.data;if(ev.source===window&&m&&m.pixiumBridge===2&&m.id===id)fin(m.data||{})};window.addEventListener("message",h);const send=()=>{if(done)return;if(++n>20)return fin(null);try{window.postMessage({pixiumBridge:1,op:"get",id},"*")}catch(e){}};t=setInterval(send,150);send();});const bset=o=>{const s=()=>{try{window.postMessage({pixiumBridge:1,op:"set",data:o},"*")}catch(e){}};s();setTimeout(s,1000);setTimeout(s,3500);};window.chrome={storage:{local:{get:()=>bget().then(b=>Object.assign({},ls(),b||{})),set:o=>{lw(o);bset(o);return Promise.resolve();}}},topSites:{get:()=>Promise.resolve([])}};})();}
if(typeof window.PXS==="undefined"){window.PXS=(()=>{const L={get:k=>chrome.storage.local.get(k),set:o=>chrome.storage.local.set(o)};if(location.protocol==="moz-extension:"&&typeof browser!=="undefined"&&browser.runtime&&browser.runtime.sendMessage){return{get:k=>browser.runtime.sendMessage({pixiumGet:1}).then(r=>r||L.get(k)).catch(()=>L.get(k)),set:o=>browser.runtime.sendMessage({pixiumSet:o}).catch(()=>{}).then(()=>L.set(o).catch(()=>{}))};}return L;})();}
const ENGINES={"google": {"name": "Google", "url": "https://www.google.com/search?q={q}"}, "bing": {"name": "Bing", "url": "https://www.bing.com/search?q={q}"}, "brave": {"name": "Brave Search", "url": "https://search.brave.com/search?q={q}"}, "duckduckgo": {"name": "DuckDuckGo", "url": "https://duckduckgo.com/?q={q}"}, "startpage": {"name": "Startpage", "url": "https://www.startpage.com/do/search?q={q}"}, "yahoo": {"name": "Yahoo", "url": "https://search.yahoo.com/search?p={q}"}, "ecosia": {"name": "Ecosia", "url": "https://www.ecosia.org/search?q={q}"}, "qwant": {"name": "Qwant", "url": "https://www.qwant.com/?q={q}"}, "yandex": {"name": "Yandex", "url": "https://yandex.com/search/?text={q}"}, "kagi": {"name": "Kagi", "url": "https://kagi.com/search?q={q}"}, "mojeek": {"name": "Mojeek", "url": "https://www.mojeek.com/search?q={q}"}, "searxng": {"name": "SearXNG (searx.be)", "url": "https://searx.be/search?q={q}"}, "perplexity": {"name": "Perplexity", "url": "https://www.perplexity.ai/search?q={q}"}, "you": {"name": "You.com", "url": "https://you.com/search?q={q}"}, "ask": {"name": "Ask.com", "url": "https://www.ask.com/web?q={q}"}, "aol": {"name": "AOL", "url": "https://search.aol.com/aol/search?q={q}"}, "swisscows": {"name": "Swisscows", "url": "https://swisscows.com/web?query={q}"}, "baidu": {"name": "Baidu", "url": "https://www.baidu.com/s?wd={q}"}, "naver": {"name": "Naver", "url": "https://search.naver.com/search.naver?query={q}"}, "wikipedia": {"name": "Wikipedia", "url": "https://en.wikipedia.org/w/index.php?search={q}"}, "youtube": {"name": "YouTube", "url": "https://www.youtube.com/results?search_query={q}"}, "github": {"name": "GitHub", "url": "https://github.com/search?q={q}"}};
const SUGGEST={"google": "https://suggestqueries.google.com/complete/search?client=firefox&ie=utf-8&oe=utf-8&q=", "youtube": "https://suggestqueries.google.com/complete/search?client=firefox&ie=utf-8&oe=utf-8&ds=yt&q=", "duckduckgo": "https://duckduckgo.com/ac/?type=list&q=", "bing": "https://api.bing.com/osjson.aspx?query=", "brave": "https://search.brave.com/api/suggest?q=", "ecosia": "https://ac.ecosia.org/autocomplete?type=list&q=", "wikipedia": "https://en.wikipedia.org/w/api.php?action=opensearch&format=json&limit=8&origin=*&search="};
"use strict";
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

/* ---------- pixel art helpers ---------- */
const GLYPH={
P:["####.","#...#","#...#","####.","#....","#....","#...."],I:["#####","..#..","..#..","..#..","..#..","..#..","#####"],
X:["#...#","#...#",".#.#.","..#..",".#.#.","#...#","#...#"],U:["#...#","#...#","#...#","#...#","#...#","#...#",".###."],
M:["#...#","##.##","#.#.#","#.#.#","#...#","#...#","#...#"],B:["####.","#...#","#...#","####.","#...#","#...#","####."],
R:["####.","#...#","#...#","####.","#.#..","#..#.","#...#"],O:[".###.","#...#","#...#","#...#","#...#","#...#",".###."],
W:["#...#","#...#","#...#","#.#.#","#.#.#","##.##","#...#"],S:[".####","#....","#....",".###.","....#","....#","####."],
E:["#####","#....","#....","####.","#....","#....","#####"]};
function wordSVG(text,cell,fill,shadow){
  const o=Math.max(2,Math.round(cell/3)), w=text.length*6*cell, h=7*cell, NS="http://www.w3.org/2000/svg";
  const W=w+cell+2*o, H=h+cell+2*o;
  const svg=document.createElementNS(NS,"svg"); svg.setAttribute("width",W); svg.setAttribute("height",H); svg.setAttribute("viewBox",`0 0 ${W} ${H}`);
  const layer=(dx,dy,col)=>{
    const gr=document.createElementNS(NS,"g"); gr.setAttribute("fill",col);
    [...text].forEach((ch,i)=>(GLYPH[ch]||[]).forEach((row,y)=>[...row].forEach((c,x)=>{
      if(c==="#"){const r=document.createElementNS(NS,"rect");r.setAttribute("x",o+dx+(i*6+x)*cell);r.setAttribute("y",o+dy+y*cell);r.setAttribute("width",cell);r.setAttribute("height",cell);gr.appendChild(r);}
    })));
    svg.appendChild(gr);
  };
  for(const [dx,dy] of [[-o,0],[o,0],[0,-o],[0,o],[-o,-o],[o,o],[-o,o],[o,-o]]) layer(dx+cell,dy+cell,"#000");  /* black outline under the drop shadow */
  layer(cell,cell,shadow); layer(0,0,fill);
  return svg;
}
function bitmapSVG(el,rows,color){
  el.setAttribute("viewBox",`0 0 ${rows[0].length} ${rows.length}`);
  rows.forEach((row,y)=>[...row].forEach((c,x)=>{if(c==="#"){const r=document.createElementNS("http://www.w3.org/2000/svg","rect");r.setAttribute("x",x);r.setAttribute("y",y);r.setAttribute("width",1);r.setAttribute("height",1);r.setAttribute("fill",color);el.appendChild(r);}}));
}
bitmapSVG(document.getElementById("mag"),["..####....",".##..##...","##....##..","##....##..","##....##..",".##..##...","..#####...",".....###..","......###.",".......##."],"#f6f1ff");
bitmapSVG(document.getElementById("sliders"),["...#......","...#.##...","####.##.##","...#......","...#..#...","##.#..#.##","##.#..#.##","...#..#...","...#......","...#......"],"#f6f1ff");
(function(){
  const w=document.getElementById("word");
  const a=wordSVG("PIXIUM",9,"#ffffff","#7c4dff");
  const b=wordSVG("BROWSER",5,"#ffa53d","#7a2d00");
  w.append(a,b);
})();

/* ---------- dithered pixel plasma background (low-res canvas, scaled with nearest neighbour) ---------- */
const cv=document.getElementById("plasma"), cx=cv.getContext("2d"), W=cv.width, H=cv.height;
const BAYER=[0,8,2,10,12,4,14,6,3,11,1,9,15,7,13,5].map(v=>v/16-.5);
let rgb=[], t0=0, last=0, raf=0;
function hex(c){return [parseInt(c.slice(1,3),16),parseInt(c.slice(3,5),16),parseInt(c.slice(5,7),16)];}
function setPal(){rgb=(PAL[g.bg]||PAL.dusk).map(hex);}
const img=cx.createImageData(W,H);
function frame(t){
  const d=img.data;
  for(let y=0;y<H;y++)for(let x=0;x<W;x++){
    let v=Math.sin(x*.11+t*.9)+Math.sin(y*.17-t*.7)+Math.sin((x+y)*.07+t*.5)+Math.sin(Math.hypot(x-W*.35,y-H*.6)*.16-t*1.1);
    v=(v+4)/8; v=Math.pow(v,1.7)*1.25;
    let i=Math.floor(v*6+BAYER[(y&3)*4+(x&3)]+.5); i=i<0?0:i>6?6:i;
    const c=rgb[i],o=(y*W+x)*4; d[o]=c[0];d[o+1]=c[1];d[o+2]=c[2];d[o+3]=255;
  }
  cx.putImageData(img,0,0);
}
function loop(ts){
  raf=0;
  if(g.speed>0&&!document.hidden){
    const fps=30;
    if(ts-last>=1000/fps-4){last=ts;frame(ts/1000*g.speed*.6);}
    raf=requestAnimationFrame(loop);
  }
}
function kick(){setPal();frame(performance.now()/1000*.6);if(!raf&&g.speed>0&&!matchMedia("(prefers-reduced-motion:reduce)").matches)raf=requestAnimationFrame(loop);}
document.addEventListener("visibilitychange",()=>{if(!document.hidden&&!raf)kick();});

function apply(){
  const s=root.style, e=EASES[g.ease]||EASES.snappy;
  s.setProperty("--blur",g.blur+"px"); s.setProperty("--tint",g.tint); s.setProperty("--sat",g.saturate);
  s.setProperty("--hl",g.highlight); s.setProperty("--px",g.radius+"px"); s.setProperty("--speed",g.speed);
  s.setProperty("--ease",e[0]); s.setProperty("--dur",(e[1]/Math.max(.35,g.speed||.35)).toFixed(3)+"s");
  document.getElementById("disp").setAttribute("scale",g.refraction);
  const refr=refractOK&&g.refraction>0?"url(#liquid) ":"";
  s.setProperty("--bf",`${refr}blur(${g.blur}px) saturate(${g.saturate})`);
  kick();
}
function save(){clearTimeout(saveTimer);saveTimer=setTimeout(flush,350);}function flush(){clearTimeout(saveTimer);PXS.set({glass:g});}window.addEventListener("pagehide",flush);
function set(k,v){g[k]=v;apply();save();}

/* ---------- drawer ---------- */
function buildDrawer(){
  const rows=document.getElementById("rows"); rows.textContent="";
  for(const [k,label,min,max,step,fmt] of SLIDERS.filter(x=>refractOK||x[0]!=="refraction")){
    const d=document.createElement("div"); d.className="row";
    d.innerHTML=`<label>${label}<span></span></label><input type="range" min="${min}" max="${max}" step="${step}">`;
    const inp=d.querySelector("input"), out=d.querySelector("span");
    inp.value=g[k]; out.textContent=fmt(+g[k]);
    inp.addEventListener("input",()=>{out.textContent=fmt(+inp.value);set(k,+inp.value);});
    rows.appendChild(d);
  }
  const mk=(cls,label)=>{const d=document.createElement("div");d.className="row wide";d.innerHTML=`<label>${label}</label>`;const w=document.createElement("div");w.className=cls;d.appendChild(w);rows.appendChild(d);return w;};
  const seg=mk("seg","Animation feel");
  for(const [id,name] of [["fluid","Fluid"],["balanced","Balanced"],["snappy","Snappy"]]){
    const b=document.createElement("button");b.type="button";b.textContent=name;b.className=g.ease===id?"on":"";
    b.onclick=()=>{set("ease",id);replay();[...seg.children].forEach(c=>c.classList.toggle("on",c===b));};seg.appendChild(b);
  }
  const sw=mk("sw","Background");
  for(const id of Object.keys(SWATCH)){
    const b=document.createElement("button");b.type="button";b.title=id;b.style.background=SWATCH[id];b.className=g.bg===id?"on":"";
    b.onclick=()=>{set("bg",id);[...sw.children].forEach(c=>c.classList.toggle("on",c===b));};sw.appendChild(b);
  }
  const eng=document.createElement("div");eng.className="row wide";eng.innerHTML="<label>Search engine</label>";
  const sel=document.createElement("select");sel.style.cssText="width:100%;height:32px;background:#2a1f45;color:#fff;border:0;font:inherit;padding:0 8px;color-scheme:dark";
  for(const [k,v] of Object.entries(ENGINES)){if(k==="custom")continue;const o=document.createElement("option");o.value=k;o.textContent=v.name;o.style.cssText="background:#2a1f45;color:#fff";if(k===engine)o.selected=true;sel.appendChild(o);}
  sel.onchange=()=>{engine=sel.value;try{PXS.set({engine});}catch(e){}setPH();};
  eng.appendChild(sel);rows.appendChild(eng);
}
function replay(){ /* restart the entrance animation so the chosen feel is visible */
  for(const el of document.querySelectorAll(".brand,.search,.tile")){el.style.animation="none";void el.offsetWidth;el.style.animation="";}
}
function setPH(){const q=document.getElementById("q");const n=(ENGINES[engine]||{}).name;if(q&&n)q.placeholder="Search "+n+" or type a URL";}
function drawer(open){
  body.classList.toggle("drawer",open);
  document.getElementById("drawer").setAttribute("aria-hidden",String(!open));
  document.getElementById("open").setAttribute("aria-expanded",String(open));
  if(open)buildDrawer(); else document.getElementById("q").focus();
}
document.getElementById("open").onclick=()=>drawer(true);
document.getElementById("close").onclick=()=>{drawer(false);flush();};
document.getElementById("reset").onclick=()=>{g={...DEFAULTS};apply();save();buildDrawer();replay();};
addEventListener("keydown",e=>{if(e.key==="Escape"&&body.classList.contains("drawer"))drawer(false);});

/* ---------- search ---------- */
function resolve(t){
  t=t.trim(); if(!t)return null;
  if(/^[a-z][a-z0-9+.\-]*:\/\//i.test(t)||/^(about|chrome|file|view-source):/i.test(t))return t;
  if(!/\s/.test(t)&&/^(localhost|(\d{1,3}\.){3}\d{1,3}|([\w-]+\.)+[a-z]{2,})(:\d+)?([\/?#].*)?$/i.test(t))
    return (/^(localhost|\d)/.test(t)?"http://":"https://")+t;
  let key=engine;
  const m=t.match(/^@(\w+)\s+(.+)$/);
  if(m){const al={g:"google",ddg:"duckduckgo",b:"bing",yt:"youtube",wiki:"wikipedia",gh:"github",y:"yahoo"};const k=al[m[1].toLowerCase()]||m[1].toLowerCase();if(engines[k]&&k!=="custom"){key=k;t=m[2];}}
  const tpl=(engines[key]||{url:"https://www.google.com/search?q={q}"}).url;
  return tpl.replace("{q}",encodeURIComponent(t).replace(/%20/g,"+"));
}
document.getElementById("f").addEventListener("submit",e=>{e.preventDefault();const u=resolve(document.getElementById("q").value);if(u)location.href=u;});

/* ---------- tiles ---------- */
function hash(s){let h=0;for(const c of s)h=(h*31+c.charCodeAt(0))>>>0;return h;}
function tiles(list){
  const nav=document.getElementById("tiles"); nav.textContent="";
  if(!list.length){const p=document.createElement("p");p.className="empty";p.textContent="Sites you visit often will appear here.";nav.replaceWith(p);return;}
  list.forEach((t,i)=>{
    const a=document.createElement("a"); a.className="tile glass"; a.href=t.url; a.style.setProperty("--i",i);
    a.style.setProperty("--c",TILE[hash(t.host)%TILE.length]);
    const ic=document.createElement("span"); ic.className="ic"; ic.textContent=(t.host[0]||"?").toUpperCase();
    const nm=document.createElement("span"); nm.className="nm"; nm.textContent=t.title.length>26?t.host:t.title;
    a.append(ic,nm);
    if(t.removable){
      const x=document.createElement("button"); x.className="x"; x.type="button"; x.title="Remove"; x.textContent="×";
      x.onclick=ev=>{ev.preventDefault();a.remove();};
      a.appendChild(x);
    }
    nav.appendChild(a);
  });
}

/* ---------- boot ---------- */
apply();
engines=ENGINES;
PXS.get(["glass","engine"]).then(s=>{g={...DEFAULTS,...s.glass};engine=ENGINES[s.engine]?s.engine:"google";apply();buildDrawer();setPH();}).catch(()=>{});
document.getElementById("tiles").remove(); /* visited sites are not shown */
document.getElementById("q").focus();

/* ---------- suggestions, like the address bar (no AI) ---------- */
(function(){
  const input=document.getElementById("q"), ul=document.getElementById("sug"), form=document.getElementById("f");
  const SITES="google.com youtube.com github.com gmail.com wikipedia.org facebook.com instagram.com reddit.com twitter.com x.com amazon.com netflix.com twitch.tv discord.com linkedin.com whatsapp.com telegram.org tiktok.com spotify.com steampowered.com stackoverflow.com duckduckgo.com bing.com yahoo.com ebay.com apple.com microsoft.com mozilla.org archlinux.org debian.org ubuntu.com pinterest.com chatgpt.com claude.ai translate.google.com maps.google.com drive.google.com rozetka.com.ua olx.ua privat24.ua pixiumos.netlify.app".split(" ");
  const ICONS={
    past:["...####...",".##....##.",".#..#...#.","#...#....#","#...#....#","#...####.#","#........#",".#......#.",".##....##.","...####..."],
    web:["...####...",".##.##.##.",".#.#..#.#.","#..#..#..#","##########","#..#..#..#","##########",".#.#..#.#.",".##.##.##.","...####..."],
    bm:["....##....","....##....","...####...","##########",".########.","..######..","..######..",".###..###.",".##....##.",".........."]};
  let rows=[], sel=0, typed="", past=[], places=[], online=[], seq=0, timer=0, nid=0;
  try{past=JSON.parse(localStorage.getItem("pixium_queries"))||[];}catch(e){}
  const looksLikeUrl=t=>/^[a-z][a-z0-9+.\-]*:\/\//i.test(t)||/^(about|chrome|file|view-source):/i.test(t)||(!/\s/.test(t)&&/^([\w-]+\.)+[a-z]{2,}([\/:?#].*)?$/i.test(t));

  /* ask the browser (PixiumSuggest); resolves null if it does not answer */
  function ask(kind,q,base){
    return new Promise(res=>{
      const id=++nid;
      const done=v=>{clearTimeout(t);removeEventListener("PixiumSuggestResult",h);res(v);};
      const h=ev=>{const m=JSON.parse(ev.detail);if(m.id===id)done(m.r);};
      const t=setTimeout(()=>done(null),4500);
      addEventListener("PixiumSuggestResult",h);
      dispatchEvent(new CustomEvent("PixiumSuggestQuery",{bubbles:true,detail:JSON.stringify({id,kind,q,base})}));
    });
  }
  function build(){
    const t=typed.trim(), low=t.toLowerCase(), url=looksLikeUrl(t), seen=new Set([low]);
    const out=[{kind:url?"web":"find",text:t,note:url?"Visit":"Search with "+((ENGINES[engine]||ENGINES.google).name),value:typed}];
    const add=r=>{const k=r.value.toLowerCase();if(out.length<10&&!seen.has(k)){seen.add(k);out.push(r);}};
    if(!url&&t.length>1&&!/\s/.test(t)){const s=SITES.find(x=>x.startsWith(low));if(s)add({kind:"web",text:s,note:"Visit",value:s});}
    past.filter(p=>(" "+p.q.toLowerCase()).includes(" "+low)).sort((a,b)=>b.q.toLowerCase().startsWith(low)-a.q.toLowerCase().startsWith(low)||b.n-a.n||b.t-a.t).slice(0,3)
      .forEach(p=>add({kind:"past",text:p.q,value:p.q}));
    online.filter(s=>s.toLowerCase().includes(low)).slice(0,6).forEach(s=>add({kind:"find",text:s,value:s}));
    places.filter(p=>low.split(/\s+/).every(w=>(p.title+" "+p.url).toLowerCase().includes(w)))
      .forEach(p=>add({kind:p.bm?"bm":"web",text:p.title||p.url,note:p.url.replace(/^https?:\/\/(www\.)?/,""),value:p.url,url:p.url}));
    return out;
  }
  function hide(){ul.hidden=true;rows=[];sel=0;}
  function mark(){[...ul.children].forEach((li,i)=>{li.classList.toggle("on",i===sel);if(i===sel)li.scrollIntoView({block:"nearest"});});}
  function open(r){
    if(r.url){hide();location.href=r.url;return;}
    input.value=r.value;form.requestSubmit();
  }
  function render(){
    if(!typed.trim()){hide();return;}
    const keep=sel>0&&rows[sel]?rows[sel].value:null;
    rows=build(); sel=Math.max(0,rows.findIndex(r=>r.value===keep)); ul.textContent="";
    const low=typed.trim().toLowerCase();
    rows.forEach((r,i)=>{
      const li=document.createElement("li"); li.setAttribute("role","option");
      const ic=document.createElementNS("http://www.w3.org/2000/svg","svg"); ic.setAttribute("aria-hidden","true");
      if(ICONS[r.kind])bitmapSVG(ic,ICONS[r.kind],"#f6f1ff"); else{ic.setAttribute("viewBox","0 0 10 10");ic.innerHTML=document.getElementById("mag").innerHTML;}
      const tx=document.createElement("span"), a=document.createElement("span"), b=document.createElement("b");
      const n=i&&r.text.toLowerCase().startsWith(low)?low.length:0;
      a.textContent=r.text.slice(0,n); b.textContent=r.text.slice(n); tx.append(a,b);
      if(r.note){const s=document.createElement("small");s.textContent=" — "+r.note;tx.append(s);}
      li.append(ic,tx);
      li.addEventListener("mousedown",ev=>{ev.preventDefault();if(ev.button===0)open(r);});
      ul.appendChild(li);
    });
    ul.hidden=false; mark();
    ul.style.maxHeight=Math.max(96,innerHeight-ul.getBoundingClientRect().top-8)+"px";
  }
  async function lookup(q,my){
    ask("local",q).then(r=>{if(my===seq&&Array.isArray(r)){places=r;render();}});
    if(looksLikeUrl(q))return;
    const base=SUGGEST[engine]||SUGGEST.duckduckgo;   // engines without a suggest API fall back to DuckDuckGo (never to Google)
    let d=await ask("online",q,base);
    if(!d){try{d=await (await fetch(base+encodeURIComponent(q),{credentials:"omit"})).json();}catch(e){}}
    if(my!==seq||!Array.isArray(d))return;
    online=(d[1]||[]).map(x=>typeof x==="string"?x:(x&&x.phrase)||"").filter(Boolean);
    render();
  }
  function update(){
    typed=input.value; const q=typed.trim(), my=++seq; clearTimeout(timer); sel=0;
    render();                                   /* rows appear at once, before any lookup answers */
    if(q)timer=setTimeout(()=>lookup(q,my),90);
  }
  input.addEventListener("input",update);
  input.addEventListener("focus",()=>{if(input.value.trim())update();});
  input.addEventListener("click",()=>{if(ul.hidden&&input.value.trim())update();});
  input.addEventListener("keydown",ev=>{
    if(ul.hidden){if(ev.key==="ArrowDown"&&input.value.trim()){ev.preventDefault();update();}return;}
    if(ev.key==="ArrowDown"||ev.key==="ArrowUp"){
      ev.preventDefault();
      sel=(sel+(ev.key==="ArrowDown"?1:rows.length-1))%rows.length;
      input.value=rows[sel].value; mark();
    }else if(ev.key==="Enter"&&!ev.isComposing&&sel>0){ev.preventDefault();open(rows[sel]);}
    else if(ev.key==="Escape"){input.value=typed;seq++;hide();}
  });
  ul.addEventListener("mousedown",ev=>ev.preventDefault());
  input.addEventListener("blur",()=>{seq++;clearTimeout(timer);hide();});
  form.addEventListener("submit",()=>{
    seq++; clearTimeout(timer); hide();
    const q=input.value.trim(); if(!q||looksLikeUrl(q))return;
    const old=past.find(p=>p.q.toLowerCase()===q.toLowerCase());
    if(old){old.n++;old.t=Date.now();}else past.push({q,n:1,t:Date.now()});
    past=past.sort((a,b)=>b.t-a.t).slice(0,200);
    try{localStorage.setItem("pixium_queries",JSON.stringify(past));}catch(e){}
  });
})();
