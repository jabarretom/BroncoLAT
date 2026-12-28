"""Atomic, case-bound local navigation session storage (never chat data)."""
import hashlib
import json
import os
import re
import tempfile
from datetime import datetime, timezone

MAX_BYTES=512*1024
FILENAME="sesion_navegacion.json"

def identity(folder):
    h=hashlib.sha256()
    for name in ("viewer_data.json","airway_map_data.js","lobar_data.js"):
        p=folder/name
        h.update(name.encode()+b"\0")
        if not p.is_file():
            h.update(b"missing\0")
            continue
        with p.open("rb") as f:
            for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
        h.update(b"\0")
    return h.hexdigest()

def valid_angle(a):
    return a is None or (type(a) is list and len(a)==3 and all(type(v) is int and -180<=v<=180 for v in a))

def validate(s, data):
    def require(ok):
        if not ok:raise ValueError("Sesión inválida o incompatible.")
    require(type(s) is dict and set(s)=={"frame","station","airway","lobar","guide","pause","mode","annotations","notes"})
    require(type(s["frame"]) is int and 0<=s["frame"]<len(data["frames"]))
    j=s["station"];require(type(j) is int and (j==-1 or 0<=j<len(data["maps"]) and data["maps"][j]["frame"]==s["frame"]))
    require(valid_angle(s["airway"]) and valid_angle(s["lobar"]))
    require(type(s["guide"]) is bool and type(s["pause"]) is bool and s["mode"] in ("hierarchy","schematic","drawing"))
    require(type(s["notes"]) is str and len(s["notes"])<=4000)
    # Prevent accidental saving of recognizable API credentials in notes.
    require(not re.search(r"(?:sk-[A-Za-z0-9_-]{10,}|AIza[A-Za-z0-9_-]{20,})",s["notes"]))
    ops=s["annotations"];require(type(ops) is list and len(ops)<=5000)
    names={"LSD","LM","LID","LSI","LII","BI","CUL","LIN"}
    for op in ops:
        require(type(op) is dict and type(op.get("point")) is int and 0<=op["point"]<len(data["path_ras"]))
        k=op.get("kind")
        if k=="confirm":require(set(op)=={"kind","point","name","here"} and type(op["name"]) is str and op["name"] in names and type(op["here"]) is bool)
        elif k=="label":
            require(set(op)=={"kind","point","name","here","branch"} and type(op["name"]) is str and (op["name"] in names or re.fullmatch(r"(?:[RL]B(?:10|[1-9])(?:\+[1-9])?)?",op["name"])) and type(op["here"]) is bool and (op["branch"] is None if op["here"] else type(op["branch"]) is int and op["branch"]>=0))
        elif k=="first":require(set(op)=={"kind","point","branch","suffix"} and type(op["branch"]) is int and op["branch"]>=0 and op["suffix"] in ("","a","b","c"))
        else:require(False)
    return s

class SessionStore:
    def __init__(self,folder):
        self.folder=folder
        self.path=folder/FILENAME
        self.data=json.loads((folder/"viewer_data.json").read_text(encoding="utf-8"))
        self.fingerprint=identity(folder)
    def load(self):
        if not self.path.exists():return {"saved":False}
        if self.path.is_symlink():raise ValueError("Archivo de sesión no válido.")
        with self.path.open("rb") as f:raw=f.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:raise ValueError("Archivo de sesión demasiado grande.")
        d=json.loads(raw)
        if type(d) is not dict or d.get("schema")!=1 or d.get("fingerprint")!=self.fingerprint or type(d.get("saved_at")) is not str:
            raise ValueError("La sesión pertenece a otro análisis o no es compatible.")
        return {"saved":True,"saved_at":d["saved_at"],"state":validate(d.get("state"),self.data)}
    def save(self,state):
        validate(state,self.data)
        # Do not replace an unrelated or damaged existing session.
        if self.path.exists() or self.path.is_symlink():self.load()
        saved_at=datetime.now(timezone.utc).isoformat()
        raw=json.dumps({"schema":1,"fingerprint":self.fingerprint,"saved_at":saved_at,"state":state},ensure_ascii=False,allow_nan=False).encode()
        if len(raw)>MAX_BYTES:raise ValueError("La sesión es demasiado grande.")
        fd,tmp=tempfile.mkstemp(prefix=".sesion-",dir=self.folder)
        try:
            with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
            os.replace(tmp,self.path)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
        return {"saved":True,"saved_at":saved_at}
