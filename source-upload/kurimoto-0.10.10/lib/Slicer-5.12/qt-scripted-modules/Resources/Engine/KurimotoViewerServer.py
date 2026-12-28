"""Serve the existing static research viewer on loopback, with isolated optional chat."""
import argparse
import json
import os
import re
import secrets
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

ASSETS = {"airway_map_data.js", "airway_map.js", "KurimotoRoutePick.js",
          "lobar_data.js", "KurimotoLobarLogic.js", "KurimotoLobarCanvas.js", "KurimotoLobarUI.js"}
DIRECTORIES = {"frames", "guided", "frame_maps", "frame_maps_guided", "maps"}
HERE = Path(__file__).resolve().parent

def build_page(folder):
    original = (folder/"navegacion.html").read_text(encoding="utf-8")
    # Preserve all original viewer scripts and controls. Chat is added only to this served copy.
    anchor = '</small></section><section class="panel"><details id="airwayPanel"'
    if original.count(anchor) != 1:
        raise ValueError("Versión de visor no compatible")
    original = original.replace(anchor, '</small>'+(HERE/"KurimotoSessionPanel.html").read_text(encoding="utf-8")+(HERE/"KurimotoChatPanel.html").read_text(encoding="utf-8")+'</section><section class="panel"><details id="airwayPanel"', 1)
    original = original.replace("</style>", '</style><link rel="stylesheet" href="KurimotoChat.css">', 1)
    original = original.replace("</html>", '<script src="KurimotoSessionUI.js"></script><script src="KurimotoChatUI.js"></script></html>', 1)
    # Optional presentation only; never prevent the approved 0.10.8 viewer from opening.
    try:
        seq_anchor='<div class="grid"><section class="panel"><h2>Vista endoluminal virtual</h2>'
        if original.count(seq_anchor)==1 and all((HERE/n).is_file() for n in ("KurimotoSequence.html","KurimotoSequence.js","KurimotoSequence.css")):
            panel=(HERE/"KurimotoSequence.html").read_text(encoding="utf-8")
            original=original.replace(seq_anchor,panel+seq_anchor,1)
            original=original.replace("</html>",'<script src="KurimotoSequence.js"></script></html>',1)
    except (OSError,UnicodeError):pass
    # Optional report panel; the approved viewer remains usable without it.
    try:
        report_anchor='<div class="grid"><section class="panel"><h2>Vista endoluminal virtual</h2>'
        if original.count(report_anchor)==1 and (HERE/"KurimotoReport.py").is_file():
            original=original.replace(report_anchor,(HERE/"KurimotoReportPanel.html").read_text(encoding="utf-8")+report_anchor,1)
    except (OSError,UnicodeError):pass
    return original.encode("utf-8")

def safe_anatomy(d):
    # No images, coordinates, free-text fields or raw viewer state accepted.
    if not isinstance(d, dict):
        return {}
    from KurimotoChat import LOBES, SEGMENTS, CODE
    l = d.get("lobar"); g = d.get("guide")
    if not isinstance(l, dict) or not isinstance(l.get("name"), str) or l["name"] not in LOBES or l.get("active") is not True:
        return {}
    out = {"lobar": {"active": True, "name": l["name"], "confirmed": l.get("confirmed") is True}, "guide": {}}
    if not isinstance(g, dict):
        return out
    if g.get("location") == "segment" and isinstance(g.get("segment"), str) and g["segment"] in SEGMENTS:
        out["guide"] = {"location": "segment", "segment": g["segment"], "segment_confirmed": g.get("segment_confirmed") is True}
        code = g.get("code")
        if isinstance(code, str) and len(code) <= 32 and CODE.fullmatch(code) and code.startswith(g["segment"]):
            out["guide"]["code"] = code
    elif g.get("location") == "division" and isinstance(g.get("division"), str) and g["division"] in LOBES:
        out["guide"] = {"location": "division", "division": g["division"]}
    return out

