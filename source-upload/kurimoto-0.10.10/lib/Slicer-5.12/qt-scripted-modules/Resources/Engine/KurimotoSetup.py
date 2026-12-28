"""Explicit private setup/check; never receives patient data."""
import argparse, hashlib, importlib, importlib.metadata, json, os, shutil, subprocess, sys, tempfile, uuid
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
import re
from KurimotoEnvironment import activate, engine_root, package_dir, weights_dir, base_package_dir, cuda_marker
activate()
DATASET="Dataset117_lung_airways_arteries_veins_282subj"
TRAINER="nnUNetTrainerSkeletonRecall__nnUNetPlans__3d_fullres"
CHECKSUM="46330f87669b4351d966f0d963c749035d462b3e16738aba3e543fc75a01e8bb"
REQUIREMENTS={"totalsegmentator":"TotalSegmentator==2.14.0","nnunetv2":"nnunetv2==2.8.1",
              "scipy":"scipy==1.17.1","skimage":"scikit-image==0.26.0","networkx":"networkx==3.7","PIL":"Pillow","SimpleITK":"SimpleITK"}

def weights_root():
    return weights_dir()

def model_dir(root=None):
    if root is None:
        failures=[]
        for candidate in (weights_root(),engine_root().parent/"motor-0.8.1"/"weights",
                          engine_root().parent.parent/"BroncoscopiaVirtual"/"motor-0.2.0"/"weights",
                          Path.home()/".totalsegmentator"/"nnunet"/"results"):
            try:return model_dir(candidate)
            except (OSError,ValueError,RuntimeError,KeyError) as exc:failures.append(str(exc))
        raise RuntimeError("Modelo Dataset117 no disponible: "+" | ".join(failures))
    p=Path(root)/DATASET/TRAINER
    for f in ("dataset.json","plans.json","fold_0/checkpoint_final.pth"):
        if not (p/f).is_file():raise FileNotFoundError(f"Falta el modelo oficial: {p/f}")
    if json.loads((p/"dataset.json").read_text(encoding="utf-8"))["labels"].get("lung_airways")!=1:
        raise RuntimeError("Etiquetas del modelo incompatibles")
    json.loads((p/"plans.json").read_text(encoding="utf-8"))
    with (p/"fold_0/checkpoint_final.pth").open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=CHECKSUM:
            raise RuntimeError("Checkpoint distinto al modelo probado. No se cargará.")
    return p

def child(*args, env=None, check=True):
    return subprocess.run([sys.executable,*map(str,args)],env=env,check=check)

def private_code(code):
    folder=str(Path(__file__).resolve().parent)
    return "import sys; sys.path.insert(0,"+repr(folder)+"); from KurimotoEnvironment import activate; activate(); "+code

# Only these official distribution hosts may supply planned wheels. TLS and
# pip's own compatibility checks remain enabled; no insecure host overrides.
OFFICIAL_HOSTS={"pypi.org","files.pythonhosted.org","download.pytorch.org","download-r2.pytorch.org"}
CPU_PAIR=("torch==2.9.0","torchvision==0.24.0")
CUDA_PAIR=("torch==2.9.0+cu128","torchvision==0.24.0+cu128")

def wheel_source(item):
    info=item["download_info"]
    url=info["url"]
    parts=urlsplit(url)
    if (parts.scheme!="https" or parts.hostname not in OFFICIAL_HOSTS or
        parts.username is not None or parts.password is not None or
        parts.port not in (None,443) or not parts.path.lower().endswith(".whl")):
        raise RuntimeError("Distribución ajena a los índices oficiales: "+item["metadata"]["name"])
    # pip's report can omit an index-provided digest. Prefer it when present;
    # when absent, download via official HTTPS and hash the downloaded wheel.
    archive=info.get("archive_info",{})
    digest=archive.get("hashes",{}).get("sha256")
    if not digest and archive.get("hash","").startswith("sha256="):
        digest=archive["hash"].split("=",1)[1]
    if digest and not re.fullmatch(r"[0-9a-fA-F]{64}",digest):
        raise RuntimeError("SHA-256 mal formado: "+item["metadata"]["name"])
    if digest:
        url=urlunsplit(parts._replace(fragment="sha256="+digest.lower()))
    else:
        print("KURIMOTO_AVISO: El índice no indicó SHA-256 para "+item["metadata"]["name"]+
              "; se descargará por HTTPS oficial y verificará su integridad local.",flush=True)
    return url

