"""Optional, text-only academic chat. No dependency on the viewer or its engine."""
import http.client
import json
import re
import ssl
import threading

DEFAULT_MODEL = "gpt-6.1-terra"
MAX_QUESTION = 2500
MAX_OUTPUT = 1800
MAX_TURNS = 6

INSTRUCTIONS = """Eres el asistente académico de Kurimoto Navigator, extensión de 3D Slicer
de Jaime Alberto Barreto Menéndez. Responde en español formal, claro y conciso, dirigido a
neumólogos y estudiantes. Ayuda a estudiar la anatomía traqueobronquial, sus variantes,
la nomenclatura segmentaria y periférica, el trazado bronquial inspirado en Kurimoto
y la interpretación de los controles de navegación virtual.
Distingue anatomía habitual, variante, hipótesis geométrica y etiqueta confirmada por
el operador. No tienes acceso a la TC, a las imágenes, a la máscara, ni a la broncoscopia
real. Una posición o código opcional es solo una etiqueta de la reconstrucción, no una
confirmación clínica. No inventes la ubicación, no des por confirmada una anatomía,
no recomiendes una ruta para intervenciones, biopsias, diagnósticos o tratamientos, ni
sustituyas la revisión de la TC o el juicio profesional. Si faltan datos, dilo.
Convención de la aplicación: RB1 apical, RB2 posterior, RB3 anterior; primeras divisiones
periféricas a/b/c, i/ii/iii, α/β/γ y x/y/z. El orden geométrico de la extensión propone
altura, posterioridad y lateralidad como criterios sucesivos; no es una equivalencia
anatómica universal. Si hay dudas de nomenclatura, recomienda verificar un atlas o la
publicación original. No inventes referencias, DOI ni citas; aclara si no puedes
verificarlas. Utiliza párrafos breves y listas simples, sin tablas extensas.
No solicites datos identificativos ni claves API. La navegación está restringida al eje candidato ya calculado hacia la diana. La punta roja del trazador endoluminal indica su extremo visible, no la diana. No puedes controlar el visor ni modificar la ruta.
Uso exclusivamente académico, no validado para uso clínico."""

LOBES = {"LSD","LM","LID","LSI","LII","BI","CUL","LIN"}
SEGMENTS = {"RB"+str(i) for i in range(1,11)} | {"LB"+str(i) for i in range(1,11)} | {"LB1+2","LB7+8"}
CODE = re.compile(r"(?:RB(?:10|[1-9])|LB(?:1\+2|7\+8|10|[1-9]))(?:[abc](?:i{1,3}(?:[αβγ](?:[xyz])?)?)?)?\Z")
MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,99}\Z")
KEY = re.compile(r"sk-[A-Za-z0-9_-]{10,500}\Z")
PROVIDERS = {
    "openai": ("OpenAI", DEFAULT_MODEL),
    "claude": ("Claude", "claude-sonnet-5-5"),
    "gemini": ("Gemini", "gemini-helium"),
    "deepseek": ("DeepSeek", "deepseek-flash"),
}
def valid_key(provider, key):
    if not isinstance(key,str) or not re.fullmatch(r"[A-Za-z0-9_-]{16,512}",key):
        return False
    if provider=="gemini":return not key.startswith("sk-")
    if provider=="claude":return key.startswith("sk-ant-")
    if provider=="deepseek":return bool(KEY.fullmatch(key)) and not key.startswith(("sk-ant-","sk-proj-","sk-svcacct-"))
    return bool(KEY.fullmatch(key)) and not key.startswith("sk-ant-")


class ChatError(Exception):
    pass

def anatomical_context(frame):
    # Intentionally whitelist labels only. Never serialize the frame or the mask.
    l = frame.get("lobar") or {}
    g = frame.get("guide") or {}
    if not l.get("active") or l.get("name") not in LOBES:
        return "Sin territorio reconocido."
    parts = ["Territorio: "+l["name"]+(" (confirmado por operador)" if l.get("confirmed") else " (propuesto)")]
    if g.get("location")=="segment" and g.get("segment") in SEGMENTS:
        parts.append("Segmento: "+g["segment"]+(" (confirmado por operador)" if g.get("segment_confirmed") else " (propuesto)"))
        code=g.get("code")
        if isinstance(code,str) and CODE.fullmatch(code):
            parts.append("Código periférico: "+code+" (revisar en TC)")
    elif g.get("location")=="division" and g.get("division") in LOBES:
        parts.append("División: "+g["division"]+" (revisar en TC)")
    return "; ".join(parts)

