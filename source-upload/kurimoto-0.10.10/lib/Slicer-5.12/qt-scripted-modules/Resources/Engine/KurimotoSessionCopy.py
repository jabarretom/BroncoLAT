"""Optional Ubuntu folder export, independent of MRML, inference and viewer lifecycle."""
import json
import base64
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

from KurimotoSession import SessionStore, validate, identity

REQUIRED = {"navegacion.html", "viewer_data.json", "airway_map_data.js"}
FILES = REQUIRED | {
    "airway_map.js", "KurimotoRoutePick.js", "lobar_data.js",
    "KurimotoLobarLogic.js", "KurimotoLobarCanvas.js", "KurimotoLobarUI.js",
    "mapas.html", "revision_anatomica.html",
}
IMAGE_DIRS = {"frames", "guided", "frame_maps", "frame_maps_guided", "maps"}

def copy_session(folder, destination, state):
    """Create a new self-contained viewer folder with the current snapshot."""
    folder = Path(folder).resolve()
    parent = Path(destination).resolve(strict=True)
    if not parent.is_dir() or parent == folder or folder in parent.parents:
        raise ValueError("Seleccione una carpeta distinta de la carpeta virtual.")
    source = SessionStore(folder)
    validate(state, source.data)
    if not all((folder / name).is_file() for name in REQUIRED):
        raise ValueError("Visor incompleto.")
    result = Path(tempfile.mkdtemp(prefix="Kurimoto_"+datetime.now().strftime("%Y%m%d_%H%M%S")+"_", dir=parent))
    try:
        virtual = result / "virtual"
        virtual.mkdir(mode=0o700)
        def put(src, dest):
            if src.is_symlink() or not src.is_file():
                raise ValueError("Archivo del visor no válido.")
            shutil.copyfile(src, dest)
        for name in sorted(FILES):
            src = folder / name
            if src.exists() or src.is_symlink():
                put(src, virtual / name)
        for name in sorted(IMAGE_DIRS):
            src = folder / name
            if not src.exists():
                continue
            if src.is_symlink() or not src.is_dir():
                raise ValueError("Carpeta del visor no válida.")
            dest = virtual / name
            dest.mkdir(mode=0o700)
            for item in sorted(src.iterdir()):
                if re.fullmatch(r"[A-Za-z0-9_-]+\.(?:png|jpg)",item.name):
                    put(item, dest / item.name)
        if identity(virtual) != source.fingerprint:
            raise ValueError("La geometría de la copia no coincide.")
        SessionStore(virtual).save(state)
        # Written last: existing 0.10.5 reopen logic only recognizes completed viewers.
        (result / "pipeline.json").write_text(json.dumps({
            "status": "completed", "virtual_status": "completed",
            "session_copy": True
        }), encoding="utf-8")
        return result
    except BaseException:
        shutil.rmtree(result, ignore_errors=True)
        raise

def choose_folder():
    """Open a host-native directory picker, without changing Slicer's Qt state."""
    if os.name=="nt":
        executable=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
        if not executable.is_file():raise OSError("PowerShell de Windows no disponible.")
        script='''
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$dialog = New-Object System.Windows.Forms.FolderBrowserDialog
$dialog.Description = 'Guardar copia de navegación Kurimoto'
$dialog.ShowNewFolderButton = $true
$dialog.SelectedPath = [Environment]::GetFolderPath('MyDocuments')
try {
  if ($dialog.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
    [Console]::WriteLine($dialog.SelectedPath)
    exit 0
  }
  exit 3
} finally { $dialog.Dispose() }
'''
        command=base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        try:
            proc=subprocess.run([str(executable),"-NoLogo","-NoProfile","-NonInteractive","-STA","-EncodedCommand",command],capture_output=True,encoding="utf-8",errors="replace",timeout=180,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        except subprocess.TimeoutExpired:return None
        if proc.returncode==3:return None
        if proc.returncode!=0:raise OSError("No se pudo abrir el selector de carpetas de Windows.")
        path=proc.stdout.strip()
        if not path:raise OSError("El selector no devolvió una carpeta.")
        return Path(path)
    executable = Path("/usr/bin/zenity")
    if not executable.is_file():
        raise OSError("Selector de carpetas Zenity no disponible.")
    # The PythonSlicer launcher injects its own libraries; Zenity uses system GTK.
    env = dict(os.environ)
    for key in ("LD_LIBRARY_PATH", "LD_PRELOAD", "PYTHONHOME", "PYTHONPATH",
                "QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH", "GI_TYPELIB_PATH",
                "GTK_PATH", "GIO_MODULE_DIR"):
        env.pop(key, None)
    try:
        proc = subprocess.run([str(executable), "--file-selection", "--directory",
                               "--title=Guardar copia de navegación Kurimoto",
                               "--filename="+str(Path.home())+"/"],
                              env=env, capture_output=True, text=True, timeout=180)
    except subprocess.TimeoutExpired:
        return None
    if proc.returncode == 1 and not proc.stderr.strip():
        return None
    if proc.returncode != 0:
        # A canceled GTK dialog may emit harmless warnings.
        if proc.returncode == 1 and not any(x in proc.stderr.lower() for x in ("cannot open display","failed to open display","not found","error while loading")):
            return None
        raise OSError("No se pudo abrir el selector de carpetas.")
    return Path(proc.stdout.rstrip("\n")) if proc.stdout.strip() else None

def choose_and_copy(folder, state):
    data = SessionStore(folder).data
    validate(state, data)
    destination = choose_folder()
    if destination is None:
        return {"cancelled": True}
    result = copy_session(folder, destination, state)
    return {"cancelled": False, "folder": str(result)}
