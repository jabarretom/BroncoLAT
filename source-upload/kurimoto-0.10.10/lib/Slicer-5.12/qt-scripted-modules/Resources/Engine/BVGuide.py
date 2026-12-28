"""Read-only educational guide. Geometric proposals, never definitive anatomy."""
import numpy as np
from BVLobar import relative_direction

SUFFIXES=(("a","b","c"),("i","ii","iii"),("α","β","γ"),("x","y","z"))
# Explicit local engineering thresholds, not validated anatomical cutoffs.
MIN_ARM_MM=3.0
SAMPLE_MM=4.0
TIE_MM=1.5
ADJACENT_MM=2.0

def contains(lobar,root,node):
    return lobar.tin[root]<=lobar.tin[node]<lobar.tout[root]

def significant(lobar,node):
    return [j for j in lobar.children[node] if lobar.height[j]+lobar.dist[j]-lobar.dist[node]>=MIN_ARM_MM]

def sample(lobar,fork,child,length=SAMPLE_MM):
    """Follow the proximal arm for up to a fixed physical distance."""
    j=child
    while lobar.dist[j]-lobar.dist[fork]<length:
        a=significant(lobar,j)
        if len(a)!=1:break
        # Don't jump onto an unrelated shorter arm.
        j=a[0]
    return lobar.xyz[j]-lobar.xyz[fork]

def separated_order(vectors,side,tol=TIE_MM):
    """Lexicographic superior, posterior, ipsilateral lateral with ties.
    Ambiguous clusters or unresolved final ties cause abstention.
    """
    v=np.asarray(vectors,float)
    if len(v) not in (2,3) or v.shape!=(len(v),3) or not np.isfinite(v).all():return None
    keys=np.column_stack((-v[:,2],v[:,1],-side*v[:,0]))
    def sort_group(ids,axis):
        if len(ids)==1:return ids
        if axis==3:return None
        ids=sorted(ids,key=lambda j:keys[j,axis]);groups=[[ids[0]]]
        for j in ids[1:]:
            g=groups[-1]
            if keys[j,axis]-keys[g[0],axis]<=tol:g.append(j)
            elif keys[j,axis]-keys[g[-1],axis]<=tol:return None # chained tie
            else:groups.append([j])
        output=[]
        for g in groups:
            ordered=sort_group(g,axis+1)
            if ordered is None:return None
            output.extend(ordered)
        return output
    return sort_group(list(range(len(v))),0)

def next_fork(lobar,start,limit=25.):
    j=start
    while lobar.dist[j]-lobar.dist[start]<=limit:
        a=significant(lobar,j)
        if len(a)!=1:return j,a
        j=a[0]
    return j,[]

def rank_fork(lobar,j,arms,side):
    # Reject close consecutive forks: a clustered trifurcation or spur
    # cannot reliably be distinguished from two successive generations.
    if len(arms) not in (2,3):return None
    for k in arms:
        q,a=next_fork(lobar,k,ADJACENT_MM)
        if len(a)>1 and lobar.dist[q]-lobar.dist[j]<=ADJACENT_MM:return None
    v=[sample(lobar,j,k) for k in arms]
    if any(np.linalg.norm(x)<2. for x in v):return None
    order=separated_order(v,side)
    if order is None:return None
    return [(arms[i],relative_direction(v[i])) for i in order]

def first_rank(lobar,fork,arms,side):
    ranked=rank_fork(lobar,fork,arms,side)
    if ranked is not None:return ranked
    # A slightly longer proximal sample may resolve a tie in short voxel
    # steps, but never override adjacent/ambiguous branch topology.
    if len(arms) not in (2,3):return None
    for k in arms:
        q,a=next_fork(lobar,k,ADJACENT_MM)
        if len(a)>1 and lobar.dist[q]-lobar.dist[fork]<=ADJACENT_MM:return None
    v=[sample(lobar,fork,k,6.) for k in arms]
    if any(np.linalg.norm(x)<2. for x in v):return None
    order=separated_order(v,side)
    return None if order is None else [(arms[i],relative_direction(v[i])) for i in order]

def first_context(lobar,r,start,code,i):
    # Rooted first real bifurcation, independent of camera history.
    fork,arms=next_fork(lobar,start,60.)
    if len(arms) not in (2,3):return None
    reg=lobar.regions[r]
    saved=reg.get("subsegments",{}).get(start,{})
    manual=saved.get("labels",{}) if saved.get("segment")==code and saved.get("fork")==fork else {}
    ranked=first_rank(lobar,fork,arms,1 if code.startswith("RB") else -1)
    proposed={k:SUFFIXES[0][n] for n,(k,_) in enumerate(ranked or [])}
    used=set(manual.values())
    branches=[]
    for k in arms:
        suffix=manual.get(k,"")
        if not suffix and proposed.get(k) not in used:suffix=proposed.get(k,"")
        branches.append({"id":int(k),"suffix":suffix,"confirmed":k in manual,
            "direction":relative_direction(sample(lobar,fork,k,6.))})
    current=next((int(k) for k in arms if contains(lobar,k,i)),None)
    return {"segment":code,"anchor":int(start),"fork":int(fork),"current":current,
            "branches":branches,"can_edit":bool(reg["confirmed"] and reg["labels"].get(start,{}).get("confirmed"))}

