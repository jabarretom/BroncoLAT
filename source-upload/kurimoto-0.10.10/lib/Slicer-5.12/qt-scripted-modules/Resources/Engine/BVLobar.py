"""Academic geometric candidate recognition, not a validated anatomical classifier."""
import itertools
from types import SimpleNamespace
import numpy as np
from scipy.spatial import cKDTree
from BVMap import Overview

LOBES={"LSD":["RB1","RB2","RB3"],"LM":["RB4","RB5"],"LID":["RB6","RB7","RB8","RB9","RB10"],
       "LSI":["LB1+2","LB1","LB2","LB3","LB4","LB5","CUL","LIN"],"LII":["LB6","LB7+8","LB7","LB8","LB9","LB10"],
       "BI":["LM","LID"],"CUL":["LB1+2","LB1","LB2","LB3"],"LIN":["LB4","LB5"]}
# Only these explicit parent-child relationships may override a confirmed parent.
CHILDREN={"BI":{"LM","LID"},"LSI":{"CUL","LIN"}}
TRUNK_COVERAGE={"CUL":{1,2,3},"LIN":{4,5},"LM":{4,5},"LID":{6,7,8,9,10}}

def segment_review(name,branches,labels):
    """Review completeness, not a diagnostic classifier of anatomical variants."""
    expected={"LSD":{1,2,3},"LM":{4,5},"LID":{6,7,8,9,10},
              "LSI":{1,2,3,4,5},"LII":{6,8,9,10},"BI":{4,5,6,7,8,9,10},"CUL":{1,2,3},"LIN":{4,5}}[name]
    # LB7 can share LB7+8 or be absent; a trunk count is not a segment count.
    covered=set()
    for branch in branches:
        label=labels.get(branch,{}).get("name","")
        if label in LOBES[name]:
            covered.update(TRUNK_COVERAGE[label] if label in TRUNK_COVERAGE else (int(k) for k in label[2:].split("+")))
    if not branches or not expected<=covered or any(not labels.get(j,{}).get("name") for j in branches):
        return {"review":True,"message":"Nomenclatura bronquial no concluyente o incompleta. Considere variante anatómica, tronco común o limitación de la segmentación; revise en TC y confirme manualmente."}
    return {"review":False,"message":"Nomenclatura correspondiente al territorio: confirme la identidad de cada división en TC."}

def relative_direction(delta):
    """Describes a geometric point relative to the lobar entrance, not identity."""
    delta=np.asarray(delta,float)
    m=float(np.max(np.abs(delta)))
    if m<1:return "cerca de la entrada"
    positive=("derecha","anterior","superior");negative=("izquierda","posterior","inferior")
    order=np.argsort(-np.abs(delta),kind="stable")
    return " / ".join((positive if delta[i]>0 else negative)[i] for i in order if abs(delta[i])>=.45*m)

