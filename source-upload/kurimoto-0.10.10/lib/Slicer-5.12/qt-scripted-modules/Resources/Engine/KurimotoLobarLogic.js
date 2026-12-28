/* Static adaptation of the BV 0.5.24 academic recognition/review logic.
   Graph and voxel ownership exported by the original Python BVLobar. */
(()=>{
"use strict";
const suffixes=[["a","b","c"],["i","ii","iii"],["α","β","γ"],["x","y","z"]];
const expected={LSD:[1,2,3],LM:[4,5],LID:[6,7,8,9,10],LSI:[1,2,3,4,5],LII:[6,8,9,10],BI:[4,5,6,7,8,9,10],CUL:[1,2,3],LIN:[4,5]};
const segCode=s=>/^[RL]B\d+(?:\+\d+)*$/.test(s||"");
const sub=(a,b)=>a.map((v,i)=>v-b[i]);
function direction(v){const m=Math.max(...v.map(Math.abs));if(m<1)return "cerca de la entrada";return [0,1,2].sort((a,b)=>Math.abs(v[b])-Math.abs(v[a])).filter(i=>Math.abs(v[i])>=.45*m).map(i=>(v[i]>0?["derecha","anterior","superior"]:["izquierda","posterior","inferior"])[i]).join(" / ");}
function create(data){
 const {nodes:N,regions,allowed,children,coverage}=data;
 const valid=i=>i!==null&&i!==undefined&&!!N[i];
 const contains=(r,i)=>valid(r)&&valid(i)&&N[r].tin<=N[i].tin&&N[i].tin<N[r].tout;
 const maxDist=a=>a.reduce((best,j)=>best===null||N[j].d>N[best].d?j:best,null);
 const prefer=a=>a.reduce((best,j)=>best===null||Number(regions[j].confirmed)>Number(regions[best].confirmed)||(regions[j].confirmed===regions[best].confirmed&&N[j].d>N[best].d)?j:best,null);
 function region(i){
  let m=Object.keys(regions).map(Number).filter(r=>contains(r,i)),best=prefer(m);
  while(best!==null){const next=prefer(m.filter(r=>r!==best&&contains(best,r)&&N[r].tin>N[best].tin&&(children[regions[best].name]||[]).includes(regions[r].name)));if(next===null)return best;best=next;}
  return null;
 }
 function split(i,min,limit,significant=false){let root=i;while(N[i].d-N[root].d<=limit){let a=significant?N[i].sig:N[i].kids.filter(j=>N[j].h>=min);if(a.length!==1)return [i,a];i=a[0];}return [i,[]];}
 function candidates(r){const [p,a]=split(r,8,30),out=[];for(const j of a){const [q,b]=split(j,8,6);if(b.length>=2&&N[q].d-N[p].d<=7)out.push(...b);else out.push(j);}return [p,out.slice(0,10)];}
 function makeRegion(r,name,confirmed){
  const [p,a]=candidates(r),reg={name,confirmed,source:confirmed?"operador":"geométrica",branches:a,labels:{}};
  const v=a.map(j=>sub(N[j].mean,N[p].x));
  const max=(vectors,axis)=>vectors.reduce((best,q,i)=>q[axis]>vectors[best][axis]?i:best,0);
  const min=(vectors,axis)=>vectors.reduce((best,q,i)=>q[axis]<vectors[best][axis]?i:best,0);
  if(name==="LSD"&&a.length===3){const u=v.map(q=>q.map(x=>x/Math.max(Math.hypot(...q),1e-6))),k1=max(u,2),k2=min(u,1),k3=max(u,1);
   if(new Set([k1,k2,k3]).size===3&&u[k1][2]>.65&&u[k2][1]<-.50&&u[k3][1]>.50&&u[k1][2]-Math.max(u[k2][2],u[k3][2])>.18)
    [[k1,"RB1"],[k2,"RB2"],[k3,"RB3"]].forEach(([k,n])=>reg.labels[a[k]]={name:n,confirmed:false});
  }else if(name==="LM"&&a.length===2){const u=max(v,0),d=1-u;if(v[u][0]>7&&v[d][0]<-3&&v[u][0]-v[d][0]>12){reg.labels[a[u]]={name:"RB4",confirmed:false};reg.labels[a[d]]={name:"RB5",confirmed:false};}}
  return reg;
 }
 function confirm(i,name,here=false){
  if(!allowed[name])throw Error("Territorio bronquial inválido.");
  let r=here?i:region(i);
  if(!here&&r===null)throw Error("No hay territorio candidato; utilice Registrar aquí en su entrada.");
  if(!valid(r)||r===data.root||N[r].h<8)throw Error("Sitúese en la entrada lobar, antes de sus divisiones.");
  if(here&&N[r].d<10)throw Error("Punto demasiado próximo al inicio proximal.");
  if(regions[r]?.name===name){regions[r].confirmed=true;regions[r].source="operador";}else regions[r]=makeRegion(r,name,true);
 }
 function division(r,j,name){if(!(children[regions[r].name]||[]).includes(name))return;
  if(!regions[j])regions[j]=makeRegion(j,name,true);
  else if(regions[j].name===name){regions[j].confirmed=true;regions[j].source="operador";}
  else throw Error("La división no coincide con el territorio reconocido; revise la TC y registre la entrada.");
 }
 function label(i,j,name,here=false){
  const r=region(i);if(r===null)throw Error("Sin territorio lobar.");
  const reg=regions[r];
  if(here){if(N[i].d-N[r].d<3)throw Error("Sitúese dentro del bronquio segmentario.");j=maxDist(reg.branches.filter(k=>contains(k,i)))??i;}
  else if(!reg.branches.includes(j))throw Error("Rama inválida.");
  if(!name&&!here){delete reg.labels[j];if(reg.subsegments)delete reg.subsegments[j];return;}
  if(!reg.confirmed)throw Error("Confirme primero el territorio.");
  if(!allowed[reg.name].includes(name))throw Error("Nombre no permitido en ese territorio.");
  if(Object.entries(reg.labels).some(([k,v])=>+k!==j&&v.name===name))throw Error("Nombre asignado a otra rama; retire primero esa etiqueta.");
  division(r,j,name);
  if(!reg.branches.includes(j))reg.branches.push(j);
  if(reg.labels[j]?.name!==name&&reg.subsegments)delete reg.subsegments[j];
  reg.labels[j]={name,confirmed:true};
 }
 function branches(r){return regions[r].branches.map(j=>{let k=j;
  while(N[k].d-N[j].d<8){const a=N[k].kids.filter(q=>N[q].h>=5);if(a.length!==1)break;k=a[0];}
  const lab=regions[r].labels[j]||{};
  return {id:j,ras:N[k].x,name:lab.name||"",confirmed:!!lab.confirmed,direction:direction(sub(N[k].x,N[r].x))};});}
 function review(r){const reg=regions[r],covered=new Set();for(const j of reg.branches){const s=reg.labels[j]?.name;if(allowed[reg.name].includes(s)){for(const n of coverage[s]||s.slice(2).split("+").map(Number))covered.add(n);}}
  return !reg.branches.length||!expected[reg.name].every(n=>covered.has(n))||reg.branches.some(j=>!reg.labels[j]?.name);
 }
 const nextFork=(start,limit=25)=>split(start,0,limit,true);
 function firstContext(r,start,code,i){
  const [fork,arms]=nextFork(start,60);if(![2,3].includes(arms.length))return null;
  const reg=regions[r],saved=reg.subsegments?.[start],manual=saved?.segment===code&&saved.fork===fork?saved.labels:{};
  const side=code.startsWith("RB")?1:-1,rank=N[fork].ranks[side]?.first||[],proposed=Object.fromEntries(rank.map(([j],n)=>[j,suffixes[0][n]])),used=Object.values(manual);
  return {segment:code,anchor:start,fork,current:arms.find(j=>contains(j,i))??null,can_edit:reg.confirmed&&!!reg.labels[start]?.confirmed,
   branches:arms.map(j=>({id:j,suffix:manual[j]||(!used.includes(proposed[j])?proposed[j]||"":""),confirmed:Object.hasOwn(manual,j),direction:N[fork].dirs[j]}))};
 }
 function guide(i,r){
  if(r===null)return {};
  const reg=regions[r],b=maxDist(reg.branches.filter(j=>contains(j,i)));
  if(b===null)return {location:"entrance"};
  const lab=reg.labels[b]||{},code=lab.name||"";
  if(!segCode(code))return {location:"division",division:code,confirmed:!!lab.confirmed};
  const side=code.startsWith("RB")?1:-1,first=firstContext(r,b,code,i),result={location:"segment",segment:code,code,confirmed:!!lab.confirmed,levels:[],first,next:[]};
  const rev=[i];let j=i;while(j!==b){j=N[j].p;if(!valid(j))return result;rev.push(j);}
  const path=rev.reverse();let depth=0;
  for(let t=0;t<path.length-1;t++){const j=path[t],k=path[t+1],a=N[j].sig;if(N[j].kids.length===1)continue;
   if(!a.includes(k)){result.uncertain="Rama corta o insuficientemente definida; no se amplía la nomenclatura.";return result;}
   if(a.length===1)continue;
   if(depth>=suffixes.length){result.uncertain="División más distal que la convención implementada.";return result;}
   let entry;
   if(depth===0&&first?.fork===j)entry=first.branches.find(v=>v.id===k);
   else{const rank=N[j].ranks[side]?.rank;const n=rank?.findIndex(v=>v[0]===k)??-1;if(n>=0)entry={suffix:suffixes[depth][n],direction:rank[n][1],confirmed:false};}
   if(!entry?.suffix){result.uncertain="División ambigua o sin nombre fiable; revise TC y confirme cuando corresponda.";return result;}
   result.code+=entry.suffix;result.levels.push(entry);depth++;
  }
  if(depth<suffixes.length){const [j,a]=nextFork(i);if(a.length>1){const rank=N[j].ranks[side]?.rank;if(rank)result.next=rank.map((v,n)=>({code:result.code+suffixes[depth][n],direction:v[1]}));else result.next_uncertain=true;}}
  return result;
 }
 function labelFirst(i,child,suffix){
  const r=region(i),g=guide(i,r),f=g.first;
  if(!f?.can_edit||!f.branches.some(b=>b.id===child))throw Error("Confirme primero el territorio y el segmento en TC.");
  if(!["","a","b","c"].includes(suffix))throw Error("Sufijo inválido.");
  const reg=regions[r],saved=reg.subsegments?.[f.anchor],labels=saved?.segment===f.segment&&saved.fork===f.fork?{...saved.labels}:{};
  if(suffix&&Object.entries(labels).some(([k,v])=>+k!==child&&v===suffix))throw Error("Ese nombre ya está confirmado en otra rama.");
  if(suffix)labels[child]=suffix;else delete labels[child];
  (reg.subsegments??={})[f.anchor]={segment:f.segment,fork:f.fork,labels};
 }
 return {region,contains,confirm,label,branches,review,guide,labelFirst,regions,nodes:N};
}
window.KurimotoLobarLogic={create};
})();
