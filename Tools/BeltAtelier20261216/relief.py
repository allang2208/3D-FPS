"""Decorative relief in native centimetres. The saved garment remains the rig and silhouette."""
import json, math, sys
from pathlib import Path
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from math import pi, sin, cos
R=Path('F:/FPSGAMEData/ArtProduction/BeltAtelier20261216')
jobs=json.loads((R/'sources.json').read_text())
Z=np.array([0.,0.,1.])
def unit(a):return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1.e-10)
def mid(p):return .5*(p.min(0)+p.max(0))
def data(stem,l):
    b=R/'Source'/stem/str(l)
    return (np.fromfile(b.with_suffix('.pos'),'<f4').reshape(-1,3),np.fromfile(b.with_suffix('.tri'),'<i4').reshape(-1,3),np.fromfile(b.with_suffix('.mat'),'<i4'))
def components(p,t,m,slot):
    faces=t[m==slot]
    sel,idx=np.unique(faces,return_inverse=True)
    xyz=p[sel];_,n=np.unique(np.round(xyz,4),axis=0,return_inverse=True)
    f=n.ravel()[idx].reshape(-1,3);v=f.ravel()
    g=csr_matrix((np.ones(len(v)),(v,np.roll(f,1,1).ravel())))
    _,q=connected_components(g,directed=False)
    gr=q[n.ravel()]
    return [sel[gr==c] for c in np.argsort(-np.bincount(gr)) if (gr==c).sum()>20]
def plane(pts,side=None):
    # Local normal points away from the waist. Fit against the thin dimension.
    axis=np.linalg.eigh(np.cov(pts[:,:2].T))[1][:,0]
    n=np.r_[axis,0.]
    if n@(mid(pts) if side is None else side)<0:n=-n
    u=np.cross(n,Z);basis=np.array([u,n,Z])
    loc=pts@basis.T
    c=mid(loc);c[1]=loc[:,1].max()
    return c@basis,u,n
def wear(p,t):
    # Weld split render seams ONLY for the curvature calculation. Never weld the garment.
    key=np.rint((p+200)*2000).astype('int64')
    _,ids,inv=np.unique((key[:,0]<<40)+(key[:,1]<<20)+key[:,2],return_index=True,return_inverse=True)
    f=inv.ravel()[t];q=p[ids]
    a,b,c=q[f[:,0]],q[f[:,1]],q[f[:,2]]
    fn=unit(np.cross(c-a,b-a))
    v=f.ravel();j=np.roll(f,-1,axis=1).ravel()
    def gather(idx,x):return np.bincount(idx,weights=x,minlength=len(q))
    vn=unit(np.stack([gather(v,np.repeat(x,3)) for x in fn.T],axis=1))
    de=q[j]-q[v];length=np.linalg.norm(de,axis=1)
    k=(unit(de)*(vn[j]-vn[v])).sum(1)
    scale=1./(.17+length)
    count=gather(v,scale)+gather(j,scale)
    signed=(gather(v,k*scale)+gather(j,k*scale))/np.maximum(.001,count)
    convex=np.clip((signed-.042)*1.65,0,.83)
    concave=np.clip(-signed*2.2,0,1)
    polish=convex*(.78+.16*np.sin(q[:,0]*4.2+q[:,2]*1.9)+.06*np.sin(q[:,1]*15.))
    return np.uint8(255*np.stack([1-.44*concave,polish],axis=1)[inv.ravel()]+.5)
