"""Optional local LLM adapters. Only loopback; no SDK, downloads or subprocesses."""
import http.client
import json
import re

ENGINES={"lmstudio": ("LM Studio",1234), "ollama": ("Ollama",11434)}
ID=re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.:/-]{0,255}\Z")
MAX_BYTES=2*1024*1024

class LocalError(Exception):
    def __init__(self,message,status=None):
        super().__init__(message);self.status=status

def request(engine,path,token="",body=None,timeout=3):
    name,port=ENGINES[engine]
    # HTTPConnection to a fixed numeric loopback address does not use proxies or redirects.
    conn=None
    try:
        conn=http.client.HTTPConnection("127.0.0.1",port,timeout=timeout)
        headers={"Accept":"application/json"}
        if engine=="lmstudio" and token:headers["Authorization"]="Bearer "+token
        if body is not None:headers["Content-Type"]="application/json"
        conn.request("POST" if body is not None else "GET",path,
                     body=json.dumps(body,ensure_ascii=False).encode("utf-8") if body is not None else None,
                     headers=headers)
        resp=conn.getresponse()
        if resp.status!=200:
            if resp.status in (401,403):msg=f"{name}: acceso denegado; revise la autenticación del servidor."
            elif resp.status==404:msg=f"{name}: modelo o función no disponible; actualice la lista."
            elif resp.status in (500,503):msg=f"{name}: el servidor no pudo completar la operación; revise su registro y memoria."
            else:msg=f"{name}: solicitud no completada (HTTP {resp.status})."
            raise LocalError(msg,resp.status)
        raw=resp.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:raise LocalError(f"{name}: respuesta demasiado extensa.")
        d=json.loads(raw)
        if not isinstance(d,dict):raise ValueError()
        return d
    except LocalError:raise
    except TimeoutError:raise LocalError(f"{name}: tiempo de espera agotado; revise si el modelo está procesando.") from None
    except (OSError,http.client.HTTPException):raise LocalError(f"{name}: servidor no accesible en 127.0.0.1:{port}.") from None
    except Exception:raise LocalError(f"{name}: respuesta no reconocida.") from None
    finally:
        if conn is not None:conn.close()

def known_remote(data,model=""):
    # Deny cloud-labelled IDs and explicit remote metadata, including nested details.
    for d in (data,data.get("details",{}),data.get("model_info",{})):
        if not isinstance(d,dict):continue
        if any(d.get(k) for k in ("remote_host","remote_model","cloud","is_cloud","is_remote","cloud_model","remote_url")):return True
        if str(d.get("source","")).lower() in ("cloud","remote","hosted"):return True
    if not isinstance(model,str):return True
    low=model.lower()
    return bool(re.search(r"(?:^|[-_:/])cloud(?:$|[-_:/])",low) or "ollama.com/" in low or "://" in low)

def valid_model(model):
    return isinstance(model,str) and bool(ID.fullmatch(model)) and not known_remote({},model)

def model_entry(engine,model,name,size=None,loaded=None):
    if not valid_model(model):return None
    if not isinstance(name,str) or len(name)>200 or any(ord(c)<32 for c in name):name=model
    d={"engine":engine,"id":model,"name":name,"loaded":loaded}
    if type(size) is int and size>0:d["size_gb"]=round(size/1e9,1)
    return d

