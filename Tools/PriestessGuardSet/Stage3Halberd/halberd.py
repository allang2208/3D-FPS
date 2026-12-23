"""Fluted guard halberd in UE cm. Socket axis Z, broad edge +X, true front and rear bevels."""
from paths_pg import *
from math import pi
import gzip

GRIP=118.5
RAD=1.77
def xyz(*a):return np.stack(np.broadcast_arrays(*a),axis=-1)
def write(path,payload):
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_bytes(gzip.compress(json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode(),compresslevel=3,mtime=0))
def read(path):return json.loads(gzip.decompress(path.read_bytes()))
def polar(x,y,z):return np.array([x,y,z])
def bake():
    from PIL import Image
    # Four padded 1k charts. Local height is independent of the model-space blade ribs.
    # Split along the long grain for the shaft, no light baked into base colour.
    res=1024
    rng=np.random.default_rng(42311)
    def noise(y,x):
        from scipy.ndimage import map_coordinates
        img=rng.standard_normal((y,x)).astype('f')
        u,v=np.meshgrid(np.arange(res)*x/res,np.arange(res)*y/res)
        return map_coordinates(img,[v,u],mode='grid-wrap',order=3)
    u,v=np.meshgrid(np.linspace(0,1,res),np.linspace(0,1,res))
    layers={k:Image.new('RGB' if k!='Height16' else 'I;16',(2048,2048)) for k in ['BaseColor','ORM','NormalGL','NormalDX','Height16']}
    for j in range(4):
        grain=noise(688,688)
        cloud=noise(7,6)*.52+noise(36,34)*.26+grain*.095
        scuff=np.maximum(0.,noise(194,9)-1.15)*smooth(noise(11,15)*.65+.35)
        if j==0:
            # Oiled smoked oak.
            flow=u+.006*noise(5,11)+.0035*noise(14,6)
            band=np.sin(2*pi*38*flow+noise(6,12)*.8)
            pore=np.clip(noise(28,362)*.87+.28*grain,-1.5,1.5)
            line=np.maximum(0.,band)**9
            h=.46+.045*pore+.14*line+.038*grain
            val=.99+.077*cloud+.093*pore+.137*line
            col=val[...,None]*[81,53,37]+grain[...,None]*2.9
            rough=.59-.067*pore+.026*cloud
            metal=0*u
        else:
            # Tempered socket bronze, blued steel and polished continuous cutting bevel.
            tones=([0,0,0],[122,87,52],[62,68,77],[150,155,160])[j]
            edge=smooth((abs(v-.5)-.39)/.094)
            tarnish=smooth((cloud-.12)*1.37)*(.46 if j==1 else .18)
            col=np.array(tones)*(1.+.21*cloud+.033*grain+.17*edge)[...,None]
            col=col*(1-tarnish[...,None])+np.array([47.,52.,48.])*tarnish[...,None]
            col+=scuff[...,None]*(31 if j!=3 else 41)
            metal=np.clip(.9+.05*edge-.35*tarnish,.25,.99)
            rough=[0,.452,.479,.295][j]+.047*cloud+.016*grain+.056*tarnish-.052*scuff
            h=.49+(.022 if j==3 else .044)*grain+.066*cloud-.123*scuff
        dy,dx=np.gradient(h)
        n=unit(xyz(-dx*1.14,dy*1.14,1.))
        orm=xyz(.985-.115*smooth((.45-h)*4),rough,metal)
        xy=((j%2)*res,(j//2)*res)
        for k,img in [('BaseColor',col),('ORM',orm*255),('NormalGL',(n+1)*127.5),('NormalDX',(n*[1,-1,1]+1)*127.5),('Height16',h*65535)]:
            arr=img.clip(0,65535 if k=='Height16' else 255).astype('uint16' if k=='Height16' else 'uint8')
            layers[k].paste(Image.fromarray(arr),xy)
    for k,img in layers.items():img.save(WEAPON/('Halberd_'+k+'.png'),compress_level=3)

class Smith:
    def __init__(self,lod):
        self.lod=lod
        self.tri=[];self.uv=[];self.pos=[];self.nr=[];self.tags=[]
        self.radial=[72,24,16,10][lod]
    def sheet(self,tag,g,n,mat,wrap=False,uv=None):
        nu,nv=g.shape[:2]
        i,j=np.meshgrid(np.arange(nu if wrap else nu-1),np.arange(nv-1),indexing='ij')
        i=i.ravel();j=j.ravel()
        a=np.stack([i,i+1,i+1,i],1)
        b=np.stack([j,j,j+1,j+1],1)
        v=(a%nu)*nv+b
        uv=uv if uv is not None else xyz(a/(nu if wrap else nu-1),b/(nv-1),a*0)[...,:2]
        if np.isscalar(mat):chart=np.full(len(i),mat)
        else:chart=np.array(mat)[j]
        uv=.5*(.012+.976*uv+np.stack((chart%2,chart//2),1)[:,None])
        f=g.reshape(-1,3);normals=unit(np.broadcast_to(n,g.shape).reshape(-1,3))
        start=len(self.pos)
        self.tags.append([tag,start,len(f)])
        self.pos.extend(f.tolist())
        for ids in [[0,1,2],[0,2,3]]:
            tris=v[:,ids].copy();tex=uv[:,ids].copy()
            q=f[tris];cr=np.cross(q[:,2]-q[:,0],q[:,1]-q[:,0])
            flip=(cr*normals[tris].mean(1)).sum(1)<0
            tris[flip]=tris[flip,::-1];tex[flip]=tex[flip,::-1]
            live=np.linalg.norm(cr,axis=1)>1.e-9
            self.tri.extend((tris[live]+start).tolist())
            self.uv.extend(tex[live].tolist())
            self.nr.extend(normals[tris[live]].tolist())
    def lathe(self,name,rings,mat=1,n=None,center=(0,0,0),axis='z'):
        n=n or self.radial
        a=2*pi*np.arange(n)[:,None]/n
        r,z=np.array(rings).T
        length=np.r_[0.,np.hypot(np.diff(z),np.diff(r)).cumsum()]
        tangent=unit(np.stack((np.diff(r),np.diff(z)),1))
        along=unit(np.vstack((tangent[0],tangent))+np.vstack((tangent,tangent[-1])))
        g=xyz(np.cos(a)*r,np.sin(a)*r,z[None,:])
        norm=xyz(np.cos(a)*along[:,1],np.sin(a)*along[:,1],-along[:,0])
        if axis=='y':g=g[:,:,[0,2,1]];norm=norm[:,:,[0,2,1]]
        i,j=np.meshgrid(np.arange(n),np.arange(len(r)-1),indexing='ij')
        i=i.ravel();j=j.ravel()
        u=np.stack([i,i+1,i+1,i],1)/n
        v=length[np.stack([j,j,j+1,j+1],1)]/length[-1]
        self.sheet(name,g+center,norm,mat,True,np.stack((u,v),-1))
    def band(self,z,h,r,mat=1):
        b=min(.12,h*.23)
        self.lathe('Collar_'+str(z),[(r-.24,z-h*.5),(r-b,z-h*.5),(r,z-h*.5+b),(r,z+h*.5-b),(r-b,z+h*.5),(r-.24,z+h*.5)],mat)
    def blade(self,hook=False):
        # Each wing is a single folded skin. Flow lines are displaced in 3D on both faces.
        nu=[45,15,10,6][self.lod]
        if hook:nu=[29,14,9,5][self.lod]
        nt=([129,53,37,22] if not hook else [53,23,15,9])[self.lod]
        r=np.r_[np.linspace(0.,.838,nu),.89,.976,1.]
        u,t=np.meshgrid(r,np.linspace(-1.,1.,nt),indexing='ij')
        if not hook:
            x=1.85+u*(16.82-3.84*t*t-1.13*t**4)
            z=162.42+3.05*t+(14.97*t-2.46)*u**2.45+.66*u
            v=np.sin((t+1)*4*pi)**2
            flap=1.25*(1.-u)+.42+(.48*v+.14*np.cos(3*pi*t))*np.sin(pi*u)**.78
            half=.053+(flap-.053)*(1.-np.clip((u-.838)/.162,0,1))
            half*=1.-.67*abs(t)**18
        else:
            x=-1.84-12.6*u
            z=162.81+3.24*(1-u**1.62)*t+.56*np.sin(pi*u)-3.2*u**2-2.6*np.maximum(-t,0.)**2*np.exp(-((u-.416)/.122)**2)
            half=(.058+(1.59-.65*u)*(1.-abs(t)**3.1))*(1.-.93*u**2.1)
        q=xyz(x,half,z)
        for side in (1,-1):
            p=q*np.array([1,side,1])
            normal=unit(np.cross(np.gradient(p,axis=1),np.gradient(p,axis=0)))
            normal*=np.where(normal[:,:,1:2]*side<0,-1.,1.)
            if hook:
                mats=[3 if j in (0,nt-2) else 2 for j in range(nt-1)]
                self.sheet('RavenPick',p,normal,mats)
            else:
                self.sheet('FanFlutes',p[:nu],normal[:nu],2)
                bevel=p[nu-1:]
                bn=unit(np.cross(np.gradient(bevel,axis=1),np.gradient(bevel,axis=0)))
                bn*=np.where(bn[:,:,1:2]*side<0,-1.,1.)
                self.sheet('SilverEdge',bevel,bn,3)
        for i,edge in enumerate((q[0],q[-1],q[:,0],q[:,-1])):
            p=np.stack((edge,edge*[1,-1,1]),1)
            guide=unit(np.cross(np.gradient(p,axis=0),np.gradient(p,axis=1)))
            if ((p-q.reshape(-1,3).mean(0))*guide).sum()<0:guide=-guide
            self.sheet('EdgeReturn',p,guide,3 if i==1 else 2)
    def build(self):
        self.lathe('SmokedAsh',[(1.44,.8),(1.85,7.7),(1.82,46),(RAD,97),(RAD,138),(1.94,157.8),(1.74,164.)],0)
        self.lathe('Counterweight',[(.04,.05),(1.43,.43),(1.96,1.13),(2.29,2.55),(2.31,3.11),(2.08,3.75),(2.06,8.),(1.86,8.15)],2)
        self.band(3.45,.68,2.41);self.band(7.55,.81,2.22)
        self.lathe('Ferrule',[(1.85,146.1),(2.04,146.41),(2.05,155.25),(2.49,156.),(2.58,157.6)],1,12)
        self.lathe('Octagon',[(2.16,156.),(2.91,156.7),(3.04,157.45),(3.04,167.89),(2.81,168.56),(2.11,168.91)],1,8)
        for z in [156.94,168.05]:self.band(z,.82,3.13,1)
        self.blade()
        self.blade(True)
        self.lathe('SpearSocket',[(2.17,168.34),(2.08,169.56),(1.30,170.93),(1.31,171.72),(2.07,172.0)],2)
        self.band(169.1,.61,2.21)
        # Four-sided spear with sharpened narrow side facets.
        for j in range(4):
            a,b=np.array([[2.15,0],[0,1.07],[-2.15,0],[0,-1.07],[2.15,0]])[j:j+2]
            u,v=np.meshgrid(np.linspace(0,1,4),np.array([0,.067,.21,.74,1.]),indexing='ij')
            w=np.interp(v,[0,.067,.21,.74,1],[.77,1,.81,.248,.003])
            p=xyz((a[0]+(b[0]-a[0])*u)*w,(a[1]+(b[1]-a[1])*u)*w,171.6+17.4*v)
            self.sheet('SpearFacet',p,np.cross(np.gradient(p,axis=0),np.gradient(p,axis=1)),3 if j%2==0 else 2)
        if self.lod<3:
            for side in [-1,1]:
                for z in [147.66,153.95,158.69,166.58]:
                    k=2.07 if z<156 else 3.02
                    self.lathe('PeenedPin',[(.39,-.07),(.37,.053),(.302,.203),(.12,.228),(.01,.235)],3,
                               [20,9,6,5][self.lod],(0,side*k,z),'y')
                for z in [149.,151.,162.29]:
                    k=2.06 if z<156 else 3.
                    u,t=np.meshgrid(np.linspace(0,1,5),np.linspace(0,2*pi,17),indexing='ij')
                    w=np.sin(t)*(.63+.10*u)
                    p=xyz(w,side*(k+.067*np.sin(pi*u)),z+np.cos(t)*(.98+.15*u))
                    self.sheet('InlaidLozenge',p,(0,side,0),2)
        if self.lod<=1:
            for z in (8.41,145.93,146.68,155.68,157.54,167.46,171.75):
                self.band(z,.217,2.105 if z<156 else (3.10 if z<168 else 1.83),1)
        return dict(positions=self.pos,triangles=self.tri,normals=self.nr,uv=self.uv,triangle_materials=[0]*len(self.tri),
                    keys=['Halberd'],material_slots=['PG_Halberd'],regions=self.tags,source='PG_Halberd')
if __name__=='__main__':
    bake()
    stats={}
    for i,n in enumerate(['High','LOD0','LOD1','LOD2']):
        d=Smith(i).build()
        write(WEAPON/(n+'.json.gz'),d)
        stats[n]=len(d['triangles'])
    store(RECEIPTS/'halberd.json',dict(cm=189,grip_cm=GRIP,radius_cm=RAD,triangles=stats,atlas=2048))
    print('Halberd',stats,flush=True)
