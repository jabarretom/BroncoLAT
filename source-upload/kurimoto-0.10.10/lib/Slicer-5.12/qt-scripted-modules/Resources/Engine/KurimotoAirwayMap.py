"""Static overview of the connected lumen. No navigation or segmentation changes."""
import base64
import json
from pathlib import Path
import shutil
import numpy as np


def write_overview(output, mask, affine, origin):
    """Export exact occupied voxel centres relative to the compact mask.
    The browser renders these locally using the BV orthographic projection.
    """
    output = Path(output)
    local_affine = np.asarray(affine, dtype=float).copy()
    local_affine[:3, 3] += local_affine[:3, :3] @ np.asarray(origin)[::-1]
    if max(mask.shape) > 65536:
        raise ValueError("Dimensiones de mapa fuera del intervalo representable.")
    # One allocation of six bytes per foreground voxel, not a dense CT copy.
    count = int(np.count_nonzero(mask))
    if not count:
        raise ValueError("Máscara sin luz conectada.")
    coords = np.empty((count, 3), dtype="<u2")
    offset = 0
    for k, plane in enumerate(mask):
        j, i = np.nonzero(plane)
        end = offset + len(i)
        coords[offset:end, 0] = i
        coords[offset:end, 1] = j
        coords[offset:end, 2] = k
        offset = end
    del j, i
    payload = dict(shape_kji=list(mask.shape), affine=local_affine.tolist(),
                   count=count, ijk_le16=base64.b64encode(coords).decode("ascii"))
    # A script instead of fetch so file:// works without a server or network.
    (output / "airway_map_data.js").write_text(
        "window.KurimotoAirwayMapData="+json.dumps(payload,separators=(",",":"))+";\n",encoding="utf-8")
    shutil.copyfile(Path(__file__).with_name("KurimotoAirwayMap.js"), output/"airway_map.js")
    shutil.copyfile(Path(__file__).with_name("KurimotoRoutePick.js"), output/"KurimotoRoutePick.js")