def make_server(folder, chat_factory=None):
    folder = Path(folder).resolve()
    page = build_page(folder)
    prefix = "/"+secrets.token_urlsafe(32)+"/"
    # Chat import failure cannot stop local navigation.
    chat = None
    import threading
    lock = threading.Lock()
    session_lock=threading.Lock()
    session=None
    if chat_factory is None:
        def chat_factory():
            from KurimotoChat import ChatSession
            return ChatSession()
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(10)
        def log_message(self, *args):
            pass
        def valid_host(self):
            return self.headers.get("Host") == "127.0.0.1:"+str(self.server.server_port)
        def send(self, code, body, mime, download=None):
            self.send_response(code)
            for k,v in {"Content-Type":mime,"Content-Length":str(len(body)), "Cache-Control":"no-store",
                        "Referrer-Policy":"no-referrer","X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY",
                        "Content-Security-Policy":"default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"}.items():
                self.send_header(k,v)
            if download: self.send_header("Content-Disposition", f'attachment; filename="{download}"')
            self.end_headers()
            try:self.wfile.write(body)
            except (BrokenPipeError,ConnectionResetError,TimeoutError):pass
        def reply(self, code, data):
            self.send(code,json.dumps(data,ensure_ascii=False,allow_nan=False).encode("utf-8"),"application/json; charset=utf-8")
        def do_GET(self):
            if not self.valid_host() or not self.path.startswith(prefix):
                return self.reply(403,{"error":"Acceso denegado"})
            rel = self.path[len(prefix):]
            if rel == "navegacion.html":
                return self.send(200,page,"text/html; charset=utf-8")
            if rel == "informe.pdf":
                try:
                    from KurimotoReport import generate_report
                    body=generate_report(folder)
                except Exception:
                    return self.reply(500,{"error":"No se pudo generar el informe académico. La navegación sigue disponible."})
                return self.send(200,body,"application/pdf","Kurimoto_Informe.pdf")
            if rel in ("KurimotoChatUI.js","KurimotoChat.css","KurimotoSessionUI.js","KurimotoSequence.js","KurimotoSequence.css"):
                path=HERE/rel;mime="text/javascript; charset=utf-8" if rel.endswith(".js") else "text/css; charset=utf-8"
            elif rel in ASSETS:
                if rel=="airway_map.js":path=HERE/"KurimotoAirwayMap.js"
                elif rel in ("KurimotoLobarCanvas.js","KurimotoLobarUI.js"):path=HERE/rel
                else:path=folder/rel
                mime="text/javascript; charset=utf-8"
            elif re.fullmatch(r"[a-z_]+/[A-Za-z0-9_-]+\.(?:png|jpg)",rel) and rel.split("/")[0] in DIRECTORIES:
                path=folder/rel;mime="image/jpeg" if rel.endswith(".jpg") else "image/png"
            else:return self.reply(404,{"error":"No encontrado"})
            try:
                if path.resolve().parent != path.parent.resolve() or (path.parent != HERE and not path.resolve().is_relative_to(folder)):
                    return self.reply(404,{"error":"No encontrado"})
                body=path.read_bytes()
            except OSError:return self.reply(404,{"error":"No encontrado"})
            return self.send(200,body,mime)
        def do_POST(self):
            nonlocal chat,session
            if not self.valid_host() or self.path not in (prefix+"chat",prefix+"session") or self.headers.get("Origin") != "http://127.0.0.1:"+str(self.server.server_port):
                return self.reply(403,{"error":"Acceso denegado"})
            try:
                n = int(self.headers.get("Content-Length","0"))
                is_session=self.path==prefix+"session"
                if not 1<=n<=(512*1024 if is_session else 16384) or self.headers.get("Content-Type")!="application/json":
                    raise ValueError()
                d=json.loads(self.rfile.read(n))
                if not isinstance(d,dict):raise ValueError()
                if is_session:
                    from KurimotoSession import SessionStore
                    with session_lock:
                        if session is None:session=SessionStore(folder)
                        try:
                            op=d.get("op")
                            if op=="save" and set(d)=={"op","state"}:result=session.save(d["state"])
                            elif op=="copy" and set(d)=={"op","state"}:
                                from KurimotoSessionCopy import choose_and_copy
                                try:result=choose_and_copy(folder,d["state"])
                                except OSError:
                                    return self.reply(400,{"error":"No se pudo abrir el selector de carpetas o escribir la copia. El guardado original sigue disponible."})
                            elif op in ("status","restore") and set(d)=={"op"}:
                                result=session.load()
                                if op=="status":result.pop("state",None)
                            else:raise ValueError("Operación de sesión inválida.")
                        except (ValueError,TypeError,KeyError,OverflowError):
                            return self.reply(400,{"error":"Sesión inválida, dañada o incompatible. No se sobrescribió el archivo."})
                        except OSError:
                            return self.reply(400,{"error":"No se pudo acceder al archivo local de sesión."})
                    return self.reply(200,result)
                from KurimotoChat import ChatError
                with lock:
                    if chat is None:chat=chat_factory()
                    current=chat
                anatomy=safe_anatomy(d.pop("anatomy",{})) if d.get("include_context") is True else {}
                try:result=current.handle(d,anatomy)
                except ChatError as exc:return self.reply(400,{"error":str(exc)})
                return self.reply(200,result)
            except Exception:
                return self.reply(400,{"error":"No se pudo procesar la solicitud local."})
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads=True
    server.timeout=1
    return server, f"http://127.0.0.1:{server.server_port}{prefix}navegacion.html"

class ParentMonitor:
    def __init__(self, pid):
        self.pid=pid
        self.handle=None
        if pid and os.name=="nt":
            import ctypes
            from ctypes import wintypes
            self.kernel=ctypes.WinDLL("kernel32",use_last_error=True)
            self.kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
            self.kernel.OpenProcess.restype=wintypes.HANDLE
            self.kernel.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]
            self.kernel.WaitForSingleObject.restype=wintypes.DWORD
            self.kernel.CloseHandle.argtypes=[wintypes.HANDLE]
            self.kernel.CloseHandle.restype=wintypes.BOOL
            self.handle=self.kernel.OpenProcess(0x00100000,False,pid)
            if not self.handle: raise OSError("No se pudo vigilar el proceso padre")
    def alive(self):
        if not self.pid:return True
        if self.handle is not None:
            return self.kernel.WaitForSingleObject(self.handle,0)==258
        try:os.kill(self.pid,0);return True
        except OSError:return False
    def close(self):
        if self.handle is not None:
            self.kernel.CloseHandle(self.handle)
            self.handle=None

def main():
    p=argparse.ArgumentParser();p.add_argument("folder",type=Path);p.add_argument("--parent",type=int,default=0);p.add_argument("--ready",type=Path);a=p.parse_args()
    monitor=ParentMonitor(a.parent)
    try:
        server,url=make_server(a.folder)
    except BaseException:
        monitor.close();raise
    try:
        if a.ready is not None:
            # Parent supplies a private temporary directory. Publish atomically.
            tmp=a.ready.with_suffix(".tmp")
            tmp.write_text(url,encoding="utf-8");os.replace(tmp,a.ready)
        else:
            print("KURIMOTO_VIEWER:"+url,flush=True)
        while monitor.alive():
            server.handle_request()
    finally:
        server.server_close();monitor.close()

if __name__=="__main__":main()
