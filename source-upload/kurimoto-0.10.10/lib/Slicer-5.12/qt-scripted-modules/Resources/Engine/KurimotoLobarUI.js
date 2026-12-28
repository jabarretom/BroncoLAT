/* Optional static lobar map and annotation panel. Never changes the route. */
(()=>{
"use strict";
const names={LSD:"Bronquio Lóbulo Superior Derecho",BI:"Bronquio Intermediario",LM:"Bronquio Lóbulo Medio",LID:"Bronquio Lóbulo Inferior Derecho",LSI:"Bronquio Lóbulo Superior Izquierdo",CUL:"Bronquio Culmen",LIN:"Bronquio Lingular",LII:"Bronquio Lóbulo Inferior Izquierdo"};
const segments={RB1:"Apical",RB2:"Posterior",RB3:"Anterior",RB4:"Lateral",RB5:"Medial",RB6:"Superior",RB7:"Basal medial",RB8:"Basal anterior",RB9:"Basal lateral",RB10:"Basal posterior","LB1+2":"Apicoposterior",LB1:"Apical",LB2:"Posterior",LB3:"Anterior",LB4:"Lingular superior",LB5:"Lingular inferior",LB6:"Superior","LB7+8":"Basal anteromedial",LB7:"Basal medial",LB8:"Basal anterior",LB9:"Basal lateral",LB10:"Basal posterior"};
const caption=s=>names[s]||s+(segments[s]?" · "+segments[s]:"");
const el=id=>document.getElementById(id);
function bytes(x){const b=atob(x),a=new Uint8Array(b.length);for(let i=0;i<b.length;i++)a[i]=b.charCodeAt(i);return a;}
function encode(a){let s="";const b=new Uint8Array(a.buffer);for(let i=0;i<b.length;i+=16384)s+=String.fromCharCode(...b.subarray(i,i+16384));return btoa(s);}
function create(graph,full,path,target,routeSelection=null){
 const logic=window.KurimotoLobarLogic.create(graph),N=logic.nodes;
 const coords=new Uint16Array(bytes(full.ijk_le16).buffer),owners=new Uint32Array(bytes(graph.owners_le32).buffer);
 if(coords.length!==owners.length*3||graph.path_nodes.length!==path.length)throw Error("Datos lobares incompatibles.");
 let current=0,region=null,canvas=null,branches=[],first=null,subKey=null;
 const initialRegions=JSON.parse(JSON.stringify(graph.regions));let history=[];
 const clone=value=>JSON.parse(JSON.stringify(value));
 function execute(target,op){
  if(!op||!Number.isInteger(op.point)||op.point<0||op.point>=graph.path_nodes.length)throw Error("Posición de anotación inválida.");
  const node=graph.path_nodes[op.point];
  if(!Number.isInteger(node)||!N[node])throw Error("Nodo de anotación inválido.");
  if(op.kind==="confirm"&&typeof op.name==="string"&&Object.hasOwn(graph.allowed,op.name)&&typeof op.here==="boolean")target.confirm(node,op.name,op.here);
  else if(op.kind==="label"&&typeof op.name==="string"&&typeof op.here==="boolean"&&(op.here?op.branch===null:Number.isInteger(op.branch)))target.label(node,op.branch,op.name,op.here);
  else if(op.kind==="first"&&Number.isInteger(op.branch)&&["","a","b","c"].includes(op.suffix))target.labelFirst(node,op.branch,op.suffix);
  else throw Error("Anotación inválida.");
 }
 function prepareRestore(ops){
  if(!Array.isArray(ops)||ops.length>5000)throw Error("Historial de anotaciones inválido.");
  const working=clone(initialRegions),trial=window.KurimotoLobarLogic.create({...graph,regions:working});
  for(const op of ops)execute(trial,op);
  return working;
 }
 function restoreAnnotations(ops){
  const working=prepareRestore(ops);
  for(const k of Object.keys(graph.regions))delete graph.regions[k];
  Object.assign(graph.regions,working);history=clone(ops);dispose();region=null;subKey=null;refresh(current);
 }
 const opts=(id,values,selected)=>{const e=el(id);e.replaceChildren();values.forEach(([key,name])=>{const o=document.createElement("option");o.value=String(key);o.textContent=name;e.appendChild(o);});if(values.some(([k])=>String(k)===String(selected)))e.value=String(selected);};
 opts("lobarChoice",[["","Seleccionar territorio"],...Object.entries(names)],"");
 function dispose(){if(canvas){canvas.destroy();canvas=null;const old=el("lobarCanvas");old.replaceWith(old.cloneNode(false));}}
 function subset(r){
  const {tin,tout}=N[r];let count=0,lo=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity];
  for(let i=0;i<owners.length;i++)if(owners[i]>=tin&&owners[i]<tout){count++;for(let a=0;a<3;a++){const v=coords[3*i+a];lo[a]=Math.min(lo[a],v);hi[a]=Math.max(hi[a],v);}}
  if(count<8)throw Error("Territorio insuficiente para el mapa.");
  const packed=new Uint16Array(count*3);let k=0;
  for(let i=0;i<owners.length;i++)if(owners[i]>=tin&&owners[i]<tout){for(let a=0;a<3;a++)packed[k++]=coords[3*i+a]-lo[a];}
  const affine=full.affine.map(r=>r.slice());
  for(let a=0;a<3;a++)affine[a][3]+=affine[a][0]*lo[0]+affine[a][1]*lo[1]+affine[a][2]*lo[2];
  return {count,affine,shape_kji:hi.map((v,a)=>v-lo[a]+1).reverse(),ijk_le16:encode(packed)};
 }
 function highlight(){const id=+el("lobarBranch").value,b=branches.find(b=>b.id===id);el("lobarBranchName").value=b?.name||"";canvas?.setLabels(branches,b?.id??null);}
 function subSelect(){const b=first?.branches.find(b=>String(b.id)===el("lobarSubBranch").value);el("lobarSuffix").value=b?.suffix||"";el("lobarSubSave").disabled=!first?.can_edit||!b;el("lobarSuffix").disabled=!first?.can_edit||!b;}
 function refresh(point){
  current=point;const node=graph.path_nodes[point],r=logic.region(node),changed=r!==region;
  if(changed){dispose();region=r;subKey=null;}
  el("lobarEmpty").hidden=r!==null;el("lobarCanvas").hidden=r===null;el("lobarRotations").hidden=r===null;el("lobarOrientation").hidden=r===null;
  el("lobarTitle").textContent=r===null?"sin reconocer":names[logic.regions[r].name]+(logic.regions[r].confirmed?"":" ?");
  el("lobarConfirm").disabled=r===null;el("lobarRegister").disabled=node===null||node===undefined;
  el("lobarBranches").hidden=r===null;el("lobarWarning").hidden=true;el("lobarSubpanel").hidden=true;
  if(r===null){el("lobarEmpty").textContent="Sin territorio lobar reconocido.";el("lobarGuide").textContent="Sin territorio reconocido. Puede registrar una entrada lobar alcanzada por la ruta, tras comprobarla en TC.";return;}
  const reg=logic.regions[r],g=logic.guide(node,r);
  if(changed)el("lobarChoice").value=reg.name;
  if(!canvas){try{canvas=window.KurimotoLobarCanvas.create(subset(r),path,target,graph.path_nodes.map(i=>logic.contains(r,i)),routeSelection);}catch(e){el("lobarEmpty").hidden=false;el("lobarEmpty").textContent=e.message;el("lobarCanvas").hidden=true;el("lobarRotations").hidden=true;el("lobarOrientation").hidden=true;}}
  branches=logic.branches(r);
  const old=changed?null:el("lobarBranch").value;
  let active=branches.filter(b=>logic.contains(b.id,node)).sort((a,b)=>N[b.id].d-N[a.id].d)[0];
  const selection=active?.id??old??branches[0]?.id;
  opts("lobarBranch",branches.map(b=>[b.id,(b.name?caption(b.name)+(b.confirmed?"":" ?"):"Sin identificar · "+b.direction)]),selection);
  opts("lobarBranchName",[["","Sin nombre"],...graph.allowed[reg.name].map(s=>[s,caption(s)])],"");
  el("lobarBranchSave").disabled=!branches.length;el("lobarBranchHere").disabled=!reg.confirmed;
  highlight();canvas?.setFrame(point);
  const warn=logic.review(r);el("lobarWarning").hidden=!warn;el("lobarWarning").textContent=warn?"Nomenclatura incompleta o no concluyente. Considere variantes anatómicas, troncos comunes o límites de la segmentación; revise la TC.":"";
  const txt=[reg.confirmed?"Territorio confirmado por el operador.":"Territorio candidato: confirme en TC.", "Divisiones posibles: "+graph.allowed[reg.name].map(caption).join("; ")+"."];
  if(g.location==="segment"){txt.push("Posición propuesta: "+g.code+((!g.confirmed||g.levels.some(v=>!v.confirmed))?" ?": "")+"." );if(g.next.length)txt.push("Siguiente división propuesta: "+g.next.map(v=>v.code+" · "+v.direction).join("; ")+".");if(g.uncertain)txt.push(g.uncertain);else if(g.next_uncertain)txt.push("Siguiente división de orientación ambigua.");}
  else if(g.location==="division"&&g.division)txt.push("División: "+caption(g.division)+(g.confirmed?" (confirmada).":" (propuesta)."));
  el("lobarGuide").textContent=txt.join(" ");
  first=g.first||null;el("lobarSubpanel").hidden=!first;
  if(first){const key=first.anchor+":"+first.fork+":"+first.current,prev=key===subKey?el("lobarSubBranch").value:null;subKey=key;
   opts("lobarSubBranch",first.branches.map(b=>[b.id,(b.suffix?first.segment+b.suffix+(b.confirmed?" (confirmada)":" ?"):"Sin identificar")+" · "+b.direction]),prev??first.current??first.branches[0].id);
   opts("lobarSuffix",[["","Retirar confirmación"],...["a","b","c"].map(s=>[s,first.segment+s])],"");el("lobarSubBranch").disabled=!first.can_edit;
   el("lobarSubStatus").textContent=first.can_edit?"Confirme la primera subsegmentaria tras revisar la TC.":"Confirme primero el territorio y el segmento.";subSelect();
  }
 }
 function action(op){try{execute(logic,op);history.push(op);el("lobarMessage").textContent="Anotación de revisión registrada. Guarde la sesión para conservarla.";refresh(current);}catch(e){el("lobarMessage").textContent=e.message;}}
 el("lobarConfirm").onclick=()=>action({kind:"confirm",point:current,name:el("lobarChoice").value,here:false});
 el("lobarRegister").onclick=()=>action({kind:"confirm",point:current,name:el("lobarChoice").value,here:true});
 el("lobarBranch").onchange=highlight;
 el("lobarBranchSave").onclick=()=>action({kind:"label",point:current,branch:+el("lobarBranch").value,name:el("lobarBranchName").value,here:false});
 el("lobarBranchHere").onclick=()=>action({kind:"label",point:current,branch:null,name:el("lobarBranchName").value,here:true});
 el("lobarSubBranch").onchange=subSelect;el("lobarSubSave").onclick=()=>action({kind:"first",point:current,branch:+el("lobarSubBranch").value,suffix:el("lobarSuffix").value});
 function chatContext(){
  const node=graph.path_nodes[current],r=logic.region(node);
  if(r===null)return {};
  const reg=logic.regions[r],g=logic.guide(node,r);
  return {lobar:{active:true,name:reg.name,confirmed:!!reg.confirmed},
    guide:{location:g.location,segment:g.segment,segment_confirmed:!!g.confirmed,
      code:g.code,division:g.division}};
 }
 return {setFrame:refresh,chatContext,getAnnotations:()=>clone(history),validateAnnotations:ops=>{prepareRestore(ops);},restoreAnnotations,getAngles:()=>canvas?.getAngles()??null,setAngles:value=>{if(value!==null&&canvas)canvas.setAngles(value);}};
}
window.KurimotoLobarUI={create};
})();
