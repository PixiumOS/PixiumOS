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
