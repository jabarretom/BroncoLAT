"""Proximal mask connectivity from Broncoscopia Virtual 0.5.24."""
import numpy as np
from scipy import ndimage as ndi

def stage(text):print("KURIMOTO_ETAPA:"+text,flush=True)

def upper_candidate(ct,mask,spacing,seed):
    """Conservative, bounded connected-air extension from the marked proximal
    lumen to the uppermost AI component. No synthetic connections."""
    seed=np.asarray(seed,int);spacing=np.asarray(spacing,float)
    if np.any(seed<0) or np.any(seed>=ct.shape):raise ValueError("Inicio fuera de TC")
    if ct[tuple(seed)]>-500:raise ValueError("El inicio marcado no corresponde a aire de la luz")
    if mask[tuple(seed)]:
        return mask,"El punto está dentro de la máscara neuronal."
    # Select an anchor within the upper 8 mm of the AI mask, closest to the
    # proximal seed in physical space; require seed cranial to the anchor.
    ks=np.flatnonzero(mask.any(axis=(1,2)))
    if not len(ks):raise ValueError("La IA no identificó luz aérea")
    top=int(ks[-1]);low=max(0,top-int(np.ceil(8/spacing[0])))
    candidates=np.argwhere(mask[low:top+1]);candidates[:,0]+=low
    anchor=candidates[np.argmin(np.linalg.norm((candidates-seed)*spacing,axis=1))]
    delta=(seed-anchor)*spacing
    if delta[0]<-2 or delta[0]>120 or np.linalg.norm(delta[1:])>45:
        raise ValueError("Inicio no conectado con la entrada traqueal de la máscara. Revise o marque dentro de la tráquea.")
    # Bound the extension radially at 18 mm from the segment joining seed and
    # anchor. The corridor is only a search region, not a filled bridge.
    radius=18.
    lo=np.maximum(0,np.minimum(seed,anchor)-np.ceil(radius/spacing).astype(int))
    hi=np.minimum(ct.shape,np.maximum(seed,anchor)+np.ceil(radius/spacing).astype(int)+1)
    lo[0]=max(lo[0],anchor[0]-int(np.ceil(5/spacing[0])))
    hi[0]=min(hi[0],seed[0]+int(np.ceil(5/spacing[0]))+1)
    sl=tuple(slice(int(a),int(b)) for a,b in zip(lo,hi))
    shape=tuple(hi-lo)
    zz,yy,xx=np.ogrid[:shape[0],:shape[1],:shape[2]]
    coords=[(arr+lo[i]-anchor[i])*spacing[i] for i,arr in enumerate((zz,yy,xx))]
    den=max(float(np.dot(delta,delta)),1e-9)
    t=np.clip(sum(coords[i]*delta[i] for i in range(3))/den,0,1)
    dist2=sum((coords[i]-t*delta[i])**2 for i in range(3))
    region=(ct[sl]<=-500)&(dist2<=radius**2)
    label,_=ndi.label(region,structure=ndi.generate_binary_structure(3,1))
    component=int(label[tuple(seed-lo)])
    if not component:raise ValueError("No se detectó continuidad aérea desde el inicio")
    extension=label==component
    if not np.any(extension&mask[sl]):
        raise ValueError("No hay continuidad demostrada entre el inicio proximal y la máscara traqueal. No se crea puente.")
    if extension.sum()*float(np.prod(spacing))>180_000:
        raise ValueError("Extensión proximal excesiva; posible fuga. Revise máscara.")
    result=mask.copy();result[sl]|=extension
    return result,"Extensión proximal candidata por conectividad HU; revisar laringe, glotis, tráquea y posibles fugas."

def finalize_mask(ct,mask,spacing,seed_kji):
    """Retain AI output even when proximal connection cannot be demonstrated.
    Never create an artificial bridge or relocate the user's marker."""
    try:
        connected,warning=upper_candidate(ct,mask,spacing,seed_kji)
    except ValueError as exc:
        # The AI mask is valid as a candidate, not proof of anatomy.
        # The user must review it and explicitly mark a new point inside it.
        warning=("No se pudo conectar el inicio proximal: "+str(exc)
                 +". Se conserva la máscara IA. Marque un nuevo inicio dentro de la tráquea segmentada.")
        stage(warning)
        return mask.astype(np.uint8),warning,False
    labels,_=ndi.label(connected,structure=ndi.generate_binary_structure(3,1))
    c=int(labels[tuple(seed_kji)])
    if not c:raise ValueError("La máscara final no contiene el inicio.")
    return (labels==c).astype(np.uint8),warning,True

def compact_labels(mask, seed, target):
    """Lossless crop for the existing route and renderer, NOT inference ROI.
    Include both markers and a zero border where original dimensions permit.
    """
    # Axis projections avoid allocating an array of all foreground coordinates.
    lo=[];hi=[]
    for axis in range(3):
        inds=np.flatnonzero(mask.any(axis=tuple(i for i in range(3) if i!=axis)))
        if not len(inds):raise ValueError("Máscara vacía")
        lo.append(max(0,min(int(inds[0]),int(seed[axis]),int(target[axis]))-2))
        hi.append(min(mask.shape[axis],max(int(inds[-1]),int(seed[axis]),int(target[axis]))+3))
    bounds=np.column_stack((lo,hi)).ravel()
    sl=tuple(slice(a,b) for a,b in zip(lo,hi))
    return np.ascontiguousarray(mask[sl],dtype=np.uint8),bounds
