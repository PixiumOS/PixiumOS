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