class Lobar:
    def __init__(self,l):
        import networkx as nx
        from skimage.morphology import skeletonize
        self.l=l;self.regions={};self.cache={};self.manual={};self.error=""
        pts=np.argwhere(skeletonize(l.mask))
        if not 5<=len(pts)<=50000:raise ValueError("Eje insuficiente o demasiado complejo.")
        self.pts=pts
        self.xyz=pts[:,::-1]@l.affine[:3,:3].T+l.affine[:3,3]
        self.tree=cKDTree(self.xyz)
        root=int(self.tree.query(l.start)[1]);self.root=root
        if np.linalg.norm(self.xyz[root]-l.start)>max(3.,l.radius(l.start)+2):raise ValueError("Inicio sin eje cercano.")
        g=nx.Graph();g.add_nodes_from(range(len(pts)));ids={tuple(p):i for i,p in enumerate(pts)}
        offsets=[v for v in itertools.product((-1,0,1),repeat=3) if v>(0,0,0)]
        for i,p in enumerate(pts):
            for v in offsets:
                j=ids.get(tuple(p+v))
                if j is None:continue
                # Reject diagonal shortcuts not supported by face-connected lumen.
                axes=[a for a,x in enumerate(v) if x]
                for order in itertools.permutations(axes):
                    q=p.copy()
                    for a in order:
                        q[a]+=v[a]
                        if not l.mask[tuple(q)]:break
                    else:
                        g.add_edge(i,j,weight=float(np.linalg.norm(self.xyz[i]-self.xyz[j])));break
        pred,dist=nx.dijkstra_predecessor_and_distance(g,root,weight="weight")
        if len(dist)<.85*len(pts):raise ValueError("Eje desconectado; no se asignan territorios.")
        self.children={i:[] for i in dist};self.parent={}
        for i in dist:
            if i==root:continue
            p=min(pred[i]);self.parent[i]=p;self.children[p].append(i)
        self.height={i:0. for i in dist};self.count={i:1 for i in dist}
        self.sum={i:self.xyz[i].copy() for i in dist}
        for i in sorted(dist,key=dist.get,reverse=True):
            if i==root:continue
            p=self.parent[i];self.count[p]+=self.count[i];self.sum[p]+=self.sum[i]
            self.height[p]=max(self.height[p],self.height[i]+dist[i]-dist[p])
        self.dist=dist
        self.tin=np.full(len(pts),-1,int);self.tout=self.tin.copy()
        stack=[(root,False)];order=[]
        while stack:
            i,done=stack.pop()
            if done:self.tout[i]=len(order);continue
            self.tin[i]=len(order);order.append(i)
            stack.append((i,True));stack.extend((j,False) for j in reversed(self.children[i]))
        self.order=np.array(order)
        self.connected_tree=cKDTree(self.xyz[self.order])
        self.recognize()
        strict_count=len(self.regions)
        self.recognize_recovery()
        print("BV_LOBAR: territorios originales=%d; recuperados=%d; candidatos=%s" %
              (strict_count,len(self.regions)-strict_count,
               ",".join(sorted(reg["name"] for reg in self.regions.values())) or "ninguno"),flush=True)
        # Foreground voxel assignment (no creation of new airway).
        # Lazy: do not allocate unless a local map is requested.
        self.voxels=None;self.voxel_owner=None
    def arms(self,i,minlen=9.):
        return [j for j in self.children[i] if self.height[j]>=minlen]
    def split(self,i,minlen=9.,limit=100.):
        start=i
        while self.dist[i]-self.dist[start]<=limit:
            a=self.arms(i,minlen)
            if len(a)!=1:return i,a
            i=a[0]
        return i,[]
    def vector(self,i,j):return self.sum[j]/self.count[j]-self.xyz[i]
    def add(self,r,name,source="geométrica"):
        if r not in self.regions:
            self.regions[r]={"name":name,"source":source,"confirmed":source=="operador","labels":{}}
            self.suggest_labels(r)
    def carina_split(self,split,lateral,caudal):
        """Keep the original split; handle a root lying inside the trachea.

        Rooting a graph at an interior point can create a small cranial arm
        and a dominant caudal arm even without an anatomical bifurcation.
        Skip that root only under conservative evidence, and only if the
        next qualifying split has the same bilateral carina criteria.
        The graph, camera position and distal recognition are unchanged.
        """
        def bilateral(p,arms):
            if len(arms)!=2:return False
            v=[self.vector(p,j) for j in arms]
            return (max(x[0] for x in v)>lateral and min(x[0] for x in v)<-lateral
                    and all(x[2]<-caudal for x in v))
        c,a=split(self.root,15.,160.)
        if bilateral(c,a):return c,a
        if c!=self.root or len(a)!=2:return c,a
        small,large=sorted(a,key=lambda j:self.count[j])
        up=self.vector(c,small);down=self.vector(c,large)
        if not (self.count[small]<=.15*self.count[large]
                and self.height[small]<=.55*self.height[large]
                and up[2]>5 and down[2]<-15):
            return c,a
        remaining=160.-(self.dist[large]-self.dist[self.root])
        if remaining<=0:return c,a
        q,b=split(large,15.,remaining)
        if self.dist[q]-self.dist[self.root]<=160. and bilateral(q,b):
            print("BV_CARINA: bifurcación inicial craneocaudal omitida; candidato bilateral a %.1f mm" %
                  (self.dist[q]-self.dist[self.root]),flush=True)
            return q,b
        return c,a

    def recognize(self):
        # Conventional central topology only: opposite-sided carinal branches,
        # then cranial/caudal divergence. Missing or ambiguous branches abstain.
        c,a=self.carina_split(self.split,12.,4.)
        if len(a)!=2:return
        v=[self.vector(c,j) for j in a]
        if not (max(x[0] for x in v)>12 and min(x[0] for x in v)<-12 and all(x[2]<-4 for x in v)):return
        for side,j in zip([1 if x[0]>0 else -1 for x in v],a):
            p,b=self.split(j,12.,65.)
            if len(b)!=2:continue
            vs=[self.vector(p,k) for k in b]
            u=int(np.argmax([x[2] for x in vs]));d=1-u
            if not (vs[u][2]>3 and side*vs[u][0]>5 and vs[d][2]<-15 and vs[u][2]-vs[d][2]>25):continue
            self.add(b[u],"LSD" if side==1 else "LSI")
            if side==-1:
                self.add(b[d],"LII")
                self.recognize_left_divisions(b[u])
                continue
            q,e=self.split(b[d],10.,70.)
            if len(e)!=2:continue
            w=[self.vector(q,k) for k in e];m=int(np.argmax([x[1] for x in w]));n=1-m
            if w[m][1]>12 and w[n][2]<-15 and w[m][1]-w[n][1]>12 and w[m][2]-w[n][2]>12:
                self.add(e[m],"LM");self.add(e[n],"LID")
                # The existing recognition of BOTH lobes anchors the intermediate parent.
                self.add(b[d],"BI")
                self.set_division_proposals(b[d],[(e[m],"LM"),(e[n],"LID")])
    def recovery_split(self,start,minlen,limit):
        """Only skip small side spurs; never choose between comparable arms."""
        p=start
        while self.dist[p]-self.dist[start]<=limit:
            a=self.arms(p,minlen)
            if len(a)==1:
                p=a[0]
                continue
            if len(a)==3:
                ranked=sorted(a,key=lambda j:(self.count[j],self.height[j]),reverse=True)
                j,k,spur=ranked
                if (self.count[spur]<=.15*min(self.count[j],self.count[k])
                    and self.height[spur]<=.55*min(self.height[j],self.height[k])):
                    a=[j,k]
            return p,a
        return p,[]

    def recovery_add(self,r,name):
        """Fill missing territory only; never replace strict assignments."""
        if r in self.regions:
            return r if self.regions[r]["name"]==name else None
        for k,reg in self.regions.items():
            other=reg["name"]
            if other==name:return None
            if self.tin[k]<=self.tin[r]<self.tout[k]:
                if name not in CHILDREN.get(other,set()):return None
            elif self.tin[r]<=self.tin[k]<self.tout[r]:
                if other not in CHILDREN.get(name,set()):return None
        self.add(r,name,"geométrica (recuperación)")
        return r

    def recognize_recovery(self):
        # Same rooted topology and anatomical directions as the strict pass.
        # Slightly relaxed physical margins only; no new voxels or connections.
        # Thresholds are experimental engineering choices, not anatomical norms.
        c,a=self.carina_split(self.recovery_split,10.,3.)
        if len(a)!=2:return
        v=[self.vector(c,j) for j in a]
        if not (max(x[0] for x in v)>10 and min(x[0] for x in v)<-10
                and all(x[2]<-3 for x in v)):return
        for side,j in zip([1 if x[0]>0 else -1 for x in v],a):
            p,b=self.recovery_split(j,12.,65.)
            if len(b)!=2:continue
            vs=[self.vector(p,k) for k in b]
            u=int(np.argmax([x[2] for x in vs]));d=1-u
            if not (vs[u][2]>2 and side*vs[u][0]>4 and vs[d][2]<-12
                    and vs[u][2]-vs[d][2]>20):continue
            upper=self.recovery_add(b[u],"LSD" if side==1 else "LSI")
            if side==-1:
                self.recovery_add(b[d],"LII")
                if upper is not None:self.recover_left_divisions(upper)
                continue
            q,e=self.recovery_split(b[d],10.,70.)
            if len(e)!=2:continue
            w=[self.vector(q,k) for k in e];m=int(np.argmax([x[1] for x in w]));n=1-m
            if not (w[m][1]>10 and w[n][2]<-12 and w[m][1]-w[n][1]>10
                    and w[m][2]-w[n][2]>10):continue
            middle=self.recovery_add(e[m],"LM")
            lower=self.recovery_add(e[n],"LID")
            if middle is not None and lower is not None:
                new=b[d] not in self.regions
                bi=self.recovery_add(b[d],"BI")
                if bi is not None and new:self.set_division_proposals(bi,[(middle,"LM"),(lower,"LID")])

    def recover_left_divisions(self,r):
        p,a=self.recovery_split(r,8.,30.)
        if len(a)!=2:return
        v=[self.vector(p,j) for j in a]
        u=int(np.argmax([x[2] for x in v]));d=1-u
        if not (v[u][2]>4 and v[d][2]<-3 and v[u][2]-v[d][2]>12
                and v[d][1]-v[u][1]>4):return
        cul=self.recovery_add(a[u],"CUL")
        lin=self.recovery_add(a[d],"LIN")
        # No replacement of existing branch proposals, labels or confirmations.
        if (cul is not None and lin is not None
            and self.regions[r]["source"]=="geométrica (recuperación)"
            and not self.regions[r]["labels"]):
            self.set_division_proposals(r,[(cul,"CUL"),(lin,"LIN")])

    def set_division_proposals(self,r,pairs):
        reg=self.regions[r]
        reg["branches"]=[j for j,name in pairs]
        reg["labels"]={j:{"name":name,"confirmed":False} for j,name in pairs}
    def recognize_left_divisions(self,r):
        # A bifurcation alone is insufficient: require cranial culmen and
        # anterocaudal lingula with distinct directions. Otherwise abstain.
        p,a=self.split(r,8.,30.)
        if len(a)!=2:return
        v=[self.vector(p,j) for j in a]
        u=int(np.argmax([x[2] for x in v]));d=1-u
        if not (v[u][2]>5 and v[d][2]<-4 and v[u][2]-v[d][2]>15 and v[d][1]-v[u][1]>5):return
        self.add(a[u],"CUL");self.add(a[d],"LIN")
        self.set_division_proposals(r,[(a[u],"CUL"),(a[d],"LIN")])
    def branch_candidates(self,r):
        p,a=self.split(r,8.,30.)
        # Merge only immediately adjacent junctions, not distal subdivisions.
        out=[]
        for j in a:
            q,b=self.split(j,8.,6.)
            if len(b)>=2 and self.dist[q]-self.dist[p]<=7:out.extend(b)
            else:out.append(j)
        return p,out[:10]
    def suggest_labels(self,r):
        reg=self.regions[r];p,a=self.branch_candidates(r);reg["branches"]=a
        if reg["name"]=="LSD" and len(a)==3:
            v=np.array([self.vector(p,j) for j in a])
            norms=np.linalg.norm(v,axis=1);v=v/np.maximum(norms[:,None],1e-6)
            k1=int(np.argmax(v[:,2]));k2=int(np.argmin(v[:,1]));k3=int(np.argmax(v[:,1]))
            if len({k1,k2,k3})==3 and v[k1,2]>.65 and v[k2,1]<-.50 and v[k3,1]>.50 and v[k1,2]-max(v[k2,2],v[k3,2])>.18:
                reg["labels"]={a[k]:{"name":name,"confirmed":False} for k,name in ((k1,"RB1"),(k2,"RB2"),(k3,"RB3"))}
        elif reg["name"]=="LM" and len(a)==2:
            v=np.array([self.vector(p,j) for j in a]);u=int(np.argmax(v[:,0]));d=1-u
            if v[u,0]>7 and v[d,0]<-3 and v[u,0]-v[d,0]>12:
                reg["labels"]={a[u]:{"name":"RB4","confirmed":False},a[d]:{"name":"RB5","confirmed":False}}
    def index(self,pos):
        dd,k=self.connected_tree.query(pos);i=int(self.order[k])
        if dd>max(3.,self.l.radius(pos)+2):return None
        return i
    def region(self,pos):
        i=self.index(pos)
        if i is None:return None
        matches=[r for r in self.regions if self.tin[r]<=self.tin[i]<self.tout[r]]
        if not matches:return None
        best=max(matches,key=lambda r:(self.regions[r]["confirmed"],self.dist[r]))
        # A confirmed parent must not hide its anatomically compatible child.
        # All unrelated / conflicting regions keep the 0.5.14 precedence.
        while True:
            children=[r for r in matches
                      if self.tin[best]<self.tin[r]<self.tout[best]
                      and self.regions[r]["name"] in CHILDREN.get(self.regions[best]["name"],set())]
            if not children:return best
            best=max(children,key=lambda r:(self.regions[r]["confirmed"],self.dist[r]))
    def confirm(self,pos,name,here=False):
        if name not in LOBES:raise ValueError("Territorio bronquial inválido")
        i=self.index(pos)
        r=None if here else self.region(pos)
        if r is None and not here:raise ValueError("No hay lóbulo candidato; utilice Registrar aquí en la entrada lobar.")
        if r is None:r=i
        if r is None or r==self.root or self.height[r]<8:raise ValueError("Sitúese en la entrada lobar, antes de sus divisiones.")
        if here and self.dist[r]<10:raise ValueError("Punto demasiado próximo al inicio proximal.")
        old=self.regions.get(r)
        if old and old["name"]==name:
            old["confirmed"]=True;old["source"]="operador";return
        self.regions[r]={"name":name,"source":"operador","confirmed":True,"labels":{}}
        self.suggest_labels(r)
    def label(self,pos,branch,name):
        r=self.region(pos)
        if r is None:raise ValueError("Sin región lobar.")
        reg=self.regions[r]
        if branch not in reg["branches"]:raise ValueError("Rama inválida.")
        if name=="":reg["labels"].pop(branch,None);reg.get("subsegments",{}).pop(branch,None);return
        if name not in LOBES[reg["name"]]:raise ValueError("Nombre no permitido para ese lóbulo.")
        if not reg["confirmed"]:raise ValueError("Confirme primero el lóbulo.")
        if any(k!=branch and v["name"]==name for k,v in reg["labels"].items()):raise ValueError("Nombre asignado a otra rama.")
        self.confirm_division(r,branch,name)
        if reg["labels"].get(branch,{}).get("name")!=name:reg.get("subsegments",{}).pop(branch,None)
        reg["labels"][branch]={"name":name,"confirmed":True}
    def confirm_division(self,r,j,name):
        if name not in CHILDREN.get(self.regions[r]["name"],set()):return
        existing=self.regions.get(j)
        if existing is None:self.add(j,name,"operador")
        elif existing["name"]==name:
            existing["confirmed"]=True;existing["source"]="operador"
        else:
            raise ValueError("La división no coincide con el territorio reconocido; revise la TC y utilice Registrar aquí para corregirlo.")
    def label_here(self,pos,name):
        r=self.region(pos);i=self.index(pos)
        if r is None or i is None:raise ValueError("Sin región lobar.")
        reg=self.regions[r]
        if not reg["confirmed"]:raise ValueError("Confirme primero el lóbulo.")
        if name not in LOBES[reg["name"]]:raise ValueError("Seleccione un nombre segmentario.")
        if self.dist[i]-self.dist[r]<3:raise ValueError("Sitúese dentro del bronquio segmentario.")
        matches=[j for j in reg["branches"] if self.tin[j]<=self.tin[i]<self.tout[j]]
        j=max(matches,key=self.dist.get) if matches else i
        if any(k!=j and v["name"]==name for k,v in reg["labels"].items()):raise ValueError("Nombre asignado a otra rama; retire primero esa etiqueta.")
        self.confirm_division(r,j,name)
        if j not in reg["branches"]:reg["branches"].append(j)
        if reg["labels"].get(j,{}).get("name")!=name:reg.get("subsegments",{}).pop(j,None)
        reg["labels"][j]={"name":name,"confirmed":True}
    def map(self,r):
        if r in self.cache:return self.cache[r]
        if self.voxels is None:
            if self.l.mask.sum()>5_000_000:raise ValueError("Máscara demasiado extensa para el mapa lobar.")
            self.voxels=np.argwhere(self.l.mask)
            self.voxel_owner=np.empty(len(self.voxels),np.int32)
            for k in range(0,len(self.voxels),100000):
                q=self.voxels[k:k+100000];ras=q[:,::-1]@self.l.affine[:3,:3].T+self.l.affine[:3,3]
                self.voxel_owner[k:k+len(q)]=self.connected_tree.query(ras)[1]
        q=self.voxels[(self.voxel_owner>=self.tin[r])&(self.voxel_owner<self.tout[r])]
        if len(q)<8:raise ValueError("Territorio insuficiente.")
        lo=q.min(0);hi=q.max(0)+1
        mask=np.zeros(hi-lo,bool);mask[tuple((q-lo).T)]=True
        affine=self.l.affine.copy();affine[:3,3]=(affine@np.r_[lo[::-1],1])[:3]
        o=Overview(SimpleNamespace(mask=mask,affine=affine))
        if len(self.cache)>=5:self.cache.pop(next(iter(self.cache)))
        self.cache[r]=o
        return o
    def state(self,pos):
        r=self.region(pos)
        if r is None:return {"active":False,"message":"Sin territorio lobar reconocido en esta posición. Puede registrar la entrada lobar cuando llegue."}
        reg=self.regions[r];o=self.map(r);branches=[]
        for j in reg["branches"]:
            # label on proximal portion of each branch, not arbitrary distal centroid
            k=j
            while self.dist[k]-self.dist[j]<8 and len(self.arms(k,5.))==1:k=self.arms(k,5.)[0]
            label=reg["labels"].get(j,{})
            branches.append({"id":j,"position":o.point(self.xyz[k]),"ras":self.xyz[k].tolist(),"name":label.get("name",""),"confirmed":label.get("confirmed",False),"direction":relative_direction(self.xyz[k]-self.xyz[r])})
        return {"active":True,"id":r,"name":reg["name"],"confirmed":reg["confirmed"],"source":reg["source"],"point":o.point(pos),
                "branches":branches,"allowed":LOBES[reg["name"]],"images":o.images,
                "segment_review":segment_review(reg["name"],reg["branches"],reg["labels"])}