def pip_private(requirements, *, cpu=False, force=False, cuda=False, no_deps=False, target=None):
    """Resolve without changing Slicer; download wheels before private install."""
    if not requirements: return
    target=Path(target) if target is not None else package_dir()
    target.mkdir(parents=True,exist_ok=True)
    pip=["-c",private_code("import runpy; runpy.run_module(\"pip\",run_name=\"__main__\")"),"--isolated"]
    with tempfile.TemporaryDirectory(prefix="kurimoto-pip-") as temp:
        report=Path(temp)/"report.json"
        index="https://download.pytorch.org/whl/cu128" if cuda else ("https://download.pytorch.org/whl/cpu" if cpu else "https://pypi.org/simple")
        cmd=[*pip,"install","--dry-run","--report",str(report),
             "--index-url",index,"--only-binary=:all:","--disable-pip-version-check"]
        if force: cmd.append("--ignore-installed")
        if no_deps:cmd.append("--no-deps")
        child(*cmd,*requirements)
        items=json.loads(report.read_text(encoding="utf-8"))["install"]
        if not items:return
        # Validate every source before initiating any downloads.
        urls=[wheel_source(item) for item in items]
        wheelhouse=Path(temp)/"wheels"
        wheelhouse.mkdir()
        stage("Descargando distribuciones oficiales a una carpeta temporal")
        # --no-index and --no-deps prevent a second resolution or new sources.
        child(*pip,"download","--no-index","--no-deps","--only-binary=:all:",
              "--disable-pip-version-check","--dest",str(wheelhouse),*urls)
        wheels=sorted(wheelhouse.glob("*.whl"))
        if len(wheels)!=len(items):
            raise RuntimeError("La descarga de distribuciones quedó incompleta.")
        # Freeze the downloaded bytes for the local install. A supplied
        # upstream digest has already been checked by pip; a local digest
        # protects the offline copy, not an independent signature of origin.
        manifest=Path(temp)/"wheels.txt"
        lines=[]
        for wheel in wheels:
            with wheel.open("rb") as f:
                digest=hashlib.file_digest(f,"sha256").hexdigest()
            lines.append(wheel.as_uri()+"#sha256="+digest)
        manifest.write_text("\n".join(lines)+"\n",encoding="utf-8")
        stage("Instalando distribuciones verificadas en carpeta privada")
        child(*pip,"install","--no-index","--no-deps","--require-hashes","--upgrade",
              "--target",str(target),"--only-binary=:all:","--disable-pip-version-check",
              "-r",str(manifest))

def check_torch():
    """Test operations actually used in 3-D inference, not optional JIT APIs."""
    import numpy as np
    import torch, torchvision
    tensor=torch.from_numpy(np.ones((1,1,3,3,3),dtype=np.float32))
    kernel=torch.ones((1,1,2,2,2),dtype=torch.float32)
    with torch.no_grad():
        output=torch.nn.functional.conv3d(tensor,kernel)
    if tuple(output.shape)!=(1,1,2,2,2) or not np.allclose(output.numpy(),8.0):
        raise RuntimeError("PyTorch no supera la prueba de convolución tridimensional.")
    print("PyTorch funcional:",torch.__version__, "torchvision",torchvision.__version__,flush=True)

