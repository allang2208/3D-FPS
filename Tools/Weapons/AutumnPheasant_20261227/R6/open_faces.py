"""R6 • visible openings in the art mesh. Blind, shaded pockets in normalized prop space."""
from paths import *
import numpy as np, pickle, shapely, trimesh
from shapely.geometry import Polygon
from math import pi
parts=pickle.load((BASE/'R5/seated.pkl').open('rb'))
def group(p):return int(p['name'][:2])
def rect(p,i):
    q=p['uv'][p['chart']==i].reshape(-1,2)*4096
    return np.r_[q.min(0),q.max(0)]
def project(u,r):return r[:2]+u*(r[2:]-r[:2])
def flat(yz,box):return project((yz-yz.min(0))/np.ptp(yz,axis=0),box)
def tris(coords,rim,holes=()):
    ref={tuple(coords[j]):j for ids in (rim,*holes) for j in ids}
    poly=Polygon(coords[rim],[coords[ids] for ids in holes])
    if not poly.is_valid:raise ValueError('Invalid profile')
    return np.array([[ref[t] for t in tr.exterior.coords[:-1]] for tr in shapely.constrained_delaunay_triangles(poly).geoms])
BASECOAT=1;SILVER=2;CHARCOAL=3;WALL=7;DARK=8;BRUSH=6;EDGE=9;SEAM=10
Z=(48.17,67.87)
class Mesh:
    def __init__(self,source,wrap=False):
        self.source=source;self.v=[];self.f=[];self.uv=[];self.mt=[];self.ch=[]
        if wrap:
            self.v=list(source['v'][:-2])
            box=rect(source,0);target=box.copy()
            if group(source)==12:target[3]=2607
            select=source['chart']==0
            for ids,xy in zip(source['f'][select],source['uv'][select]):
                self.face(ids,project((xy*4096-box[:2])/(box[2:]-box[:2]),target),source['mat'],0)
    def ring(self,x,r,z,a):
        indices=list(range(len(self.v),len(self.v)+len(a)))
        self.v.extend(np.stack([np.full(len(a),x),r*np.cos(a),z+r*np.sin(a)],1))
        return indices
    def face(self,ids,uv,mat,ch):
        self.f.append(ids);self.uv.append(uv);self.mt.append(mat);self.ch.append(ch)
    def quad(self,ids,tex,mat,ch):
        for pick in ([0,1,2],[0,2,3]):self.face([ids[i] for i in pick],[tex[i] for i in pick],mat,ch)
    def end(self,rim,ch,holes=()):
        yz=np.array(self.v)[:,1:]
        mp=project((yz-yz[rim].min(0))/np.ptp(yz[rim],axis=0),rect(self.source,ch))
        for t in tris(yz,rim,holes):self.face(t,mp[t],self.source['mat'],ch)
    def close(self):
        f=np.asarray(self.f,dtype=int);uv=np.array(self.uv)/4096
        mesh=trimesh.Trimesh(np.asarray(self.v),f.copy(),process=False)
        mesh.fix_normals(multibody=True)
        flip=(mesh.faces!=f).any(axis=1)
        uv[flip]=uv[flip,::-1]
        assert mesh.is_watertight and mesh.is_winding_consistent and np.all(mesh.area_faces>1.e-10),self.source['name']
        return dict(name=self.source['name'],bone=self.source['bone'],sheet=1,v=np.array(self.v),f=np.asarray(mesh.faces).copy(),
                    uv=uv,finish=np.asarray(self.mt),chart=np.asarray(self.ch))
