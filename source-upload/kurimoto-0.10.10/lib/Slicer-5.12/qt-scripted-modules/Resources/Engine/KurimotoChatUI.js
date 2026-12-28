(()=>{
"use strict";
const el=id=>document.getElementById("bvchat-"+id);
let state=null,sending=false,pollTimer=null,signature="",lastFailure="",previousProvider="openai";
const providers={
 openai:{name:"OpenAI",model:"gpt-6.1-terra",url:"https://platform.openai.com/api-keys",hint:"sk-…"},
 claude:{name:"Claude",model:"claude-sonnet-5-5",url:"https://platform.claude.com/settings/keys",hint:"sk-ant-…"},
 gemini:{name:"Gemini",model:"gemini-helium",url:"https://aistudio.google.com/apikey",hint:"Clave de Google AI Studio"},
 deepseek:{name:"DeepSeek",model:"deepseek-flash",url:"https://platform.deepseek.com/api_keys",hint:"sk-…"},
 local:{name:"IA local",model:"",url:"",hint:""}
};
function selected(){return providers[el("provider").value]||providers.openai}
function heading(){
 const p=state?.configured?providers[state.provider]||providers.openai:selected();
 el("title").textContent="Conversación con el asistente · "+p.name;
 el("summary").textContent="Conexión con "+p.name;
 return p;
}
function selectProvider(){
 const p=selected(),local=el("provider").value==="local";
 el("remote").hidden=local;el("local").hidden=!local;el("local-token").value="";
 el("key").value="";el("key").placeholder=p.hint;el("model").value=p.model;
 el("consent").checked=false;el("context").checked=false;
 el("key-link").href=p.url;
 el("consent-text").textContent=local?"Confirmo que el modelo funciona exclusivamente en mi PC, sin servicios de nube ni conectores externos. No introduciré datos identificativos ni clínicos de pacientes.":"Acepto enviar mis preguntas de texto a "+p.name+". No introduciré datos identificativos ni clínicos de pacientes.";
 heading();
}
el("provider").onchange=()=>{
 selectProvider();
 if(el("provider").value==="local"){scan()}
 else{if(previousProvider==="local")action({op:"forget_local"});status("Configure su clave API para conversar.")}
 previousProvider=el("provider").value;
};
async function call(data){
 const r=await fetch("chat",{method:"POST",cache:"no-store",headers:{"Content-Type":"application/json"},body:JSON.stringify(data),signal:AbortSignal.timeout(20000)});
 if(!r.ok){let message="No se pudo comunicar con el chat local.";try{message=(await r.json()).error||message}catch(_){}throw Error(message)}
 return r.json();
}
function status(t,err=false){el("status").textContent=t;el("status").classList.toggle("error",err)}
function bubble(who,text,user=false,context=""){
 const div=document.createElement("div");div.className="chat-bubble"+(user?" user":"");
 const name=document.createElement("div");name.className="chat-who";name.textContent=who;div.appendChild(name);
 const content=document.createElement("div");content.textContent=text;div.appendChild(content);
 if(context){const c=document.createElement("div");c.className="chat-context";c.textContent=context;div.appendChild(c)}
 el("log").appendChild(div);
}
let modelSignature="";
function renderLocal(s){
 const list=s.local_models||[],sig=JSON.stringify(list);
 if(sig!==modelSignature){
  modelSignature=sig;el("local-model").replaceChildren();
  el("local-model").add(new Option(list.length?"Seleccione un modelo…":"Sin modelos detectados",""));
  list.forEach((m,i)=>{
   const engine=m.engine==="lmstudio"?"LM Studio":"Ollama";
   const size=m.size_gb!==undefined?" · "+m.size_gb+" GB":"";
   const loaded=m.loaded===true?" · cargado":"";
   el("local-model").add(new Option(engine+" · "+m.name+(m.id!==m.name?" ("+m.id+")":"")+size+loaded,String(i)));
  });
  if(list.length===1)el("local-model").value="0";
  else el("local-model").value="";
  el("consent").checked=false;
 }
 el("scan-status").textContent=s.discovering?"Buscando modelos locales…":Object.values(s.local_status||{}).join(" · ");
}
async function scan(){
 if(sending||state?.busy||state?.configured)return;
 let token=el("local-token").value.trim();el("local-token").value="";el("consent").checked=false;
 el("local-model").value="";
 await action({op:"discover",token});token="";
}
el("scan").onclick=scan;
el("local-model").onchange=()=>{el("consent").checked=false;controls()};
function controls(){
 const configured=!!state?.configured, waiting=sending||!!state?.busy;
 el("question").disabled=!configured||waiting;el("clear").disabled=!configured||waiting;
 const local=el("provider").value==="local";
 el("enable").disabled=waiting||(local&&!el("local-model").value);el("scan").disabled=waiting;el("local-token").disabled=waiting;el("local-model").disabled=waiting||!(state?.local_models||[]).length;el("disconnect").disabled=waiting;el("provider").disabled=waiting||configured;el("key").disabled=waiting;el("model").disabled=waiting;el("consent").disabled=waiting;heading();
 el("connect").hidden=configured;el("connected").hidden=!configured;el("disconnect").textContent=state?.provider==="local"?"Desconectar y limpiar chat":"Desconectar y borrar clave";
 el("context").disabled=waiting;el("model-name").textContent=configured?"Modelo: "+state.model+(state.provider==="local"?" · "+(state.local_engine==="lmstudio"?"LM Studio":"Ollama")+" · servidor local":" · Clave cargada para esta sesión."):"";
}
function render(s){
 state=s;if(s.configured&&providers[s.provider]){el("provider").value=s.provider;previousProvider=s.provider;}renderLocal(s);const sign=JSON.stringify([s.messages,s.pending]);
 if(sign!==signature){
  signature=sign;el("log").replaceChildren();
  if(!s.messages.length&&!s.pending)bubble("Asistente académico","Pregunte sobre la anatomía bronquial, la nomenclatura, las variantes o los controles de navegación.");
  s.messages.forEach(m=>bubble(m.role==="user"?"Usted":"Asistente académico",m.text,m.role==="user",m.context||""));
  if(s.pending)bubble("Usted",s.pending.text,true,s.pending.context||"");
  el("log").scrollTop=el("log").scrollHeight;
 }
 if(s.failed_question&&s.failed_question!==lastFailure&&!el("question").value)el("question").value=s.failed_question;
 lastFailure=s.failed_question||"";
 status(s.error|| (s.discovering?"Buscando modelos locales… Puede continuar navegando.":s.busy?"Consultando a "+(providers[s.provider]||providers.openai).name+"… Puede continuar navegando.":s.configured?"Chat disponible.":el("provider").value==="local"?"Seleccione el modelo local y active el chat.":"Configure su clave API para conversar."),!!s.error);
 controls();
}
function schedule(){
 if(pollTimer!==null)clearTimeout(pollTimer);
 pollTimer=setTimeout(poll,900);
}
async function poll(){
 pollTimer=null;
 try{const s=await call({op:"state"});render(s);if(s.busy)schedule()}
 catch(e){status("No se pudo consultar el estado del chat. Reintentando…",true);schedule()}
}
async function action(d){
 if(sending)return;
 sending=true;controls();
 try{const s=await call(d);render(s);if(s.busy)schedule();return true}
 catch(e){status(e.message,true);return false}
 finally{sending=false;controls()}
}
el("enable").onclick=async()=>{
 if(!el("consent").checked){status("Confirme el envío de texto antes de activar el chat.",true);return}
 if(el("provider").value==="local"){
  const i=el("local-model").value,m=i!==""?state?.local_models?.[Number(i)]:null;
  if(!m){status("Seleccione un modelo detectado.",true);return}
  if(await action({op:"configure_local",engine:m.engine,model:m.id,consent:true})){el("settings").open=false;el("question").focus()}
  return;
 }
 let key=el("key").value.trim();el("key").value="";
 if(await action({op:"configure",provider:el("provider").value,key,model:el("model").value.trim(),consent:true})){el("settings").open=false;el("question").focus()}
 key="";
};
el("disconnect").onclick=async()=>{if(await action({op:"disconnect"})){el("consent").checked=false;el("context").checked=false;el("question").value="";selectProvider();el("settings").open=true;if(el("provider").value==="local")status("Pulse Buscar / actualizar modelos locales.")}};
el("clear").onclick=async()=>{if(await action({op:"clear"}))el("question").value=""};
el("question").addEventListener("keydown",async e=>{
 if(e.key!=="Enter"||e.shiftKey||e.isComposing||e.keyCode===229)return;
 e.preventDefault();if(sending||state?.busy||!state?.configured)return;
 const q=el("question").value.trim();if(!q)return;el("question").value="";
 if(!await action({op:"ask",question:q,include_context:el("context").checked,anatomy:el("context").checked?(typeof lobarOverview!=="undefined"?lobarOverview?.chatContext?.()||{}:{}):{}})&&!el("question").value)el("question").value=q;
});
selectProvider();action({op:"state"}).then(()=>{if(state?.configured)el("settings").open=false});
})();