def request_payload(model, history, question, context):
    prompt = question
    if context:
        prompt += "\n\nContexto anatómico opcional de la sesión (solo etiquetas): "+context
    messages = [{"role":r,"content":t} for r,t in history[-MAX_TURNS*2:]]
    messages.append({"role":"user","content":prompt})
    payload = {"model":model,"instructions":INSTRUCTIONS,"input":messages,
               "max_output_tokens":MAX_OUTPUT,"store":False}
    if model == DEFAULT_MODEL or model.startswith(DEFAULT_MODEL+"-"):
        payload["reasoning"]={"effort":"none"}
    return payload, prompt

def api_error(status):
    return {
        400:"OpenAI rechazó la solicitud. Revise el modelo configurado.",
        401:"Clave API inválida o revocada. Desconecte y configure una nueva clave.",
        403:"La clave no tiene permisos para este modelo o proyecto.",
        404:"Modelo no disponible para su cuenta. Revise el identificador del modelo.",
        429:"Límite de uso o saldo API insuficiente. Revise su cuenta de OpenAI.",
    }.get(status,"OpenAI no pudo completar la consulta (HTTP %d)."%status)

def openai_request(key, payload):
    # Fixed host, verified TLS, no redirected credential, no third-party service.
    conn = http.client.HTTPSConnection("api.openai.com", 443, timeout=60,
                                        context=ssl.create_default_context())
    try:
        conn.request("POST","/v1/responses",
                     body=json.dumps(payload,ensure_ascii=False).encode("utf-8"),
                     headers={"Authorization":"Bearer "+key,"Content-Type":"application/json",
                              "Accept":"application/json"})
        response = conn.getresponse()
        if response.status!=200:
            raise ChatError(api_error(response.status))
        raw=response.read(1024*1024+1)
        if len(raw)>1024*1024:raise ChatError("Respuesta demasiado larga.")
        data=json.loads(raw)
        parts=[]
        for item in data.get("output",[]):
            if item.get("type")!="message":continue
            for part in item.get("content",[]):
                if part.get("type")=="output_text":parts.append(part.get("text",""))
                elif part.get("type")=="refusal":parts.append(part.get("refusal",""))
        answer="\n".join(x for x in parts if isinstance(x,str)).strip()
        if not answer:raise ChatError("El modelo no devolvió texto. Intente otra pregunta breve o modelo.")
        if data.get("status")=="incomplete":
            answer+="\n\n[Respuesta incompleta por el límite de salida.]"
        return answer[:12000]
    except ChatError:raise
    except ssl.SSLError:raise ChatError("No se pudo verificar la conexión segura con OpenAI.") from None
    except (TimeoutError,OSError,http.client.HTTPException):raise ChatError("No se pudo conectar con OpenAI o se agotó el tiempo de espera.") from None
    except Exception:raise ChatError("Respuesta de OpenAI no reconocida.") from None
    finally:conn.close()

def provider_payload(provider, model, history, question, context):
    # Preserve the original OpenAI adapter exactly.
    original,prompt=request_payload(model,history,question,context)
    messages=original["input"]
    if provider=="openai":return original,prompt
    if provider=="claude":
        payload={"model":model,"system":INSTRUCTIONS,"messages":messages,"max_tokens":MAX_OUTPUT}
        if model=="claude-sonnet-5-5":payload["output_config"]={"effort":"low"}
    elif provider=="gemini":
        steps=[]
        for m in messages:
            if m["role"]=="user":
                steps.append({"type":"user_input","content":[{"type":"text","text":m["content"]}]})
            else:
                steps.append({"type":"model_output","content":[{"type":"text","text":m["content"]}]})
        payload={"model":model,"system_instruction":INSTRUCTIONS,"input":steps,
                 "store":False,"generation_config":{"max_output_tokens":MAX_OUTPUT}}
        if model=="gemini-helium":payload["generation_config"]["thinking_level"]="low"
    elif provider=="deepseek":
        payload={"model":model,"messages":[{"role":"system","content":INSTRUCTIONS}]+messages,
                 "max_tokens":MAX_OUTPUT,"thinking":{"type":"disabled"}}
    else:raise ChatError("Proveedor no reconocido.")
    return payload,prompt

def provider_error(provider,status):
    name=PROVIDERS[provider][0]
    return {
        400:f"{name} rechazó la solicitud. Revise el modelo y la configuración.",
        401:f"Clave API inválida o revocada en {name}.",
        402:f"Saldo API insuficiente en {name}.",
        403:f"La clave no tiene permisos en {name}.",
        404:f"Modelo no disponible en {name}. Revise el identificador.",
        429:f"Límite de uso o saldo API insuficiente en {name}.",
        529:f"{name} está sobrecargado. Intente más tarde.",
    }.get(status,f"{name} no pudo completar la consulta (HTTP {status}).")

