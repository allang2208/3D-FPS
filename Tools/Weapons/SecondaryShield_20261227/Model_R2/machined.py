"""Precision detailing in SD-01 local millimetres. Keep all receiver lands and stops.
Only separated R3 screw, bezel and center tag islands are replaced. The profile
inserts on BL's non-standard weapons retain their existing recessed hardware.
"""
import numpy as np
from math import sin,cos,pi,tau
from stations import xform
from detailing import octagon

def components(f,n):
    # Connected shells in the original index buffer. Never weld the bearing to trim.
    p=np.arange(n,dtype='i')
    a=f.ravel();b=f[:,[1,2,0]].ravel()
    while True:
        a0=p[a];b0=p[b]
        if np.array_equal(a0,b0):break
        np.minimum.at(p,np.maximum(a0,b0),np.minimum(a0,b0))
        p=p[p]
    return p[f[:,0]]

def hosts(k,g,R,t,fragment):
    points=(g['p']-t)@R
    if k.startswith(('SVD','SVCH','M24','PKM','M870','Super90')):
        # Original asymmetric BL-01 sideplates. The .61 offset is built into
        # the old contact geometry. Keep the flanks unequal and the bore positions.
        return g,[(s,10.63-.61*s,.64,-.055,14.155,2.72,True) for s in (-1,1)]
    short=k.startswith('S12K')
    x0,zc,pitch,r=(5.2,2.31,10.52,2.37) if short else (0.,1.82,14.12,2.96)
    faces=g['f']
    groups=components(faces,len(points))
    keep=np.ones(len(faces),bool)
    links=[]
    for s in (-1,1):
        items=[]
        for id in np.unique(groups):
            mask=groups==id
            p=points[np.unique(faces[mask])]
            mid=(p.min(0)+p.max(0))*.5
            extent=np.ptp(p,axis=0)
            if s*mid[1]<7.8 or extent[1]>.62 or abs(mid[2]-zc)>.42:continue
            if abs(mid[0]-x0)>pitch+.52:continue
            items.append((id,mid,extent))
        # The small S12K's chamfer nearly matches the diameter of the
        # underlying thrust seat. Its axial thickness is different.
        discs=[q for q in items if abs(q[2][0]-2*r)<.026 and abs(q[2][1]-.228)<.008]
        if len(discs)!=2:raise ValueError(('Missing seat datums',k,s,discs))
        discs.sort(key=lambda q:q[1][0])
        left,right=[q[1] for q in discs]
        # Original washer spans -.14 to +.088 from the outermost jaw plane.
        out=(left[1]+right[1])*.5*s+.026
        x0=(left[0]+right[0])*.5
        pitch=(right[0]-left[0])*.5
        to_remove=[q[0] for q in items if abs(s*q[1][1]-out)<.50]
        keep[np.isin(groups,to_remove)]=False
        links.append((s,out,x0,zc,pitch,r,False))
    return fragment(g,keep),links