def carrier(level):
    p=Mesh(parts[37],True)
    p.end(list(range(32)),1)
    rim=list(range(len(p.v)-32,len(p.v)))
    holes=[];n=[72,48,28][level]
    a=np.arange(n)*2*pi/n
    for i,z in enumerate(Z):
        # Turn the face through the lip into a dark, continuous wall. Recessed back is out of the light.
        rows=[(608.60,9.49),(608.63,9.42),(608.81,9.29),(608.86,9.19),(608.86,9.10),
              (608.78,8.99),(608.56,8.85),(608.30,8.72),(607.96,8.66),(606.07,8.65),
              (605.88,8.67),(605.62,8.61),(604.60,8.58),(600.10,8.56),(593.8,8.45),
              (589.,8.21),(586.6,7.52),(585.2,6.66),(581.1,6.41),(574.,5.84),(568.,3.28)]
        fin=[CHARCOAL,BRUSH,EDGE,SILVER,BRUSH,CHARCOAL,BRUSH,EDGE,CHARCOAL,SEAM,
             CHARCOAL,WALL,WALL,WALL,WALL,WALL,DARK,DARK,DARK,DARK]
        strip=2618+i*199+np.array([0,4,10,14,20,26,33,42,48,69,73,78,86,108,131,146,155,164,173,180,185])
        prev=None
        for j,(x,r) in enumerate(rows):
            ring=p.ring(x,r,z,a)
            if prev is None:holes.append(ring)
            else:
                for k in range(n):
                    b=(k+1)%n;l=1301+879*k/n;h=1301+879*(k+1)/n
                    u,w=strip[j-1],strip[j]
                    p.quad([prev[k],prev[b],ring[b],ring[k]],[(l,u),(h,u),(h,w),(l,w)],fin[j-1],3+i)
            prev=ring
        end=len(p.v);p.v.append([565.,0.,z])
        box=rect(parts[57+4*i],2);mid=(box[2:]+box[:2])*.5
        cap=mid+np.stack([np.cos(a),np.sin(a)],1)*((box[2:]-box[:2])*.475)
        for k in range(n):
            b=(k+1)%n
            p.face([ring[k],ring[b],end],[cap[k],cap[b],mid],DARK,5+i)
    p.end(rim,2,holes)
    return p.close()
def housing():
    # The old fixed silver top showed through the lower socket during the animation.
    p=Mesh(parts[38],True)
    xyz=np.array(p.v)
    for i in range(5):
        grid=xyz[i*48:(i+1)*48]
        for k in range(7,18):
            y=abs(grid[k,1])
            profile=np.interp(y,[0,10.8,12.85,14.25,15.3,16.15],[31.2,31.7,33.8,51.1,62.1,64.8])
            grid[k,2]=min(grid[k,2],profile+.17*max(0,2-i))
    p.v=list(xyz)
    p.end(list(range(48)),1)
    p.end(list(range(len(p.v)-48,len(p.v))),2)
    return p.close()
def arch(i,level):
    # Each side's independent ejection track carries an open crescent, never a solid cover.
    src=parts[52+i];p=Mesh(src);n=(42,26,14)[level]
    angles=np.linspace(-.59,.59,n+1)
    profile=np.array([[600.16,8.98],[600.16,9.55],[600.33,9.69],[607.88,9.69],[608.22,9.81],
       [608.69,10.14],[609.02,10.31],[609.36,10.31],[609.49,10.23],[609.56,10.06],
       [609.56,9.17],[609.53,9.06],[609.40,8.94],[609.23,8.88],[600.37,8.88]])
    b=len(profile)
    # A compact dark back with a dished bright face and eased silhouette at both ends.
    for a in angles:
        for k,(x,r) in enumerate(profile):
            u=abs(a)/.59
            t=np.clip((r-8.95)/.98,0,1)
            radius=r+t*(1.85+.56*u*u-.27*u**8)
            ang=a*(1.-t*.12)+i*pi
            cut=np.clip((x-607.9)/1.66,0,1)
            x=x-cut*(.20*u**4+.54*u**14)-.06*t
            p.v.append([x,radius*np.cos(ang),Z[i]+radius*np.sin(ang)])
    box=rect(parts[54+4*i],1)
    widths=np.linalg.norm(np.diff(np.vstack([profile,profile[0]]),axis=0),axis=1)
    along=np.r_[0,np.cumsum(np.sqrt(widths))];along/=along[-1]
    def q(j,k):return project(np.array([j/n,along[k]]),box)
    for j in range(n):
        for k in range(b):
            a=(k+1)%b
            row=[j*b+k,j*b+a,(j+1)*b+a,(j+1)*b+k]
            p.quad(row,[q(j,k),q(j,k+1),q(j+1,k+1),q(j+1,k)],EDGE if k in (7,8,11) else CHARCOAL if k in (1,2,13,14) else BRUSH,0)
    for j,ch in ((0,1),(n,2)):
        coords=flat(profile,rect(src,ch))
        for tri in tris(profile,list(range(b))):p.face(tri+j*b,coords[tri],CHARCOAL,ch)
    return p.close()
if __name__=='__main__':
    levels=[[carrier(l),housing(),arch(0,l),arch(1,l)] for l in range(3)]
    spans=[rect(p,j) for p in parts if group(p) in (12,13,21) for j in range(len(p['charts']))]
    with (WORK/'patch.pkl').open('wb') as stream:pickle.dump((levels,spans),stream,protocol=4)
    print([{p['name']:len(p['f']) for p in level} for level in levels])