def provider_request(provider,key,payload):
    if provider=="openai":return openai_request(key,payload)
    # Fixed official HTTPS destinations. No user-controlled URL, redirects,
    # SDK dependencies, automatic retries, fallback, or remote tools.
    name=PROVIDERS[provider][0]
    if provider=="claude":
        host,path="api.anthropic.com","/v1/messages"
        auth={"Authorization":"Bearer "+key,"anthropic-version":"2026-10-21"}
    elif provider=="gemini":
        host,path="generativelanguage.googleapis.com","/v1beta/interactions"
        auth={"x-goog-api-key":key,"Api-Revision":"2026-05-20"}
    elif provider=="deepseek":
        host,path="api.deepseek.com","/chat/completions"
        auth={"Authorization":"Bearer "+key}
    else:raise ChatError("Proveedor no reconocido.")
    conn=None
    try:
        conn=http.client.HTTPSConnection(host,443,timeout=60,context=ssl.create_default_context())
        conn.request("POST",path,body=json.dumps(payload,ensure_ascii=False).encode("utf-8"),
                     headers={"Content-Type":"application/json","Accept":"application/json",**auth})
        response=conn.getresponse()
        if response.status!=200:raise ChatError(provider_error(provider,response.status))
        raw=response.read(1024*1024+1)
        if len(raw)>1024*1024:raise ChatError("Respuesta demasiado larga.")
        data=json.loads(raw)
        partial=False
        if provider=="claude":
            parts=[p.get("text","") for p in data.get("content",[]) if p.get("type")=="text"]
            partial=data.get("stop_reason")=="max_tokens"
        elif provider=="gemini":
            parts=[p.get("text","") for step in data.get("steps",[]) if step.get("type")=="model_output"
                   for p in step.get("content",[]) if p.get("type")=="text"]
            partial=data.get("status")=="incomplete"
            if data.get("status") not in ("completed","incomplete"):raise ChatError("Gemini no completó la respuesta.")
        else:
            choice=data["choices"][0]
            parts=[choice["message"].get("content","")]
            partial=choice.get("finish_reason")=="length"
        answer="\n".join(x for x in parts if isinstance(x,str)).strip()
        if not answer:raise ChatError(f"{name} no devolvió texto. Intente otra pregunta breve o modelo.")
        if partial:answer+="\n\n[Respuesta incompleta por el límite de salida.]"
        return answer[:12000]
    except ChatError:raise
    except ssl.SSLError:raise ChatError(f"No se pudo verificar la conexión segura con {name}.") from None
    except (TimeoutError,OSError,http.client.HTTPException):raise ChatError(f"No se pudo conectar con {name} o se agotó el tiempo de espera.") from None
    except Exception:raise ChatError(f"Respuesta de {name} no reconocida.") from None
    finally:
        if conn is not None:conn.close()

