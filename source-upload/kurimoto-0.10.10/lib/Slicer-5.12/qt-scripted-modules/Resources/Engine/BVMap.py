"""Orthographic anatomical overview of the same connected segmentation.
Only visualization is projected/splatted; navigation geometry is unchanged.
"""
import base64,io
import numpy as np
from scipy import ndimage as ndi
from PIL import Image

def anatomical_views():
    # Keep the original five projections exactly as in 0.5.0.
    yield from (
        ("frontal",[-1,0,0],[0,0,-1],[0,1,0]),
        ("lateral",[0,1,0],[0,0,-1],[1,0,0]),
        ("lateral_left",[0,-1,0],[0,0,-1],[-1,0,0]),
        ("superior",[1,0,0],[0,-1,0],[0,0,1]),
        ("inferior",[-1,0,0],[0,-1,0],[0,0,-1]),
        ("posterior",[1,0,0],[0,0,-1],[0,-1,0]),
    )
    # Azimuth: anterior -> right -> posterior -> left -> anterior.
    for angle in (30,60,120,150,210,240,300,330):
        c,s=np.cos(np.deg2rad(angle)),np.sin(np.deg2rad(angle))
        yield f"az_{angle}",[-c,s,0],[0,0,-1],[s,c,0]
    # Inclination measured from superior toward anterior, then inferior.
    # Frontal is 90 degrees. The exact original polar views remain unchanged.
    for angle in (30,60,120,150):
        c,s=np.cos(np.deg2rad(angle)),np.sin(np.deg2rad(angle))
        yield f"inc_{angle}",[-1,0,0],[0,c,-s],[0,s,c]


