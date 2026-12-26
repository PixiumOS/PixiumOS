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