class Detail:
    def __init__(self,p,t,m):
        self.p=p.astype(float);self.t=t;self.m=m
        self.parts=[]
    def comp(self,s):return components(self.p,self.t,self.m,s)
    def mount(self,verts):
        o,u,n=plane(self.p[verts])
        self.origin=o;self.u=u;self.n=n;self.anchor=int(verts[0])
    def at(self,x,z,h):return self.origin+self.u*x+Z*z+self.n*h
    def mesh(self,v,f,uv,guide,mat,flat=False):
        v=np.asarray(v);f=np.array(f,dtype=int);uv=np.asarray(uv)
        a,b,c=v[f].transpose(1,0,2)
        fn=unit(np.cross(c-a,b-a))
        back=(fn*guide).sum(1)<0
        f[back]=f[back,::-1];fn[back]*=-1
        if flat:
            v,uv=v[f.ravel()],uv[f.ravel()]
            f=np.arange(len(v)).reshape(-1,3);norms=np.repeat(fn,3,axis=0)
        else:
            norms=np.zeros_like(v);np.add.at(norms,f.ravel(),np.repeat(fn,3,axis=0));norms=unit(norms)
        self.parts.append((v,norms,uv,f,mat,self.anchor))
    def pipe(self,path,r,mat,closed=False,sides=7):
        path=np.array(path)
        if closed:path=np.vstack([path,path[0]])
        direction=np.gradient(path,axis=0)
        if closed:direction[0]=direction[-1]=path[1]-path[-2]
        tangent=unit(direction)
        ref=self.n if np.max(np.abs(tangent@self.n))<.96 else Z
        a=unit(np.cross(tangent,ref));b=np.cross(tangent,a)
        angles=np.linspace(0,2*pi,sides+1)
        rad=a[:,None,:]*np.cos(angles)[None,:,None]+b[:,None,:]*np.sin(angles)[None,:,None]
        v=path[:,None,:]+r*rad
        dist=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
        uv=np.stack(np.meshgrid(angles*r,dist),axis=2)/4
        i=(np.arange(len(path)-1)[:,None]*(sides+1)+np.arange(sides)).ravel()
        f=np.stack([np.stack([i,i+1,i+sides+2],1),np.stack([i,i+sides+2,i+sides+1],1)],1).reshape(-1,3)
        guide=rad.reshape(-1,3)[f].mean(1)
        self.mesh(v.reshape(-1,3),f,uv.reshape(-1,2),guide,mat)
        if not closed:
            for k in [0,-1]:
                faces=[[0,j,j+1] for j in range(1,sides-1)]
                self.mesh(v[k,:-1],faces,np.stack([np.cos(angles[:-1]),np.sin(angles[:-1])],axis=1)*r/4,tangent[k]*(1 if k else -1),mat)
    def line(self,points,h,r,mat,closed=False):
        self.pipe([self.at(x,z,h) for x,z in points],r,mat,closed)
    def plaque(self,outline,h,depth,mat,bevel=.09,peak=0,hub=None):
        # Closed, chamfered die with a separately faceted crown.
        p=np.array(outline,float);n=len(p);center=p.mean(0)
        if hub is not None:center=np.asarray(hub)
        scale=1.-min(.35,bevel/max(.01,np.min(np.ptp(p,axis=0))*.5))
        q=center+(p-center)*scale
        loops=[(p,h-depth*.4),(p,h+depth*.42),(q,h+depth)]
        v=np.array([[self.at(x,z,y) for x,z in ring] for ring,y in loops])
        for j in [0,1]:
            left=v[j];right=v[j+1]
            nxt=np.roll(left,-1,axis=0)
            outward=unit(np.cross(nxt-left,self.n))
            if np.mean((outward*(left-self.at(*center,h))).sum(1))<0:outward*=-1
            # A strip charts the perimeter without collapsing the side UVs.
            dist=np.r_[0,np.cumsum(np.linalg.norm(nxt-left,axis=1))]
            uv=np.array([[d/4,y/4] for y in [0,depth] for d in dist])
            strip=np.vstack((left,left[0],right,right[0]))
            f=[face for i in range(n) for face in [[i,i+1,i+n+2],[i,i+n+2,i+n+1]]]
            self.mesh(strip,f,uv,np.repeat(outward,2,axis=0),mat,True)
        for j in (0,2):
            ring,y=loops[j];f=[[n,i,(i+1)%n] for i in range(n)]
            self.mesh(np.vstack((v[j],self.at(*center,y+(peak if j else 0)))),f,np.vstack((ring,center))/4,self.n*(1 if j else -1),mat,True)
    def dot(self,x,z,r,h,mat,depth=.08,n=12,peak=.025):
        self.plaque([(x+r*cos(a),z+r*sin(a)) for a in np.arange(n)*2*pi/n],h,depth,mat,r*.27,peak)
    def rect(self,x,z,w,b,h,d,mat,r=.09):
        a=w/2;c=b/2;r=min(r,a*.7,c*.7)
        self.plaque([(x+j,z+k) for j,k in [(-a+r,-c),(a-r,-c),(a,-c+r),(a,c-r),(a-r,c),(-a+r,c),(-a,c-r),(-a,-c+r)]],h,d,mat,r*.62)
    def Tactical(self):
        p=self.p
        # Two independent clasp leaves. Low-profile, warm woven insignia on cold metal.
        for ids in self.comp(5):
            q=p[ids]
            if not 4.35<np.ptp(q[:,2])<4.55:continue
            self.mount(ids)
            self.rect(0,0,.95,2.76,-.012,.111,4,.16)
            for z in [-.82,-.43,-.04,.35,.74]:
                self.line([(-.30,z-.085),(.30,z+.085)],.109,.058,5)
            self.rect(0,1.10,.53,.15,.107,.027,10)
        # Pick paired sewn welts, not a bounding box around the waist.
        bands=[a for a in self.comp(2) if np.ptp(p[a,2])>7]
        for a in bands:
            c=mid(p[a])
            matches=[b for b in bands if a[0]!=b[0] and abs(mid(p[b])[2]-c[2])<.03]
            b=min(matches,key=lambda q:np.linalg.norm(mid(p[q])-c))
            if b[0]<a[0]:continue
            d=mid(p[b]);span=np.linalg.norm(c-d)
            self.mount(np.r_[a,b]);self.origin=(c+d)/2
            self.u=unit(d-c);self.n=np.cross(Z,self.u)
            if self.n@self.origin<0:self.n=-self.n;self.u=-self.u
            w=span*.79
            self.rect(0,0,w,1.52,-.115,.164,1,.14)
            self.rect(0,0,w-.12,1.36,.038,.061,0,.11)
            for z in [-.48,.48]:
                for x in np.linspace(-w*.38,w*.38,max(4,int(w/.25))):
                    self.line([(x-.069,z),(x+.069,z)],.10,.021,9)
            for x in [-.29,.08]:
                self.plaque([(x-.17,-.28),(x+.035,-.28),(x+.32,.28),(x+.115,.28)],.1,.036,10,.03)
            for x in [-1,1]:
                self.dot(x*span/2,-np.ptp(p[a,2])*.425,.145,.04,5,.064)
    def Melee(self):
        # Hot-stamped copper on blued plate. Each field follows its own facet.
        for ids in self.comp(5):
            q=self.p[ids];height=np.ptp(q[:,2])
            if 6.44<height<6.65:
                self.mount(ids)
                self.rect(0,0,5.47,6.33,-.055,.225,5,.52)
                self.origin+=self.n*.158
                for x in [-2.27,2.27]:
                    for z in [-2.70,2.70]:
                        self.dot(x,z,.215,0.,6,.075)
                        self.dot(x,z,.129,.079,9,.053,8)
                self.plaque([(0,-2.35),(1.53,-.40),(1.53,1.82),(0,2.4),(-1.53,1.82),(-1.53,-.4)],-.01,.105,3,.091)
                self.line([(0,-2.12),(1.36,-.33),(1.36,1.67),(0,2.18),(-1.36,1.67),(-1.36,-.33)],.10,.044,9,True)
                for z in [.55,-.24,-1.02]:
                    self.plaque([(-.96,z+.82),(0,z+.15),(.96,z+.82),(.86,z+.40),(0,z-.33),(-.86,z+.40)],.10,.083,9 if z!=-.24 else 6,.065,.032,(0,z-.068))
                for side in [-1,1]:
                    x=side*2.06
                    self.line([(x,1.74),(x,-1.38),(side*1.27,-2.33)],.024,.042,6)
                    self.dot(x,1.76,.137,.038,9,.065)
            elif 4.56<height<4.79 and abs(mid(q)[0])<4:
                self.mount(ids)
                # Dual fluted channels on each half; inset kept inside the sloping clasp.
                sign=np.sign(self.origin[0])
                for i in [-1,1]:
                    x=sign*(.68+.21*i)
                    self.line([(x,-1.7),(x-sign*.40,0),(x,1.7)],.008,.065,9 if i==1 else 6)
                for z in [-1.85,1.85]:self.dot(sign*.75,z,.142,.006,9)
    def Arcane(self):
        p=self.p
        for ids in self.comp(4):
            if abs(np.ptp(p[ids,2])-5.06)>.095:continue
            self.mount(ids)
            self.rect(0,0,4.94,5.64,-.06,.27,3,.24)
            self.rect(0,0,4.59,5.29,.20,.086,4,.19)
            self.origin+=self.n*.273
            self.line([(-1.94,-2.46),(1.94,-2.46),(2.12,-2.24),(2.12,2.24),(1.94,2.46),(-1.94,2.46),(-2.12,2.24),(-2.12,-2.24)],.038,.048,5,True)
            stars=np.array([(-1.45,.95),(-.52,.42),(.35,1.40),(1.28,.65),(.75,-.65),(-.85,-1.15)])*1.15
            self.line(stars,.04,.048,5)
            self.line(stars[[5,1]],.04,.048,5)
            for start in [.14,.64,1.14,1.64]:
                self.line([(1.79*cos(a),1.79*sin(a)) for a in np.linspace((start-.07)*pi,(start+.25)*pi,17)],.025,.034,5)
            for x,z in [(-1.45,.95),(-.52,.42),(.35,1.40),(1.28,.65),(.75,-.65),(-.85,-1.15)]:
                self.dot(x*1.15,z*1.15,.20,.05,5,.062,8)
                self.dot(x*1.15,z*1.15,.116,.12,8,.071,8)
            for z in [-2.12,2.12]:
                self.line([(-1.66,z),(-.65,z),(-.28,z*.936),(0,z),(.28,z*.936),(.65,z),(1.66,z)],.026,.039,5)
        ids=np.unique(self.t[self.m==8]);q=p[ids];ids=ids[(abs(q[:,0])<4)&(q[:,1]>5)]
        self.mount(ids)
        # Centre of the opaline enamel annulus is the reference for the gold astrolabe.
        for r,h in [(3.018,.241),(2.726,.241),(1.85,.085)]:
            self.line([(r*cos(a),r*sin(a)) for a in np.arange(88)*2*pi/88],h,.054,5,True)
        for i in range(8):
            a=i*pi/4
            def xy(r,w):return r*cos(a)-w*sin(a),r*sin(a)+w*cos(a)
            self.plaque([xy(1.48,0),xy(2.17,-.225),xy(2.56,0),xy(2.17,.225)],.302,.164,5,.068,.112)
            self.dot(*xy(2.17,0),.107,.564,8,.077,8)
        # A raised lapidary crown with radial, individually shaded facets.
        self.dot(0,0,.903,.725,7,.197,12,.289)
        self.dot(0,0,.206,1.164,8,.062,8,.086)
    def Quiver(self):
        ids=next(a for a in self.comp(0) if np.ptp(self.p[a,2])>42)
        q=self.p[ids];self.anchor=int(ids[0])
        lo=mid(q[q[:,2]<q[:,2].min()+.18]);hi=mid(q[q[:,2]>q[:,2].max()-.25])
        u=(lo-hi)/5.7;u[2]=0;u=unit(u)
        foot=q[q[:,2]<q[:,2].min()+.18]-lo
        n=unit(foot[np.argmax(foot@np.cross(u,Z))]);n[2]=0
        if n[0]>0:n=-n
        self.n=n;self.u=u
        def surf(a,t,h):
            def signed(x):return math.copysign(abs(x)**.84,x)
            return lo+(hi-lo)*t+u*((4.1+1.55*t+h)*signed(cos(a)))+n*((2.75+.45*t+h)*signed(sin(a)))+Z*(.1*sin(2*a)*t)
        # Paired raised leather cords frame a leaf spine. Fresnel comes from real half-round sections.
        for t,h,rad,slot in [(.015,.116,.082,3),(.087,.105,.082,3),(.165,.028,.087,1),(.866,.03,.103,1),(.906,.03,.078,3),(.969,.14,.091,3),(.998,.145,.073,3)]:
            self.n=Z
            self.pipe([surf(a,t,h) for a in np.arange(72)*2*pi/72],rad,slot,True)
        self.n=n
        for t in [.146,.849]:
            aa=np.linspace(.17,pi-.17,33)
            self.pipe([surf(a,t+.013*cos(16*a),.063) for a in aa],.061,3)
        for side in [-1,1]:
            for j in range(5):
                t=.405+j*.074
                for line in [0,1]:
                    a=np.linspace(0,1,15)
                    self.pipe([surf(pi/2+side*(.052+.56*x),t+.097*x+.021*(1-2*line)*sin(pi*x),.068) for x in a],.053,3 if not line else 1)
        self.origin=surf(pi/2,.755,.055)
        self.u=unit(u-n*(n@u))
        self.plaque([(0,-2.93),(1.64,-.43),(1.64,1.44),(0,2.5),(-1.64,1.44),(-1.64,-.43)],-.21,.35,5,.23)
        self.line([(0,-2.58),(1.42,-.35),(1.42,1.29),(0,2.18),(-1.42,1.29),(-1.42,-.35)],.144,.071,3,True)
        self.plaque([(0,-1.92),(.34,-.43),(1.14,.35),(.22,.57),(0,1.78),(-.22,.57),(-1.14,.35),(-.34,-.43)],.16,.119,3,.16,.115)
        self.dot(0,.17,.32,.36,4,.071)
        self.dot(0,.17,.18,.434,3,.068)
        for t in [.067,.881]:
            for a in np.linspace(.50,pi-.50,7):
                self.origin=surf(a,t,.12 if t<.1 else .055)
                self.n=unit(u*cos(a)+n*sin(a));self.u=np.cross(self.n,Z)
                self.dot(0,0,.126,0.,3,.08)
    def build(self,family):
        getattr(self,family)()
        return self.parts
def make(stem):
    row=jobs[stem];family=row['family']
    out=R/'Relief'/stem;out.mkdir(parents=True,exist_ok=True)
    for level in ([0] if row['body']=='pickup' else range(3)):
        p,t,m=data(stem,level)
        finish=wear(p,t)
        finish.tofile(out/(str(level)+'.gb'))
        if not level:
            parts=Detail(p,t,m).build(family)
            arrays=[];tris=[];offset=0
            for v,n,uv,f,mat,anchor in parts:
                arrays.append(np.column_stack([v,n,uv,np.full(len(v),anchor)]))
                tris.append(np.column_stack([f+offset,np.full(len(f),mat)]))
                offset+=len(v)
            a=np.vstack(arrays);f=np.vstack(tris)
            a.astype('<f4').tofile(out/'detail.vert');f.astype('<i4').tofile(out/'detail.tri')
            print(stem,len(p),len(f),flush=True)
if __name__=='__main__':
    for stem in sorted(sys.argv[1:] or jobs,key=lambda s:(not s.startswith('SM_'),s)):
        make(stem)
