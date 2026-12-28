"""Private engine environment, deliberately never imported into Slicer's GUI."""
import os
import sys
import site
import re
from pathlib import Path

def engine_root():
    local = os.environ.get("LOCALAPPDATA")
    base = Path(local) if local else (Path.home() / "AppData" / "Local" if os.name == "nt" else Path.home() / ".local" / "share")
    return base / "KurimotoNavigator" / "motor-0.10.10"

def base_package_dir():
    return engine_root() / f"python{sys.version_info.major}{sys.version_info.minor}" / "site-packages"

def cuda_marker():
    return base_package_dir().parent / "cuda-active.txt"

def cuda_package_dir():
    try:
        name=cuda_marker().read_text(encoding="utf-8").strip()
        if re.fullmatch(r"cuda-[0-9a-f]{12}",name):
            path=base_package_dir().parent/name
            if (path/"torch"/"__init__.py").is_file():
                return path
    except OSError:
        pass
    return None

def package_dir():
    override=os.environ.get("KURIMOTO_ENGINE_SITE")
    return Path(override) if override else (cuda_package_dir() or base_package_dir())

def weights_dir():
    return engine_root() / "weights"

def activate():
    # Keep the original CPU site as fallback for unchanged dependencies.
    # A tested CUDA overlay (or a single explicit staging override) has priority.
    paths=list(dict.fromkeys([str(package_dir()),str(base_package_dir())]))
    for packages in reversed(paths):
        if Path(packages).is_dir():
            site.addsitedir(packages)
            while packages in sys.path:sys.path.remove(packages)
            sys.path.insert(0,packages)
    original=os.environ.get("PYTHONPATH","").split(os.pathsep)
    os.environ["PYTHONPATH"]=os.pathsep.join(paths+[p for p in original if p and p not in paths])
    os.environ["TOTALSEG_WEIGHTS_PATH"] = str(weights_dir())
    os.environ["TOTALSEG_HOME_DIR"] = str(engine_root() / "totalseg-config")
    os.environ["PYTHONNOUSERSITE"] = "1"
