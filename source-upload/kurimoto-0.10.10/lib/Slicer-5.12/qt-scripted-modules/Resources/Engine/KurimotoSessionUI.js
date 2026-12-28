/* Explicit local persistence only. No provider, credential, or conversation access. */
(()=>{
"use strict";
const save=$("knSessionSave"),restore=$("knSessionRestore"),notes=$("knSessionNotes"),status=$("knSessionStatus");
const copy=$("knSessionCopy");
let busy=false,available=false;
function controls(){save.disabled=busy;copy.disabled=busy;restore.disabled=busy||!available;}
function snapshot(){
 return {frame:i,station:selected,airway:airwayOverview?.getAngles?.()??null,
         lobar:lobarOverview?.getAngles?.()??null,guide:$("guideCheck").checked,
         pause:$("pauseStations").checked,mode:$("mapMode").value,
         annotations:lobarOverview?.getAnnotations?.()??[],notes:notes.value};
}
function apply(s){
 // Validate/replay anatomical annotations on a detached copy before changing the current view.
 if(s.annotations.length&&!lobarOverview?.validateAnnotations)throw Error("Mapa lobar no disponible para recuperar anotaciones.");
 lobarOverview?.validateAnnotations?.(s.annotations);
 stop();
 lobarOverview?.restoreAnnotations?.(s.annotations);
 $("guideCheck").checked=s.guide;$("pauseStations").checked=s.pause;$("mapMode").value=s.mode;
 show(s.frame,s.station);
 if(s.station===-1)showMap(-1);
 if(s.airway!==null)airwayOverview?.setAngles?.(s.airway);
 if(s.lobar!==null)lobarOverview?.setAngles?.(s.lobar);
 notes.value=s.notes;
}
async function call(op,state){
 const r=await fetch("session",{method:"POST",headers:{"Content-Type":"application/json"},cache:"no-store",body:JSON.stringify(state===undefined?{op}:{op,state}),signal:AbortSignal.timeout(op==="copy"?300000:15000)});
 const d=await r.json();if(!r.ok)throw Error(d.error||"No se pudo acceder a la sesión.");return d;
}
function date(t){try{return new Date(t).toLocaleString("es-CO");}catch(_){return t;}}
async function action(op){
 if(busy)return;busy=true;controls();
 try{
  if(op==="copy"){
   status.textContent="Seleccione la carpeta de destino en el diálogo del sistema…";
   const d=await call(op,snapshot());
   status.textContent=d.cancelled?"Guardado de copia cancelado.":"Copia guardada en: "+d.folder+". Para reabrir, seleccione esa carpeta en Slicer y pulse Recuperar sesión.";
   return;
  }
  const d=await call(op,op==="save"?snapshot():undefined);
  available=d.saved===true;
  if(op==="restore"&&available){apply(d.state);status.textContent="Sesión recuperada. Vista "+(i+1)+" de "+data.frames.length+".";}
  else status.textContent=available?"Sesión guardada: "+date(d.saved_at)+".":"Todavía no hay sesión guardada para este análisis.";
 }catch(e){status.textContent=e.message||"No se pudo completar la operación. La navegación continúa disponible.";}
 finally{busy=false;controls();}
}
save.onclick=()=>action("save");
restore.onclick=()=>action("restore");
copy.onclick=()=>action("copy");
action("status");
})();