class ChatSession:
    def __init__(self, transport=None):
        self._lock=threading.Lock()
        self._transport=transport or openai_request
        self._key=None
        self._local_active=False
        self._local_engine=""
        self._local_token=""
        self._local_models=[]
        self._local_status={}
        self._discovering=False
        self._provider="openai"
        self._model=DEFAULT_MODEL
        self._history=[]
        self._messages=[]
        self._pending=None
        self._error=""
        self._failed=""
    def _state(self):
        return {"configured":bool(self._key) or self._local_active,"provider":self._provider,"model":self._model,"busy":self._pending is not None or self._discovering,
                "discovering":self._discovering,"local_models":[dict(m) for m in self._local_models],"local_status":dict(self._local_status),"local_engine":self._local_engine,
                "messages":[dict(m) for m in self._messages],
                "pending":self._pending,"error":self._error,"failed_question":self._failed}
    def handle(self,d,frame):
        if not isinstance(d,dict):raise ChatError("Solicitud de chat inválida.")
        op=d.get("op")
        with self._lock:
            if op=="state":return self._state()
            if self._pending is not None or self._discovering:raise ChatError("Hay una operación de chat en curso.")
            if op=="discover":
                if self._key or self._local_active:raise ChatError("Desconecte primero el proveedor activo.")
                token=d.get("token","")
                if not isinstance(token,str) or (token and not re.fullmatch(r"[A-Za-z0-9_.~-]{8,512}",token)):raise ChatError("Token local inválido.")
                self._local_token="";self._local_models=[];self._local_status={};self._error=""
                self._discovering=True
                try:threading.Thread(target=self._discover,args=(token,),daemon=True).start()
                except Exception:
                    self._discovering=False
                    raise ChatError("No se pudo iniciar la búsqueda local.") from None
            elif op=="configure_local":
                if self._key or self._local_active:raise ChatError("Desconecte primero el proveedor activo.")
                if d.get("consent") is not True:raise ChatError("Confirme el uso exclusivamente local del servidor.")
                engine=d.get("engine");model=d.get("model")
                if not any(m["engine"]==engine and m["id"]==model for m in self._local_models):
                    raise ChatError("Seleccione un modelo local detectado.")
                self._provider="local";self._local_active=True;self._local_engine=engine;self._model=model
                if engine!="lmstudio":self._local_token=""
                self._history=[];self._messages=[];self._error="";self._failed=""
            elif op=="configure":
                if self._key or self._local_active:raise ChatError("Desconecte primero el proveedor activo.")
                provider=d.get("provider","openai")
                if not isinstance(provider,str) or provider not in PROVIDERS:raise ChatError("Proveedor no reconocido.")
                name,default=PROVIDERS[provider]
                key=d.get("key");model=d.get("model",default)
                if d.get("consent") is not True:raise ChatError("Confirme el envío de texto a "+name+".")
                if not isinstance(key,str) or not valid_key(provider,key.strip()):raise ChatError("Introduzca la clave API completa de "+name+".")
                if not isinstance(model,str) or not MODEL.fullmatch(model.strip()):raise ChatError("Identificador de modelo inválido.")
                self._provider=provider;self._key=key.strip();self._model=model.strip()
                self._local_token="";self._local_models=[];self._local_status={};self._local_engine=""
                self._history=[];self._messages=[];self._error="";self._failed=""
            elif op in ("clear","disconnect"):
                self._history=[];self._messages=[];self._error="";self._failed=""
                if op=="disconnect":
                    self._key=None;self._local_active=False;self._local_token="";self._local_engine=""
                    self._local_models=[];self._local_status={}
            elif op=="forget_local":
                if not self._local_active:
                    self._local_token="";self._local_models=[];self._local_status={}
            elif op=="ask":
                if not self._key and not self._local_active:raise ChatError("Configure primero el asistente.")
                q=d.get("question")
                if not isinstance(q,str) or not 1<=len(q.strip())<=MAX_QUESTION:
                    raise ChatError("Escriba una pregunta de hasta %d caracteres."%MAX_QUESTION)
                q=q.strip()
                if (self._key and self._key in q) or (self._local_token and self._local_token in q) or re.search(r"(?:sk-[A-Za-z0-9_-]{10,}|AIza[A-Za-z0-9_-]{20,})",q):
                    raise ChatError("No incluya claves API en las preguntas.")
                context=anatomical_context(frame) if d.get("include_context") is True else ""
                # Keep user-controlled history bounded, and do not include case data unless requested.
                if self._local_active:
                    original,prompt=request_payload(self._model,self._history,q,context)
                    payload={"model":self._model,"messages":[{"role":"system","content":INSTRUCTIONS}]+original["input"]}
                else:payload,prompt=provider_payload(self._provider,self._model,self._history,q,context)
                self._pending={"text":q,"context":context}
                self._error="";self._failed=""
                try:
                    threading.Thread(target=self._answer,args=(self._provider,self._key,payload,prompt,q,context,self._local_engine,self._local_token),daemon=True).start()
                except Exception:
                    self._pending=None
                    raise ChatError("No se pudo iniciar la consulta.") from None
            else:raise ChatError("Operación de chat desconocida.")
            return self._state()
    def _discover(self,token):
        try:
            from KurimotoLocal import discover
            models,status=discover(token)
        except Exception:
            models,status=[],{"local":"No se pudo completar la búsqueda local."}
        with self._lock:
            if token:
                models=[m for m in models if token not in m["id"] and token not in m["name"]]
                status={k:v.replace(token,"[token omitido]") for k,v in status.items()}
            self._local_models=models;self._local_status=status
            self._local_token=token if any(m["engine"]=="lmstudio" for m in models) else ""
            self._discovering=False
    def _answer(self,provider,key,payload,prompt,q,context,engine="",token=""):
        try:
            if provider=="local":
                from KurimotoLocal import answer as local_answer, LocalError
                try:answer=local_answer(engine,token,payload["model"],payload["messages"],MAX_OUTPUT)
                except LocalError as e:raise ChatError(str(e)) from None
            else:answer=self._transport(key,payload) if provider=="openai" else provider_request(provider,key,payload)
            # Defense in depth: never echo the configured secret in local output.
            for secret in (key,token):
                if secret:answer=answer.replace(secret,"[clave omitida]")
            err=""
        except ChatError as e:
            answer="";err=str(e)
            for secret in (key,token):
                if secret:err=err.replace(secret,"[clave omitida]")
        except Exception:
            answer="";err="No se pudo completar la consulta."
        with self._lock:
            if err:
                self._error=err;self._failed=q
            else:
                self._history=(self._history+[("user",prompt),("assistant",answer)])[-MAX_TURNS*2:]
                self._messages=(self._messages+[{"role":"user","text":q,"context":context},
                                                {"role":"assistant","text":answer}])[-MAX_TURNS*2:]
            self._pending=None