class Overview:
    def __init__(self,lumen,n=560,view_specs=None):
        self.n=n;self.views={};self.images={}
        # Conservative bounding box from the cropped volume, in patient RAS.
        self.affine=lumen.affine
        self.mask=lumen.mask
        k,j,i=lumen.mask.shape
        corners=np.array([[a,b,c] for a in (0,i-1) for b in (0,j-1) for c in (0,k-1)])
        world=corners@self.affine[:3,:3].T+self.affine[:3,3]
        # RAS: screen right, screen down, and direction toward the viewer.
        # The cross product of the first two axes points away from viewer.
        for name,x,y,depth in (anatomical_views() if view_specs is None else view_specs):
            axes=np.array([x,y,depth],float)
            p=world@axes.T
            center=(p.max(axis=0)+p.min(axis=0))/2
            span=max(float(np.ptp(p[:,0])),float(np.ptp(p[:,1])),1.)
            # Same physical scale along both displayed axes.
            scale=(n-64)/span
            self.views[name]=(axes,center,scale)
        depths={name:np.full((n,n),-np.inf,dtype=np.float32) for name in self.views}
        # Process planes separately to limit peak memory for large masks.
        for z in range(k):
            yy,xx=np.nonzero(lumen.mask[z])
            if not len(xx):continue
            coords=np.column_stack((xx,yy,np.full(len(xx),z)))
            ras=coords@self.affine[:3,:3].T+self.affine[:3,3]
            for name,(axes,center,scale) in self.views.items():
                p=ras@axes.T
                px=np.rint((p[:,0]-center[0])*scale+(n-1)/2).astype(int)
                py=np.rint((p[:,1]-center[1])*scale+(n-1)/2).astype(int)
                ok=(px>=0)&(px<n)&(py>=0)&(py<n)
                np.maximum.at(depths[name],(py[ok],px[ok]),p[ok,2])
        for name,depth in depths.items():
            axes,center,scale=self.views[name]
            # Project physical voxel footprints to the image, preventing tiny
            # raster holes. This is for overview display, not a mask operation.
            footprint=np.abs(axes[:2]@self.affine[:3,:3]).sum(axis=1)*scale/2
            rx,ry=np.maximum(1,np.ceil(footprint).astype(int))
            depth=ndi.maximum_filter(depth,size=(int(2*ry+1),int(2*rx+1)),mode="constant",cval=-np.inf)
            valid=np.isfinite(depth)
            img=np.broadcast_to(np.array([12.,20.,32.]),(n,n,3)).copy()
            if valid.any():
                dist=ndi.distance_transform_edt(valid)
                v=depth[valid];lo,hi=np.percentile(v,[5,95])
                shade=np.clip((v-lo)/max(hi-lo,1),0,1)
                edge=1-np.exp(-dist[valid]/3.0)
                intensity=.32+.39*edge+.27*shade
                img[valid]=np.array([91.,200.,209.])*intensity[:,None]+np.array([4,11,15])
            buf=io.BytesIO();Image.fromarray(np.uint8(np.clip(img,0,255))).save(buf,format="PNG")
            self.images[name]="data:image/png;base64,"+base64.b64encode(buf.getvalue()).decode("ascii")
    def rotated_x(self,base,angle):
        """Read-only projection around the patient's +RAS X axis (degrees)."""
        if base not in self.views or not isinstance(angle,int) or not -180<=angle<=180:
            raise ValueError("Orientación o ángulo X inválido.")
        if angle==0:
            axes,center,scale=self.views[base]
            image=self.images[base]
        else:
            from types import SimpleNamespace
            c,s=np.cos(np.deg2rad(angle)),np.sin(np.deg2rad(angle))
            rotation=np.array([[1.,0.,0.],[0.,c,-s],[0.,s,c]])
            axes=self.views[base][0]@rotation.T
            # Same rendering code as the fixed maps, one projection only.
            tmp=Overview(SimpleNamespace(mask=self.mask,affine=self.affine),
                         n=self.n,view_specs=[("x",*axes)])
            axes,center,scale=tmp.views["x"]
            image=tmp.images["x"]
        return {"image":image,"axes":axes.tolist(),"center":center.tolist(),
                "scale":float(scale),"n":self.n,"base":base,"angle":angle}

    def rotated_xy(self,base,angle,angle_y):
        """Angles relative to a fixed view, around patient RAS X then Y."""
        if (base not in self.views or not isinstance(angle,int) or not -180<=angle<=180
                or not isinstance(angle_y,int) or not -180<=angle_y<=180):
            raise ValueError("Orientación o ángulos X/Y inválidos.")
        if angle_y==0:
            return dict(self.rotated_x(base,angle),angle_y=0)
        from types import SimpleNamespace
        cx,sx=np.cos(np.deg2rad(angle)),np.sin(np.deg2rad(angle))
        cy,sy=np.cos(np.deg2rad(angle_y)),np.sin(np.deg2rad(angle_y))
        rx=np.array([[1.,0.,0.],[0.,cx,-sx],[0.,sx,cx]])
        ry=np.array([[cy,0.,sy],[0.,1.,0.],[-sy,0.,cy]])
        axes=self.views[base][0]@(ry@rx).T
        tmp=Overview(SimpleNamespace(mask=self.mask,affine=self.affine),
                     n=self.n,view_specs=[("xy",*axes)])
        axes,center,scale=tmp.views["xy"]
        return {"image":tmp.images["xy"],"axes":axes.tolist(),"center":center.tolist(),
                "scale":float(scale),"n":self.n,"base":base,"angle":angle,"angle_y":angle_y}

    def rotated_xyz(self,base,angle,angle_y,angle_z):
        """Angles relative to a fixed view, around patient RAS X, Y then Z."""
        if (base not in self.views or any(not isinstance(v,int) or not -180<=v<=180
                for v in (angle,angle_y,angle_z))):
            raise ValueError("Orientación o ángulos X/Y/Z inválidos.")
        if angle_z==0:
            return dict(self.rotated_xy(base,angle,angle_y),angle_z=0)
        from types import SimpleNamespace
        cx,sx=np.cos(np.deg2rad(angle)),np.sin(np.deg2rad(angle))
        cy,sy=np.cos(np.deg2rad(angle_y)),np.sin(np.deg2rad(angle_y))
        cz,sz=np.cos(np.deg2rad(angle_z)),np.sin(np.deg2rad(angle_z))
        rx=np.array([[1.,0.,0.],[0.,cx,-sx],[0.,sx,cx]])
        ry=np.array([[cy,0.,sy],[0.,1.,0.],[-sy,0.,cy]])
        rz=np.array([[cz,-sz,0.],[sz,cz,0.],[0.,0.,1.]])
        axes=self.views[base][0]@(rz@ry@rx).T
        tmp=Overview(SimpleNamespace(mask=self.mask,affine=self.affine),
                     n=self.n,view_specs=[("xyz",*axes)])
        axes,center,scale=tmp.views["xyz"]
        return {"image":tmp.images["xyz"],"axes":axes.tolist(),"center":center.tolist(),
                "scale":float(scale),"n":self.n,"base":base,"angle":angle,
                "angle_y":angle_y,"angle_z":angle_z}

    def pick(self,lumen,x,y,projection):
        """Invert the displayed orthographic projection inside the existing mask.
        A pixel with separate depth intervals is ambiguous; never guess a branch.
        """
        axes,center,scale=projection
        # Pixel-centre convention exactly matches point() and projectX().
        q=(np.array([x,y])-.5)*self.n/scale+center[:2]
        k,j,i=self.mask.shape
        corners=np.array([[a,b,c] for a in (0,i-1) for b in (0,j-1) for c in (0,k-1)])
        depth=(corners@self.affine[:3,:3].T+self.affine[:3,3])@axes[2]
        delta=min(.15,float(lumen.spacing.min())/4)
        # Include half-voxel boundary, but require true positive lumen clearance.
        pad=float(np.linalg.norm(self.affine[:3,:3],axis=0).sum())/2
        z=np.linspace(depth.max()+pad,depth.min()-pad,
                      max(2,int(np.ceil((np.ptp(depth)+2*pad)/delta))+1))
        points=np.column_stack((np.broadcast_to(q,(len(z),2)),z))@axes
        inv=np.linalg.inv(self.affine)
        ijk=points@inv[:3,:3].T+inv[:3,3]
        inside=ndi.map_coordinates(self.mask,ijk[:,::-1].T,order=0,
                                   mode="grid-constant",cval=0,prefilter=False)
        radius=lumen.radii(points)
        valid=inside&(radius>.05)
        hits=np.flatnonzero(valid)
        if not len(hits):
            return None,"Seleccione dentro de una luz visible del mapa."
        if np.any(np.diff(hits)>1):
            return None,"Hay luces superpuestas en profundidad. Gire el mapa y vuelva a seleccionar."
        # Maximal local clearance on the selected ray, ties toward the viewer.
        best=hits[int(np.argmax(radius[hits]))]
        return points[best],None

    def point(self,ras):
        result={}
        for name,(axes,center,scale) in self.views.items():
            p=np.asarray(ras,float)@axes.T
            xy=(p[:2]-center[:2])*scale+(self.n-1)/2
            # Pixel-centre coordinates aligned to the displayed raster.
            result[name]=[(float(v)+.5)/self.n for v in xy]
        return result