def label_first(lobar,pos,anchor,fork,child,suffix):
    if lobar is None:raise ValueError("Mapa lobar no disponible.")
    r=lobar.region(pos);i=lobar.index(pos)
    if r is None or i is None:raise ValueError("Sin territorio lobar.")
    reg=lobar.regions[r]
    matches=[j for j in reg["branches"] if contains(lobar,j,i)]
    if not matches or max(matches,key=lobar.dist.get)!=anchor:
        raise ValueError("La cámara ya no está en el segmento seleccionado.")
    label=reg["labels"].get(anchor,{})
    code=label.get("name","")
    if not (code.startswith(("RB","LB")) and code[2:].replace("+","").isdigit()):
        raise ValueError("Confirme primero el segmento.")
    ctx=first_context(lobar,r,anchor,code,i)
    if ctx is None or ctx["fork"]!=fork or child not in [b["id"] for b in ctx["branches"]]:
        raise ValueError("La primera bifurcación cambió o no es identificable.")
    if not ctx["can_edit"]:raise ValueError("Confirme primero el territorio y el segmento en TC.")
    if suffix not in ("","a","b","c"):raise ValueError("Sufijo inválido.")
    saved=reg.get("subsegments",{}).get(anchor,{})
    labels=dict(saved.get("labels",{})) if saved.get("segment")==code and saved.get("fork")==fork else {}
    if suffix and any(k!=child and val==suffix for k,val in labels.items()):
        raise ValueError("Ese nombre ya está confirmado en otra rama; retire primero esa etiqueta.")
    if suffix:labels[child]=suffix
    else:labels.pop(child,None)
    reg.setdefault("subsegments",{})[anchor]={"segment":code,"fork":fork,"labels":labels}

def guide(lobar,pos,state):
    """No camera or label mutations. Called only for a displayed frame."""
    if not lobar or not state.get("active"):return {}
    r=state["id"];i=lobar.index(pos)
    if i is None or not contains(lobar,r,i):return {}
    reg=lobar.regions[r]
    # Use the anatomical branch that contains the current position, not
    # the selection in the UI menu or any previously visited branch.
    matches=[b for b in state["branches"] if contains(lobar,b["id"],i)]
    if not matches:return {"location":"entrance"}
    b=max(matches,key=lambda b:lobar.dist[b["id"]])
    code=b.get("name","")
    if not (code.startswith(("RB","LB")) and code[2:].replace("+","").isdigit()):
        return {"location":"division","branch_id":int(b["id"]),"division":code,"direction":b.get("direction",""),"confirmed":bool(b.get("confirmed"))}
    start=b["id"];side=1 if code.startswith("RB") else -1
    result={"location":"segment","branch_id":int(start),"segment":code,"segment_confirmed":bool(b["confirmed"]),"code":code,"levels":[],"next":[]}
    first=first_context(lobar,r,start,code,i)
    if first is not None:result["first"]=first
    # Reconstruct the actual path from the segment anchor, independently
    # of the trajectory history: map jumps, back and reset work naturally.
    reverse=[i];j=i
    while j!=start:
        j=lobar.parent[j];reverse.append(j)
    path=reverse[::-1]
    depth=0
    for j,k in zip(path,path[1:]):
        if len(lobar.children[j])==1:continue
        arms=significant(lobar,j)
        if k not in arms:
            result["uncertain"]="Rama corta o insuficientemente definida; no es posible continuar la nomenclatura."
            return result
        if len(arms)==1:continue
        if depth>=len(SUFFIXES):
            result["uncertain"]="División más distal que la convención implementada; no se amplía el código."
            return result
        if depth==0 and first is not None and first["fork"]==j:
            entry=next((b for b in first["branches"] if b["id"]==k),None)
            if not entry or not entry["suffix"]:
                result["uncertain"]="Primera subsegmentaria sin nombre fiable. Puede confirmarla manualmente en la TC."
                return result
            suffix=entry["suffix"];direction=entry["direction"];confirmed=entry["confirmed"]
        else:
            ranked=rank_fork(lobar,j,arms,side)
            if ranked is None:
                result["uncertain"]="Bifurcación próxima, múltiple o de orientación ambigua; no se asigna un sufijo."
                return result
            idx=next(n for n,(child,_) in enumerate(ranked) if child==k)
            suffix=SUFFIXES[depth][idx];direction=ranked[idx][1];confirmed=False
        result["code"]+=suffix
        result["levels"].append({"suffix":suffix,"direction":direction,"confirmed":confirmed})
        depth+=1
    if depth<len(SUFFIXES):
        j,arms=next_fork(lobar,i)
        if len(arms)>1:
            ranked=rank_fork(lobar,j,arms,side)
            if ranked is None:result["next_uncertain"]=True
            else:
                result["next"]=[{"code":result["code"]+SUFFIXES[depth][n],"direction":d}
                                for n,(_,d) in enumerate(ranked)]
    return result
