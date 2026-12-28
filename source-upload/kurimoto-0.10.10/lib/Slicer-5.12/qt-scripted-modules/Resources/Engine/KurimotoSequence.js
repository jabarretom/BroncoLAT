/* Optional sequential atlas. Reads the original viewer data; no changes to
   geometry, session, map controllers, or original navigation functions. */
(()=>{
"use strict";
const panel=document.getElementById("knSequence");
if(!panel)return;
try{
 const cards=document.getElementById("knSequenceCards");
 const status=document.getElementById("knSequencePosition");
 if(!Array.isArray(data.frames)||!data.frames.length||!Array.isArray(data.maps))return;
 const last=data.frames.length-1;
 const valid=({frame})=>Number.isInteger(frame)&&frame>=0&&frame<=last;
 const stations=data.maps.map((m,j)=>({frame:m.frame,j,m,title:m.name||("Estación candidata "+(j+1))}))
   .filter(valid).sort((a,b)=>a.frame-b.frame||a.j-b.j);
 const entries=[{frame:0,j:-1,title:last?"Inicio del eje":"Inicio y extremo del eje"},...stations];
 if(last)entries.push({frame:last,j:-1,title:"Extremo del eje"});
 const mm=v=>Number.isFinite(v)?v.toLocaleString("es-CO",{maximumFractionDigits:1})+" mm":"No disponible";
 document.getElementById("knSequenceCount").textContent="· "+stations.length+" estaciones";
 document.getElementById("knSequenceLength").textContent="Longitud del eje: "+mm(data.length);
 document.getElementById("knSequenceGap").textContent="Diana independiente del extremo de la ruta · separación tridimensional restante: "+mm(data.distance)+". No se representa un conducto no demostrado.";
 let built=false,buttons=[];
 function el(tag,cls,content){
  const e=document.createElement(tag);if(cls)e.className=cls;
  if(content!==undefined)e.textContent=content;return e;
 }
 function addPreview(pair,src,label){
  const wrap=el("span","kn-seq-preview");
  if(typeof src==="string"&&/^(?:frames|guided|frame_maps|frame_maps_guided|maps)\/[A-Za-z0-9_-]+\.(?:png|jpg)$/.test(src)){
   const img=el("img");img.alt=label;img.loading="lazy";img.decoding="async";img.src=src;wrap.appendChild(img);
  }
  wrap.appendChild(el("span","",label));pair.appendChild(wrap);
 }
 function refresh(){
  if(!panel.open||!built)return;
  const current=data.frames[i];if(!current)return;
  status.textContent="Posición actual: "+mm(current.mm);
  // The original viewer's station selection is authoritative, even when two
  // stations share a frame. Never infer that a nearby station is selected.
  buttons.forEach(({button,entry})=>{
   const active=entry.j>=0?selected===entry.j:entry.frame===i&&selected<0;
   if(active)button.setAttribute("aria-current","step");
   else button.removeAttribute("aria-current");
  });
 }
 function initialize(){
  if(!built){
   const fragment=document.createDocumentFragment();
   entries.forEach(entry=>{
    const {frame,j,m,title}=entry,f=data.frames[frame];
    const item=el("div","kn-seq-item");item.setAttribute("role","listitem");
    const button=el("button","kn-seq-button");button.type="button";
    button.appendChild(el("span","kn-seq-name",title));
    button.appendChild(el("span","kn-seq-distance",m?"Estación: "+mm(m.mm)+" · cámara: "+mm(f.mm):mm(f.mm)+" desde el inicio"));
    const pair=el("span","kn-seq-pair");
    addPreview(pair,f.live_guided||f.live_map,"Esquema");
    addPreview(pair,f.guided||f.src,"Vista virtual");
    button.appendChild(pair);
    if(m)button.appendChild(el("span","kn-seq-status"+(m.separation?"":" kn-seq-uncertain"),m.separation?"Con apoyo geométrico · requiere revisión":"No concluyente · requiere revisión"));
    else button.appendChild(el("span","kn-seq-status",frame===last?"Última vista disponible":"Primera vista disponible"));
    button.addEventListener("click",()=>{
     // Only use the already-approved navigation entry points.
     if(j>=0)jump(j);else{stop();show(frame);}
     refresh();
     document.getElementById("view")?.scrollIntoView?.({block:"center",behavior:"instant"});
    });
    item.appendChild(button);fragment.appendChild(item);buttons.push({button,entry});
   });
   cards.appendChild(fragment);built=true;
  }
  refresh();
 }
 panel.addEventListener("toggle",()=>{if(panel.open){try{initialize();}catch(e){console.warn("Mapa secuencial no disponible",e);panel.hidden=true;}}});
 // Passive observation of the original position display. No timers or overrides.
 if(typeof MutationObserver==="function")new MutationObserver(refresh).observe(document.getElementById("position"),{childList:true,characterData:true,subtree:true});
 panel.hidden=false;
 if(panel.open)initialize();
}catch(e){console.warn("Mapa secuencial no disponible",e);panel.hidden=true;}
})();
