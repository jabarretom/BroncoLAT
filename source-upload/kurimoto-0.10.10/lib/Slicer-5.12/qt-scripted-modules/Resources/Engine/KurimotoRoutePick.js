/* Route-only selection. Never creates a new camera point or changes geometry. */
(()=> {
"use strict";
const miss="Seleccione la línea verde o blanca de la ruta calculada.";
function pick(path,frames,project,point,inside=null){
 const allowed=i=>inside===null||inside[i]===true;
 const arc=[0],xy=path.map(project);
 for(let j=1;j<path.length;j++)arc.push(arc[j-1]+Math.hypot(...path[j].map((v,k)=>v-path[j-1][k])));
 const hits=[];
 for(let j=0;j<path.length;j++){
  if(!allowed(j))continue;
  const a=xy[j],b=j+1<path.length&&allowed(j+1)?xy[j+1]:a;
  const dx=b[0]-a[0],dy=b[1]-a[1],l2=dx*dx+dy*dy;
  const t=l2?Math.max(0,Math.min(1,((point[0]-a[0])*dx+(point[1]-a[1])*dy)/l2)):0;
  const d=Math.hypot(point[0]-a[0]-t*dx,point[1]-a[1]-t*dy);
  if(d>9)continue;
  const hasNext=j+1<path.length&&allowed(j+1),end=hasNext?arc[j+1]:arc[j];
  const s=arc[j]+t*(end-arc[j]);
  hits.push({j,d,s,lo:l2<.25?arc[j]:s,hi:l2<.25?end:s});
 }
 if(!hits.length)return {message:miss};
 hits.sort((a,b)=>a.d-b.d);
 const best=hits[0],near=hits.filter(h=>h.d<=best.d+2.5);
 if(Math.max(...near.map(h=>h.hi))-Math.min(...near.map(h=>h.lo))>8)
  return {message:"Ruta superpuesta en esta proyección. Gire el mapa y seleccione de nuevo."};
 let frame=-1,delta=Infinity;
 // Do not snap across a gap in the currently visible territory.
 const anchor=best.j;
 if(anchor<0)return {message:miss};
 let lo=anchor,hi=anchor;while(lo>0&&allowed(lo-1))lo--;while(hi+1<path.length&&allowed(hi+1))hi++;
 frames.forEach((p,k)=>{if(Number.isInteger(p)&&p>=lo&&p<=hi){const d=Math.abs(arc[p]-best.s);if(d<delta){delta=d;frame=k;}}});
 return frame<0?{message:"No hay una vista endoluminal disponible en este tramo."}:{frame};
}
function select(event,canvas,path,inside,selection,project,ready){
 if(!selection)return;
 if(!ready){selection.status("Espere a que termine el giro del mapa.");return;}
 const r=canvas.getBoundingClientRect();
 if(!r.width||!r.height)return;
 const point=[event.clientX-r.left,event.clientY-r.top];
 if(point.some((v,k)=>v<0||v>[r.width,r.height][k]))return;
 const result=pick(path,selection.frames,q=>{const [x,y]=project(q);return [x*r.width/canvas.width,y*r.height/canvas.height];},point,inside);
 if(result.frame===undefined){selection.status(result.message);return;}
 selection.jump(result.frame);
}
window.KurimotoRoutePick={pick,select};
})();
