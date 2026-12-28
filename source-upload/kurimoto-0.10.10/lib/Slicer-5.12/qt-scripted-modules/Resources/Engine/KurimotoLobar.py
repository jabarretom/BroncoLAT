"""Local export of the BV 0.5.24 rooted lobar graph. Does not alter the route."""
import base64,json,shutil
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from scipy import ndimage as ndi
from BVLobar import Lobar,LOBES,CHILDREN,TRUNK_COVERAGE,relative_direction
from BVGuide import significant,rank_fork,first_rank,sample

def write_lobar(output,mask,affine,origin,sdf,seed_kji,path):
    out=Path(output)
    a=affine.copy();a[:3,3]+=a[:3,:3]@np.asarray(origin)[::-1]
    inv=np.linalg.inv(a)
    def radius(pos):
        q=(inv@np.r_[pos,1])[:3][::-1]
        return float(ndi.map_coordinates(sdf,q.reshape(3,1),order=1,mode="constant",cval=-1,prefilter=False)[0])
    seed_ras=(affine@np.r_[np.asarray(seed_kji)[::-1],1])[:3]
    l=Lobar(SimpleNamespace(mask=mask,affine=a,start=seed_ras,radius=radius))
    if int(mask.sum())>5_000_000:raise ValueError("Máscara demasiado extensa para el mapa lobar.")
    # Exact BV nearest-skeleton subtree ownership, same order as general map export.
    owners=np.empty(int(mask.sum()),dtype="<u4")
    offset=0
    for k,plane in enumerate(mask):
        j,i=np.nonzero(plane)
        ras=np.column_stack((i,j,np.full(len(i),k)))@a[:3,:3].T+a[:3,3]
        if len(ras):owners[offset:offset+len(ras)]=l.connected_tree.query(ras)[1]
        offset+=len(ras)
    nodes={}
    for i in l.dist:
        arms=significant(l,i)
        ranks={}
        if len(arms)>1:
            for side in (1,-1):
                ranks[str(side)]={"rank":rank_fork(l,i,arms,side),"first":first_rank(l,i,arms,side)}
            dirs={str(j):relative_direction(sample(l,i,j,6.)) for j in arms}
        else:dirs={}
        nodes[int(i)]=dict(x=l.xyz[i].tolist(),p=int(l.parent.get(i,-1)),kids=list(map(int,l.children[i])),
                           d=float(l.dist[i]),h=float(l.height[i]),n=int(l.count[i]),mean=(l.sum[i]/l.count[i]).tolist(),
                           tin=int(l.tin[i]),tout=int(l.tout[i]),sig=list(map(int,arms)),ranks=ranks,dirs=dirs)
    # graph node IDs are stable within this exported analysis.
    def native(v):
        if isinstance(v,np.generic):return v.item()
        raise TypeError(type(v).__name__)
    reg={int(k):dict(v,branches=list(map(int,v["branches"])),labels={int(j):lab for j,lab in v["labels"].items()}) for k,v in l.regions.items()}
    data=dict(root=int(l.root),nodes=nodes,regions=reg,allowed=LOBES,children={k:sorted(v) for k,v in CHILDREN.items()},
              coverage={k:sorted(v) for k,v in TRUNK_COVERAGE.items()},
              path_nodes=[l.index(p) for p in path],owners_le32=base64.b64encode(owners).decode("ascii"))
    (out/"lobar_data.js").write_text("window.KurimotoLobarData="+json.dumps(data,default=native,separators=(",",":"))+";\n",encoding="utf-8")
    for name in ("KurimotoLobarLogic.js","KurimotoLobarCanvas.js","KurimotoLobarUI.js"):
        shutil.copyfile(Path(__file__).with_name(name),out/name)