def local_models(engine,token=""):
    entries=[]
    if engine=="lmstudio":
        try:d=request(engine,"/api/v1/models",token)
        except LocalError as e:
            if e.status not in (404,405):raise
            # Older LM Studio exposes model types and load state under v0.
            d=request(engine,"/api/v0/models",token)
            if not isinstance(d.get("data"),list):raise LocalError("LM Studio: catálogo no reconocido.")
            for m in d["data"]:
                if not isinstance(m,dict):continue
                mid=m.get("id","")
                if m.get("type") not in ("llm","vlm") or m.get("compatibility_type") not in ("gguf","mlx") or known_remote(m,mid):continue
                entries.append(model_entry(engine,mid,mid,m.get("size_bytes"),m.get("state")=="loaded"))
        else:
            if not isinstance(d.get("models"),list):raise LocalError("LM Studio: catálogo no reconocido.")
            for m in d["models"]:
                if not isinstance(m,dict):continue
                mid=m.get("key","")
                if m.get("type")!="llm" or m.get("format") not in ("gguf","mlx") or type(m.get("size_bytes")) is not int or m["size_bytes"]<=0 or known_remote(m,mid):continue
                instances=m.get("loaded_instances") or []
                # Use the loaded instance identifier if available, otherwise the downloaded model key.
                ids=[x["id"] for x in instances if isinstance(x,dict) and valid_model(x.get("id")) and not known_remote(x,x["id"])]
                for ident in ids or [mid]:
                    entries.append(model_entry(engine,ident,m.get("display_name",mid),m.get("size_bytes"),bool(ids)))
    elif engine=="ollama":
        d=request(engine,"/api/tags")
        if not isinstance(d.get("models"),list):raise LocalError("Ollama: catálogo no reconocido.")
        for m in d["models"]:
            if not isinstance(m,dict):continue
            mid=m.get("name") or m.get("model") or ""
            details=m.get("details") or {}
            if not isinstance(details,dict):continue
            if known_remote(m,mid) or type(m.get("size")) is not int or m["size"]<=0 or details.get("format")!="gguf":continue
            if re.search(r"embed|nomic-bert|bge-m3|all-minilm",mid.lower()+" "+str(details.get("family","")).lower()):continue
            entries.append(model_entry(engine,mid,mid,m["size"]))
    else:raise LocalError("Motor local no reconocido.")
    unique={}
    for e in entries:
        if e is not None:unique[e["id"]]=e
    return sorted(unique.values(),key=lambda e:(e["loaded"] is not True,e["name"].lower(),e["id"]))[:150]

def discover(token=""):
    models=[];status={}
    for engine,(name,port) in ENGINES.items():
        try:
            found=local_models(engine,token if engine=="lmstudio" else "")
            models.extend(found);status[engine]=f"{name}: {len(found)} modelo(s) local(es) disponible(s)." if found else f"{name}: no se encontraron modelos conversacionales locales."
        except LocalError as e:status[engine]=str(e)
        except Exception:status[engine]=f"{name}: catálogo no reconocido."
    return models,status

def answer(engine,token,model,messages,max_tokens):
    # Recheck the catalog on each request: no arbitrary or stale model identifiers.
    if model not in {m["id"] for m in local_models(engine,token)}:
        raise LocalError("El modelo ya no aparece como local. Desconecte y vuelva a buscar modelos.")
    if engine=="ollama":
        info=request(engine,"/api/show",body={"model":model},timeout=10)
        caps=info.get("capabilities")
        if known_remote(info,model) or (isinstance(caps,list) and "completion" not in caps):
            raise LocalError("Ollama: seleccione un modelo conversacional local, no de nube ni de embeddings.")
        # Local inference returns only the final text. Release the model after
        # our request instead of leaving our model resident in GPU memory.
        result=request(engine,"/api/chat",body={"model":model,"messages":messages,"stream":False,
                       "think":False,"options":{"num_predict":max_tokens},"keep_alive":0},timeout=240)
        text=result.get("message",{}).get("content","")
        partial=result.get("done_reason")=="length"
    elif engine=="lmstudio":
        result=request(engine,"/v1/chat/completions",token,{"model":model,"messages":messages,
                       "stream":False,"max_tokens":max_tokens},timeout=240)
        try:
            choice=result["choices"][0];text=choice["message"]["content"];partial=choice.get("finish_reason")=="length"
        except (KeyError,IndexError,TypeError):raise LocalError("LM Studio no devolvió una respuesta de chat reconocida.") from None
    else:raise LocalError("Motor local no reconocido.")
    if not isinstance(text,str):raise LocalError("El modelo local no devolvió texto.")
    # Some older reasoning models wrap their reasoning in <think> blocks.
    text=re.sub(r"<think>.*?</think>","",text,flags=re.S|re.I)
    text=re.sub(r"<think>.*$","",text,flags=re.S|re.I).strip()
    if not text:raise LocalError("El modelo local no devolvió una respuesta final. Pruebe un modelo más ligero o una pregunta breve.")
    if partial:text+="\n\n[Respuesta incompleta por el límite de salida.]"
    return text[:12000]