def nvidia_gpu():
    """Detect driver and GPU without touching the driver or installing anything."""
    candidates=[shutil.which("nvidia-smi")]
    if os.name=="nt":
        candidates.extend([str(Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"nvidia-smi.exe"),
            str(Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"NVIDIA Corporation"/"NVSMI"/"nvidia-smi.exe")])
    for exe in dict.fromkeys(p for p in candidates if p):
        try:
            res=subprocess.run([exe,"--query-gpu=name,driver_version","--format=csv,noheader"],
                capture_output=True,text=True,timeout=10,check=True,
                creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            for line in res.stdout.splitlines():
                name,driver=line.rsplit(",",1)
                if name.strip() and driver.strip():
                    return name.strip(),driver.strip()
        except (OSError,ValueError,subprocess.SubprocessError):
            continue
    return None

def check_cuda():
    """Test a real CUDA operation, including the Blackwell convolution kernel."""
    import torch
    import numpy as np
    if not torch.cuda.is_available():
        raise RuntimeError("PyTorch no dispone de CUDA en este motor (compilación: "+str(torch.version.cuda)+").")
    with torch.no_grad():
        tensor=torch.ones((1,1,3,3,3),dtype=torch.float32,device="cuda")
        kernel=torch.ones((1,1,2,2,2),dtype=torch.float32,device="cuda")
        output=torch.nn.functional.conv3d(tensor,kernel)
        torch.cuda.synchronize()
    if tuple(output.shape)!=(1,1,2,2,2) or not np.allclose(output.cpu().numpy(),8.0):
        raise RuntimeError("La prueba de convolución 3D CUDA no produjo el resultado esperado.")
    print("CUDA verificada:",torch.cuda.get_device_name(0),"runtime",torch.version.cuda,flush=True)

def check_dependencies():
    for mod in ("numpy","vtk","torch","torchvision",*REQUIREMENTS):
        importlib.import_module(mod)
    from totalsegmentator import nnunet
    from nnunetv2.inference.predict_from_raw_data import nnUNetPredictor, recursive_find_trainer_class_by_name
    from totalsegmentator.custom_trainers import nnUNetTrainerSkeletonRecall
    if recursive_find_trainer_class_by_name("nnUNetTrainerSkeletonRecall") is not nnUNetTrainerSkeletonRecall:
        raise RuntimeError("El entrenador oficial Dataset117 no se resuelve correctamente.")
    from skimage.morphology import skeletonize
    import numpy as np
    if not skeletonize(np.ones((3,3,3),dtype=bool)).any():
        raise RuntimeError("Esqueletización tridimensional no disponible.")
    from scipy.ndimage import label
    from PIL import Image
    if not hasattr(Image,"Resampling"): raise RuntimeError("Pillow incompatible")
    for package, expected in (("TotalSegmentator","2.14.0"),("nnunetv2","2.8.1"),("scipy","1.17.1"),("scikit-image","0.26.0"),("networkx","3.7")):
        actual=importlib.metadata.version(package)
        if actual!=expected:raise RuntimeError(f"{package}: versión {actual}; se requiere {expected}")
    import torch
    check_torch()
    try:
        check_cuda()
    except Exception as exc:
        print("KURIMOTO_AVISO: CUDA no verificada: "+str(exc),flush=True)
        gpu=nvidia_gpu()
        print("KURIMOTO_DISPOSITIVO:CPU"+(" | GPU NVIDIA detectada: "+gpu[0]+"; configure motor IA para activar CUDA." if gpu else ""),flush=True)
    else:
        print("KURIMOTO_DISPOSITIVO:CUDA",flush=True)
    for package in ("torch","torchvision","TotalSegmentator","nnunetv2","scikit-image"):
        print(package,importlib.metadata.version(package),flush=True)
    print("Dependencias comprobadas",flush=True)

def check():
    check_dependencies()
    print("Modelo verificado:",model_dir(),flush=True)
    print("KURIMOTO_MOTOR_LISTO",flush=True)

def stage(text):
    print("KURIMOTO_ETAPA:"+text,flush=True)

def prepare_dependencies():
    # Check in a fresh process; don't keep imported DLLs open during installs.
    if child(__file__,"--check-deps",check=False).returncode==0:return
    stage("Comprobando PyTorch y torchvision")
    if child(__file__,"--check-torch",check=False).returncode!=0:
        stage("Instalando pareja oficial PyTorch 2.9.0 / torchvision 0.24.0 CPU en carpeta privada")
        # Only a failed functional test triggers a private replacement.
        pip_private(CPU_PAIR,cpu=True,force=True)
        child(__file__,"--check-torch")
    activate()
    stage("Resolviendo dependencias del motor en carpeta privada")
    # Pin the actual selected torch pair so the general resolver cannot switch it.
    versions=subprocess.check_output([sys.executable,"-c",
        private_code("import torch, torchvision; print(torch.__version__); print(torchvision.__version__)")],
        text=True).strip().splitlines()
    if len(versions)<2:raise RuntimeError("No se pudo determinar PyTorch/torchvision")
    pip_private([*REQUIREMENTS.values(), "torch=="+versions[-2], "torchvision=="+versions[-1]])
    activate()
    child(__file__,"--check-deps")

def prepare_cuda():
    """An explicit setup action only. Never downgrade a working GPU engine."""
    if child(__file__,"--check-cuda",check=False).returncode==0:
        stage("CUDA ya funciona; se conservan las bibliotecas actuales")
        return
    gpu=nvidia_gpu()
    if gpu is None:
        print("KURIMOTO_AVISO: No se detectó GPU NVIDIA; se conserva CPU.",flush=True)
        return
    name,driver=gpu
    try:driver_major=int(driver.split(".")[0])
    except ValueError:driver_major=0
    if driver_major<570:
        print("KURIMOTO_AVISO: GPU detectada, controlador anterior a la serie 570; se conserva CPU. Actualice el controlador NVIDIA antes de activar CUDA 12.8.",flush=True)
        return
    stage("Activando CUDA 12.8 para "+name+" (descarga grande, espere)")
    # Use the working CPU engine for all unchanged scientific dependencies.
    # Only the matched GPU pair is installed in a new private overlay.
    # Do not overwrite the existing working CPU installation.
    staging=base_package_dir().parent/("cuda-"+uuid.uuid4().hex[:12])
    staging.mkdir(parents=True,exist_ok=False)
    marker=cuda_marker()
    published=False
    try:
        pip_private(CUDA_PAIR,cuda=True,force=True,no_deps=True,target=staging)
        if not (staging/"torch"/"__init__.py").is_file() or not (staging/"torchvision"/"__init__.py").is_file():
            raise RuntimeError("La descarga CUDA no contiene la pareja completa.")
        env=os.environ.copy()
        env["KURIMOTO_ENGINE_SITE"]=str(staging)
        child(__file__,"--check-torch",env=env)
        child(__file__,"--check-cuda",env=env)
        child(__file__,"--check-deps",env=env)
        child(__file__,"--check-model-load",env=env)
        pending=marker.with_name(marker.name+".tmp")
        pending.write_text(staging.name+"\n",encoding="utf-8")
        os.replace(pending,marker)
        published=True
        activate()
        stage("CUDA verificada; motor NVIDIA activado")
    except Exception as exc:
        raise RuntimeError("No se pudo activar CUDA. Se conservan las bibliotecas CPU previas. "+str(exc)) from exc
    finally:
        if not published:shutil.rmtree(staging,ignore_errors=True)

def prepare_model():
    try:
        found=model_dir()
        print("Reutilizando modelo oficial accesible:",found,flush=True)
        return
    except (OSError,ValueError,RuntimeError,KeyError) as exc:
        print(exc,flush=True)
    root=weights_root()
    root.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".kurimoto-",dir=root) as temp:
        staging=Path(temp)
        stage("Descargando Dataset117 oficial; no se envían datos clínicos")
        env=os.environ.copy();env["TOTALSEG_WEIGHTS_PATH"]=str(staging)
        child("-c",private_code("import os; os.environ[\"TOTALSEG_WEIGHTS_PATH\"]="+repr(str(staging))+"; from totalsegmentator.libs import download_pretrained_weights; download_pretrained_weights(117)"),env=env)
        model_dir(staging)
        if (root/DATASET).exists():
            backup=root/(DATASET+".anterior-"+uuid.uuid4().hex[:12])
            (root/DATASET).rename(backup)
        (staging/DATASET).rename(root/DATASET)

