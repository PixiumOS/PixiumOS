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