class Tooling:
    # Sectioned loops, with an explicit material band for every chamfer and wall.
    def __init__(self,j):
        self.j=j
        self.v=[];self.f=[];self.uv=[]
    def loft(self,loops,bands,flip=False,loop=False):
        p=np.asarray(loops,dtype='d')
        count,n=p.shape[:2];start=len(self.v)
        self.v.extend(p.reshape(-1,3).tolist())
        ids=np.arange(count*n).reshape(count,n)
        ff=[];cols=[]
        for a in range(count if loop else count-1):
            b=(a+1)%count
            for i in range(n):
                k=(i+1)%n
                ff.extend([(ids[a,i],ids[a,k],ids[b,k]),(ids[a,i],ids[b,k],ids[b,i])])
                cols.extend([bands[a]]*2)
        if not loop:
            for end in [0,-1]:
                center=len(self.v)-start
                self.v.append(p[end].mean(0).tolist())
                for i in range(n):
                    a,b=ids[end,i],ids[end,(i+1)%n]
                    ff.append((center,b,a) if end==0 else (center,a,b))
                    cols.append(bands[0] if end==0 else bands[-1])
        tri=np.array(ff,dtype='i')
        if flip:tri=tri[:,::-1]
        v=np.array(self.v[start:]);face=v[tri]
        normal=np.cross(face[:,1]-face[:,0],face[:,2]-face[:,0])
        ax=np.abs(normal).argmax(axis=1)
        tc=(v-v.min(0))/np.maximum(.001,np.ptp(v,axis=0))
        idx=np.stack([(ax+1)%3,(ax+2)%3],axis=1)
        uv=np.take_along_axis(tc[tri],idx[:,None,:],axis=-1)
        # Orient long bands along the milling direction.
        sw=ax==1
        uv[sw]=uv[sw,:,::-1]
        uv[:,:,0]=.052+.896*uv[:,:,0]
        uv[:,:,1]=(np.array(cols)[:,None]+.063+.874*uv[:,:,1])/8
        self.uv.append(uv)
        self.f.extend((tri+start).tolist())
    def plate(self,x,z,w,h,cut,stages,bands,shear=0):
        pts=octagon(w,h,cut)
        rings=[[(x+a*k1+shear*b,self.side*(self.d+y),z+b*k2) for a,b in pts]
              for y,k1,k2 in stages]
        self.loft(rings,bands,self.side>0)
    def screw(self,x,z,r,bearing):
        lod=self.j
        n=[48,30,18,12][lod]
        angles=np.arange(n)*tau/n
        s=self.side
        def rings(rows,band,closed=True):
            data=[]
            for rad,depth,star in rows:
                rho=r*(rad+star*(np.cos(angles*6.)+.105*np.cos(angles*12.)))
                data.append(np.stack([x+rho*np.cos(angles),np.full(n,s*(self.d+depth)),z+rho*np.sin(angles)],axis=1))
            self.loft(data,band,s>0,closed)
        if bearing:
            # Existing six-lobed center stays exposed. Inset the precision washer
            # into the shoulders of the old thrust ring, outside the clamp throat.
            rings([(1.315,.556,0),(1.306,.684,0),(1.252,.770,0),(1.14,.770,0),
                   (1.103,.718,0),(1.103,.582,0)],[2,1,5,3,4,2])
            return
        if lod<=1:
            rings([(1.094,-.054,0),(1.094,.093,0),(1.014,.267,0),(.955,.273,0),
                   (.934,.226,0),(.858,.226,0),(.818,.310,0),(.764,.31,0),
                   (.726,.241,0),(.726,-.04,0)],[2,1,3,2,4,5,3,2,4,2])
            rings([(.731,-.029,0),(.72,.244,0),(.653,.404,0),(.540,.404,0),
                   (.51,.373,0),(.381,.373,.055),(.343,.299,.046),(.316,.043,.044)],
                  [4,1,5,1,5,3,4,4],False)
            # Single recessed timing stroke on the flat of the outside collar.
            if lod==0:
                self.plate(x,z+.98*r,.221,.386,.053,[(.201,1,1),(.281,.91,.92)],[6,6])
        else:
            rings([(1.057,-.05,0),(1.05,.123,0),(.932,.276,0),(.75,.276,0),
                   (.71,.195,0),(.63,.38,0),(.34,.38,.056),(.3,.086,.048)],
                  [2,1,3,4,1,5,4,4],False)

    def flank(self,s,out,mid,z,pitch,r,profile):
        self.side=s;self.d=out
        short=pitch<12
        for end in (-1,1):self.screw(mid+end*pitch,z,r,profile)
        span=pitch-r*1.13
        # Long structural ribs taper from the outer wall to the saddle neck.
        # Generated above the crest. Contact geometry is retained verbatim.
        h2=7.64
        width=(span-1.16)*2
        if profile:
            # Dovetailed upper carrier between existing jaw shoulders.
            self.d=9.88
            self.plate(.15,5.28,38.,2.30,.61,[(-.33,1,1),(.032,1,1),(.213,.974,.781)],[2,3,1])
            self.plate(.15,5.31,31.,1.23,.40,[(.20,1,1),(.254,.973,.876)],[4,2])
            if self.j<2:
                for a in (-1,1):
                    for q in range(4):
                        self.plate(.15+a*(8.85+1.46*q),5.31,.72,.91,.145,[(.225,1,1),(.319,.82,.74)],[1,5],a*.31)
            self.d=out+.245
        else:
            # Two independent, machined backs leave a shadow gap around the inset.
            self.plate(mid,z,span*2-.15,4.73,.97,[(-.058,1,1),(.166,.991,.987),(.306,.96,.851)],[2,1,5])
            self.d=out+.298
        face_z=z if not profile else z+.02
        half_h=1.45 if not profile else 1.30
        if self.j<=2:
            self.plate(mid,face_z,width,2*half_h,.72,[(-.041,1,1),(.088,.99,.955),(.139,.956,.837)],[4,3,2])
            self.plate(mid,face_z,width*.922,1.52*half_h,.47,[(.122,1,1),(.151,.99,.941)],[4,4])
        if self.j<2:
            for end in (-1,1):
                # A recessed brushed channel with aligned angled serrations.
                l=width*.205
                self.plate(mid+end*width*.274,face_z,l*1.41,1.20,.31,
                           [(.135,1,1),(.205,.96,.80)],[5,1],.35*end)
                for j in range(3):
                    self.plate(mid+end*(width*.211+j*width*.064),face_z,.38,.86,.103,
                               [(.185,1,1),(.263,.94,.91)],[2,5],end*.37)
            for j in range(3):
                self.plate(mid+(j-1)*.97,face_z,.544,1.37,.121,[(.10,1.,1.),(.239,.935,.93)],[5,6 if j==1 else 3],.36)
        self.d=out
        if profile:return
        # Reinforced webs along the sloped load path. The lower end is buried
        # a little way inside the outer skin; the upper end dies inside the shell.
        for end in (-1,1):
            k=mid+end*pitch
            width0=4.15 if short else 5.55
            top=k-(4.0 if short else 0.)
            def web(u0,u1,h,d,width,mat):
                rows=[]
                for zz,xc,dd,kx,ky in [(h,u0,out,1,.72),(5.74,(u0+u1)*.5 if short else u0,out,1,1),
                                       (6.20,u0*.32+u1*.68,out-.27,.91,.91),(h2,u1,d,.674,.78)]:
                    rows.append([(xc+a*kx,s*(dd+b*ky),zz) for a,b in octagon(width,1.34,.268)])
                self.loft(rows,[2,mat,1,mat],s<0)
            web(k,top,z+r*.89,8.53 if not short else 7.56,width0,1)
            if self.j<2:
                # Companion groove on the adjacent land, partially tucked under the shoulder.
                self.plate(k-end*(width0*.57+1.54),4.965,2.35,1.19,.277,
                           [(-.045,1,1),(.041,1,1),(.118,.83,.71)],[2,3,2],end*.37)
            if not short:
                ext=k+end*(r+1.75)
                self.plate(ext,z,1.66,4.92,.426,[(-.044,1,1),(.076,1,1),(.212,.779,.93)],[2,1,5],end*.07)
        if self.j<3:
            self.plate(mid,5.17,span*1.16,.55,.206,[(-.038,1,1),(.083,.971,.84)],[2,1])
            if self.j==0:self.plate(mid,5.17,span*.89,.24,.091,[(.067,1,1),(.135,.984,.84)],[4,5])
    def result(self):
        p=np.array(self.v);f=np.array(self.f,dtype='i')
        t=p[f];normal=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        norm=np.linalg.norm(normal,axis=1)
        valid=norm>1.e-9
        n=normal[valid]/norm[valid,None]
        return dict(p=p,f=f[valid],n=np.repeat(n[:,None],3,axis=1),uv=np.concatenate(self.uv)[valid])

def refine(key,cast,R,t,fragment,combine,corners):
    original,links=hosts(key,cast,R,t,fragment)
    levels=corners(original,R,t)
    for j,base in enumerate(levels):
        tooling=Tooling(j)
        for link in links:tooling.flank(*link)
        levels[j]=combine(base,xform(tooling.result(),R,t))
    return levels