def check_model_load():
    """Exercise the identical predictor initialization, CPU only; no patient data."""
    os.environ.setdefault("nnUNet_compile","false")
    import torch
    from totalsegmentator import nnunet
    from nnunetv2.inference.predict_from_raw_data import nnUNetPredictor
    stage("Comprobando la carga del modelo bronquial oficial en CPU")
    torch.set_num_threads(4)
    predictor=nnUNetPredictor(tile_step_size=.65,use_gaussian=True,use_mirroring=False,
        perform_everything_on_device=False,device=torch.device("cpu"),verbose=False,allow_tqdm=True)
    predictor.initialize_from_trained_model_folder(str(model_dir()),use_folds=(0,))
    print("Modelo neuronal cargado correctamente",flush=True)

def install():
    if os.name=="nt":
        import ctypes
        if ctypes.windll.shell32.IsUserAnAdmin():
            raise RuntimeError("Cierre Slicer y ábralo sin administrador para configurar el motor privado.")
    engine_root().mkdir(parents=True,exist_ok=True)
    (engine_root()/"totalseg-config").mkdir(parents=True,exist_ok=True)
    print("Carpeta privada del motor:",engine_root(),flush=True)
    prepare_dependencies()
    prepare_model()
    try:
        prepare_cuda()
    except RuntimeError as exc:
        print("KURIMOTO_AVISO: "+str(exc),flush=True)
    child(__file__,"--check-model-load")
    child(__file__)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install",action="store_true")
    parser.add_argument("--check-deps",action="store_true")
    parser.add_argument("--check-torch",action="store_true")
    parser.add_argument("--check-cuda",action="store_true")
    parser.add_argument("--check-model-load",action="store_true")
    args=parser.parse_args()
    try:
        if args.install:install()
        elif args.check_deps:check_dependencies()
        elif args.check_torch:check_torch()
        elif args.check_cuda:check_cuda()
        elif args.check_model_load:check_model_load()
        else:check()
    except Exception as exc:
        print("KURIMOTO_ERROR:"+str(exc),flush=True)
        raise
