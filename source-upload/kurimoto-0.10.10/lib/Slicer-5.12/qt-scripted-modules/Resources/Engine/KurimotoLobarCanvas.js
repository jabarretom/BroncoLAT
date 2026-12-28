/* Read-only, local orthographic lumen map; BV 0.5.24 RAS XYZ convention.
   Projection is display-only; no manipulation of CT, mask or route. */
(() => {
"use strict";
const N=560, BASE=[[-1,0,0],[0,0,-1],[0,1,0]];
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
const mul=(a,b)=>a.map(row=>[0,1,2].map(j=>dot(row,b.map(r=>r[j]))));
const transpose=a=>a[0].map((_,j)=>a.map(r=>r[j]));
function axesXYZ(x,y,z){
 const [a,b,c]=[x,y,z].map(v=>v*Math.PI/180);
 const rx=[[1,0,0],[0,Math.cos(a),-Math.sin(a)],[0,Math.sin(a),Math.cos(a)]];
 const ry=[[Math.cos(b),0,Math.sin(b)],[0,1,0],[-Math.sin(b),0,Math.cos(b)]];
 const rz=[[Math.cos(c),-Math.sin(c),0],[Math.sin(c),Math.cos(c),0],[0,0,1]];
 return mul(BASE,transpose(mul(mul(rz,ry),rx)));
}
function describeOrientation(axes){
 const [x,,d]=axes,rad=180/Math.PI;
 const h=Math.hypot(d[0],d[1]),incl=Math.atan2(h,d[2])*rad;
 const polar=h<Math.sin(.5/rad);
 const az=(Math.atan2(d[0],d[1])*rad+360)%360;
 const refRight=polar?[d[2]>=0?1:-1,0,0]:[-d[1]/h,d[0]/h,0];
 const refUp=polar?[0,1,0]:[-d[2]*d[0]/h,-d[2]*d[1]/h,h];
 const roll=Math.round(Math.atan2(dot(x,refUp),dot(x,refRight))*rad)||0;
 const compass=["anterior","anterior derecha","derecha","posterior derecha","posterior","posterior izquierda","izquierda","anterior izquierda"];
 let name="Oblicua "+compass[Math.round(az/45)%8]+(incl<89.5?" superior":incl>90.5?" inferior":"");
 if(polar)name=d[2]>=0?"Superior":"Inferior";
 else if(Math.abs(incl-90)<.5){
  const k=Math.round(az/90);
  if(Math.abs(az-k*90)<.5)name=["Frontal","Lateral derecha","Posterior","Lateral izquierda"][k%4];
 }
 return name+" · "+(polar?"Az —":"Az "+Math.round(az)%360+"°")+" · Incl. "+Math.round(incl)+"° · Giro "+roll+"°";
}
function direction(row){
 const pos=["R","A","S"],neg=["L","P","I"];
 return row.map((v,i)=>({v,i})).filter(o=>Math.abs(o.v)>.22).sort((a,b)=>Math.abs(b.v)-Math.abs(a.v)).map(o=>(o.v>0?pos:neg)[o.i]).join("/");
}
function create(payload,path,target,inside,selection=null){
 const el=id=>document.getElementById(id),canvas=el("lobarCanvas"),ctx=canvas.getContext("2d");
 const cacheCanvas=document.createElement("canvas");cacheCanvas.width=cacheCanvas.height=N;
 const bg=cacheCanvas.getContext("2d"),img=bg.createImageData(N,N);
 const rgb=img.data,A=payload.affine,linear=A.map(r=>r.slice(0,3)).slice(0,3),origin=A.slice(0,3).map(r=>r[3]);
 const raw=atob(payload.ijk_le16),bytes=new Uint8Array(raw.length);
 for(let j=0;j<raw.length;j++)bytes[j]=raw.charCodeAt(j);
 if(bytes.length!==payload.count*6)throw Error("Datos de máscara incompletos");
 const coords=new Uint16Array(bytes.buffer);
 const [nk,nj,ni]=payload.shape_kji,corners=[];
 for(const i of [0,ni-1])for(const j of [0,nj-1])for(const k of [0,nk-1])corners.push(linear.map((r,n)=>dot(r,[i,j,k])+origin[n]));
 let angles=[0,0,0],rendered=null,frame=0,paintTimer=null,labelTimer=null,drag=null,labels=[],selected=null;
 const depth=new Float32Array(N*N),temp=new Float32Array(N*N),spread=new Float32Array(N*N),distance=new Float32Array(N*N);
 function project(q,p=rendered){return [(dot(q,p.axes[0])-p.center[0])*p.scale+(N-1)/2,(dot(q,p.axes[1])-p.center[1])*p.scale+(N-1)/2];}
 function build(){
  const axes=axesXYZ(...angles),world=corners.map(q=>axes.map(r=>dot(q,r)));
  const mins=[0,1,2].map(j=>Math.min(...world.map(q=>q[j]))), maxs=[0,1,2].map(j=>Math.max(...world.map(q=>q[j])));
  const center=mins.map((v,j)=>(v+maxs[j])/2),scale=(N-64)/Math.max(maxs[0]-mins[0],maxs[1]-mins[1],1);
  const m=mul(axes,linear),o=axes.map(r=>dot(r,origin));
  const offset=[(o[0]-center[0])*scale+(N-1)/2,(o[1]-center[1])*scale+(N-1)/2,o[2]];
  const X=m[0].map(v=>v*scale),Y=m[1].map(v=>v*scale),Z=m[2];
  depth.fill(-Infinity);
  for(let j=0;j<coords.length;j+=3){
   const a=coords[j],b=coords[j+1],c=coords[j+2];
   const x=Math.round(X[0]*a+X[1]*b+X[2]*c+offset[0]),y=Math.round(Y[0]*a+Y[1]*b+Y[2]*c+offset[1]);
   if(x<0||x>=N||y<0||y>=N)continue;
   const v=Z[0]*a+Z[1]*b+Z[2]*c+offset[2],idx=y*N+x;
   if(v>depth[idx])depth[idx]=v;
  }
  // BV physical voxel footprint, separable rectangular maximum filter.
  const [rx,ry]=m.slice(0,2).map(r=>Math.min(N-1,Math.max(1,Math.ceil(r.reduce((s,v)=>s+Math.abs(v),0)*scale/2))));
  // Linear-time max filter even for anisotropic voxels.
  const deque=new Int32Array(N);
  function dilate(src,dst,r,vertical){
   for(let line=0;line<N;line++){let head=0,tail=0,next=0; const idx=p=>vertical?p*N+line:line*N+p;
    for(let p=0;p<N;p++){
     while(next<=Math.min(N-1,p+r)){const value=src[idx(next)];while(tail>head&&src[idx(deque[tail-1])]<=value)tail--;deque[tail++]=next++;}
     while(tail>head&&deque[head]<p-r)head++;
     dst[idx(p)]=src[idx(deque[head])];
    }
   }
  }
  dilate(depth,temp,rx,false);dilate(temp,spread,ry,true);
  const valid=[];
  for(let j=0;j<spread.length;j++){if(Number.isFinite(spread[j])){valid.push(spread[j]);distance[j]=N*2;}else distance[j]=0;}
  valid.sort((a,b)=>a-b);
  const lo=valid[Math.floor((valid.length-1)*.05)]??0,hi=valid[Math.floor((valid.length-1)*.95)]??1;
  // Chamfer approximation of BV's edge shading, solely visual.
  const d=Math.SQRT2;
  for(let y=0;y<N;y++)for(let x=0;x<N;x++){let j=y*N+x;if(!distance[j])continue;
   distance[j]=Math.min(distance[j],x?distance[j-1]+1:1,y?distance[j-N]+1:1,x&&y?distance[j-N-1]+d:d,x<N-1&&y?distance[j-N+1]+d:d);}
  for(let y=N-1;y>=0;y--)for(let x=N-1;x>=0;x--){let j=y*N+x;if(!distance[j])continue;
   distance[j]=Math.min(distance[j],x<N-1?distance[j+1]+1:1,y<N-1?distance[j+N]+1:1,x<N-1&&y<N-1?distance[j+N+1]+d:d,x&&y<N-1?distance[j+N-1]+d:d);}
  for(let j=0;j<spread.length;j++){let i=j*4; if(Number.isFinite(spread[j])){
    const shade=Math.max(0,Math.min(1,(spread[j]-lo)/Math.max(hi-lo,1))),edge=1-Math.exp(-distance[j]/3),v=.32+.39*edge+.27*shade;
    rgb[i]=91*v+4;rgb[i+1]=200*v+11;rgb[i+2]=209*v+15;
   }else{rgb[i]=12;rgb[i+1]=20;rgb[i+2]=32;}rgb[i+3]=255;}
  bg.putImageData(img,0,0);
  rendered={axes,center,scale,angles:angles.slice()};
  paint();
 }
 function paint(){
  if(!rendered)return;
  ctx.drawImage(cacheCanvas,0,0);
  const p=rendered;
  function line(points,color,width){if(!points.length)return;ctx.beginPath();points.forEach((q,j)=>{const [x,y]=project(q);j?ctx.lineTo(x,y):ctx.moveTo(x,y)});ctx.strokeStyle=color;ctx.lineWidth=width;ctx.lineJoin="round";ctx.lineCap="round";ctx.stroke();}
  function localLine(end,color,width){let run=[];for(let j=0;j<=end;j++){if(inside[j])run.push(path[j]);else{line(run,color,width);run=[];}}line(run,color,width);}
  localLine(path.length-1,"rgba(230,241,246,.85)",2.2);localLine(frame,"#49ff78",3);
  function dotAt(q,color,r){const [x,y]=project(q);ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fillStyle=color;ctx.fill();ctx.strokeStyle="#fff";ctx.lineWidth=1.5;ctx.stroke();}
  if(inside[frame])dotAt(path[frame],"#ff5555",6);
  for(const b of labels){const [x,y]=project(b.ras);if(b.id===selected){ctx.beginPath();ctx.arc(x,y,8,0,Math.PI*2);ctx.strokeStyle="#dbeafe";ctx.lineWidth=1.4;ctx.stroke();}
   if(b.name){ctx.fillStyle=b.confirmed?"#dff9fb":"#f5d58b";ctx.font="bold 13px system-ui";ctx.textAlign="left";ctx.fillText(b.name+(b.confirmed?"":"?"),x+7,y-7);}}

  const [x,y]=p.axes,orientationLabels=[direction(y.map(v=>-v)),direction(y),direction(x.map(v=>-v)),direction(x)];
  ctx.fillStyle="#cbd5e1";ctx.font="13px system-ui";ctx.textAlign="center";ctx.fillText(orientationLabels[0],N/2,17);ctx.fillText(orientationLabels[1],N/2,N-7);
  ctx.textAlign="left";ctx.fillText(orientationLabels[2],8,N/2);ctx.textAlign="right";ctx.fillText(orientationLabels[3],N-8,N/2);
 }
 function queue(reset=false){
  clearTimeout(paintTimer);clearTimeout(labelTimer);
  paintTimer=setTimeout(()=>{paintTimer=null;build();if(reset)el("lobarOrientation").textContent=describeOrientation(rendered.axes);},reset?0:55);
  labelTimer=setTimeout(()=>{if(rendered)el("lobarOrientation").textContent=describeOrientation(rendered.axes);},reset?60:1000);
 }
 function set(axis,value){angles[axis]=Math.max(-180,Math.min(180,Math.round(value)));sync();queue();}
 function sync(){["X","Y","Z"].forEach((a,j)=>{el("lobar"+a).value=angles[j];el("lobar"+a+"Value").textContent=angles[j]+"°";});}
 ["X","Y","Z"].forEach((a,j)=>{el("lobar"+a).oninput=e=>set(j,+e.target.value);el("lobar"+a+"Reset").onclick=()=>set(j,0);});
 el("lobarReset").onclick=()=>{angles=[0,0,0];sync();queue(true);};
 canvas.addEventListener("pointerdown",e=>{if(e.button!==0)return;drag={id:e.pointerId,x:e.clientX,y:e.clientY,start:angles.slice(),axis:null};canvas.setPointerCapture(e.pointerId);e.preventDefault();});
 canvas.addEventListener("pointermove",e=>{if(!drag||drag.id!==e.pointerId)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;if(drag.axis===null){if(Math.max(Math.abs(dx),Math.abs(dy))<5)return;drag.axis=Math.abs(dy)>=Math.abs(dx)?0:1;}set(drag.axis,drag.start[drag.axis]+(drag.axis===0?dy*180/Math.max(1,canvas.clientHeight):dx*180/Math.max(1,canvas.clientWidth)));});
 canvas.addEventListener("pointerup",e=>{
  if(drag?.id!==e.pointerId)return;
  const click=drag.axis===null&&Math.max(Math.abs(e.clientX-drag.x),Math.abs(e.clientY-drag.y))<5;drag=null;
  if(click&&selection&&window.KurimotoRoutePick){
   try{window.KurimotoRoutePick.select(e,canvas,path,inside,selection,project,paintTimer===null&&!!rendered&&angles.every((v,j)=>v===rendered.angles[j]));}
   catch(error){console.warn(error);selection.status("No se pudo seleccionar esa posición. Utilice los controles de navegación.");}
  }
 });
 for(const event of ["pointercancel","lostpointercapture"])canvas.addEventListener(event,e=>{if(drag?.id===e.pointerId)drag=null;});
 const initial=inside.findIndex(Boolean);if(initial>=0)frame=initial;sync();build();el("lobarOrientation").textContent=describeOrientation(rendered.axes);
 return {getAngles(){return angles.slice();},setAngles(value){if(!Array.isArray(value)||value.length!==3||!value.every(v=>Number.isInteger(v)&&v>=-180&&v<=180))throw Error("Giros inválidos.");drag=null;angles=value.slice();sync();queue(true);},setFrame(point){if(Number.isInteger(point)&&point>=0&&point<path.length){frame=point;paint();}},setLabels(value,id){labels=value;selected=id;paint();},destroy(){clearTimeout(paintTimer);clearTimeout(labelTimer);}};
}
window.KurimotoLobarCanvas={create};
})();
