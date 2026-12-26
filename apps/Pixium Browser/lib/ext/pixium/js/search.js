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
