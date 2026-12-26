/* ---------- search suggestions ---------- */
(function(){
  const input=document.getElementById("q"), ul=document.getElementById("sug"), form=document.getElementById("f");
  let items=[], sel=-1, ctrl=null, timer=0, typed="";
  const looksLikeUrl=t=>/^[a-z][a-z0-9+.\-]*:\/\//i.test(t)||/^(about|chrome|file|view-source):/i.test(t)||(!/\s/.test(t)&&/^([\w-]+\.)+[a-z]{2,}([\/:?#].*)?$/i.test(t));
  function hide(){ul.hidden=true;items=[];sel=-1;}
  function mark(){[...ul.children].forEach((li,i)=>li.classList.toggle("on",i===sel));}
  function show(list){
    items=list.slice(0,8); sel=-1; ul.textContent="";
    if(!items.length){ul.hidden=true;return;}
    items.forEach((s,i)=>{const li=document.createElement("li");li.setAttribute("role","option");li.textContent=s;
      li.addEventListener("mousedown",ev=>{ev.preventDefault();input.value=s;hide();form.requestSubmit();});ul.appendChild(li);});
    ul.hidden=false;
  }
  async function fetchSuggestions(q){
    if(ctrl)ctrl.abort(); ctrl=new AbortController();
    const base=SUGGEST[engine]||SUGGEST.duckduckgo;   // engines without a suggest API fall back to DuckDuckGo (never to Google)
    try{
      const r=await fetch(base+encodeURIComponent(q),{signal:ctrl.signal,credentials:"omit"});
      const d=await r.json();
      if(input.value.trim()!==q)return;
      show((Array.isArray(d)?d[1]:[]).map(x=>typeof x==="string"?x:(x&&x.phrase)||"").filter(Boolean));
    }catch(e){if(e.name!=="AbortError")hide();}
  }
  input.addEventListener("input",()=>{
    typed=input.value; const q=typed.trim(); clearTimeout(timer);
    if(!q||looksLikeUrl(q)){if(ctrl)ctrl.abort();hide();return;}
    timer=setTimeout(()=>fetchSuggestions(q),110);
  });
  input.addEventListener("keydown",ev=>{
    if(ul.hidden||!items.length)return;
    if(ev.key==="ArrowDown"||ev.key==="ArrowUp"){
      ev.preventDefault();
      sel=ev.key==="ArrowDown"?(sel+1>=items.length?-1:sel+1):(sel-1<-1?items.length-1:sel-1);
      input.value=sel<0?typed:items[sel]; mark();
    }else if(ev.key==="Escape"){input.value=typed;hide();}
  });
  input.addEventListener("blur",()=>setTimeout(hide,120));
  form.addEventListener("submit",()=>{clearTimeout(timer);if(ctrl)ctrl.abort();hide();});
})();
