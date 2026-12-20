"""Transfer the approved painted surface, relief geometry and contact shadows into the final Mikk frames.
Common controls: alpha or opacity is never inferred from colour. Each parent projects within its own cage.
"""
import sys,json,time,cv2,numba,numpy as np
from pathlib import Path
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
from scipy.ndimage import distance_transform_edt
dst,tmp=map(lambda p:Path(p).resolve(),sys.argv[1:3]);N=4096
src=dst.parent/'EnergyFinish_R5'/'Textures_4K'
cv2.setNumThreads(3)
def vec(x):return np.ascontiguousarray(x,dtype='f')
def unit(x):return x/np.maximum(1.e-12,np.linalg.norm(x,axis=-1,keepdims=True))
def mix(attr,idx,u,v):
    x=attr[idx]
    return x[:,0]+(x[:,1]-x[:,0])*u[:,None]+(x[:,2]-x[:,0])*v[:,None]
def read(name):
    z=np.load(tmp/(name+'.npz'));return dict(z)
@numba.njit(cache=True)
def raster(t):
    ii=np.full((N,N),-1,np.int32);uv=np.empty((N,N,2),np.float32)
    for j in range(len(t)):
        x,y=t[j,0];a,b=t[j,1,0]-x,t[j,1,1]-y;c,d=t[j,2,0]-x,t[j,2,1]-y
        k=a*d-b*c
        if abs(k)<1.e-13:continue
        for v in range(max(0,int(t[j,:,1].min())),min(N,int(t[j,:,1].max())+1)):
            for u in range(max(0,int(t[j,:,0].min())),min(N,int(t[j,:,0].max())+1)):
                r=((u-x)*d-(v-y)*c)/k;s=((v-y)*a-(u-x)*b)/k
                if min(r,s,1.-r-s)>=-1.e-6:
                    ii[v,u]=j;uv[v,u,0]=r;uv[v,u,1]=s
    return ii,uv
@numba.njit(cache=True)
def sample(table,m,uv):
    c=table.shape[3];out=np.empty((len(m),c),np.float32)
    for j in range(len(m)):
        x=min(N-1.001,max(0.,uv[j,0]*N-.5));y=min(N-1.001,max(0.,uv[j,1]*N-.5))
        i=int(x);k=int(y);x-=i;y-=k
        for a in range(c):
            t=table[m[j]]
            out[j,a]=(1-y)*((1-x)*t[k,i,a]+x*t[k,i+1,a])+y*((1-x)*t[k+1,i,a]+x*t[k+1,i+1,a])
    return out
def scene(ids):
    s=EmbreeScene()
    t=vec(H['p'][ids].reshape(-1,3))
    obj=TriangleMesh(s,t,np.arange(len(t),dtype='i').reshape(-1,3))
    return s,obj
def cast(s,ids,pos,n,cage,depth):
    a=s.run(vec(pos+n*cage),vec(-n),output=1);q=a['primID'];h=cage-a['tfar'];which=(q>=0)&(h>=-depth)&(h<=cage)
    ii=np.nonzero(which)[0];hit=ids[q[ii]]
    hs=mix(H['n'],hit,a['u'][ii],a['v'][ii])
    keep=(hs*n[ii]).sum(1)>-.1
    return ii[keep],hit[keep],a['u'][ii][keep],a['v'][ii][keep],h[ii][keep]
def high_basis():
    x,y=(H['p'][:,1:]-H['p'][:,:1]).transpose(1,0,2)
    u,v=(H['uv'][:,1:]-H['uv'][:,:1]).transpose(1,0,2)
    sign=np.sign(u[:,0]*v[:,1]-u[:,1]*v[:,0])[:,None]
    return unit(x*v[:,1,None]-y*u[:,1,None])*sign,sign
def transfer(key):
    low=read(key+'_low');frame=read(key+'_frame');info=json.loads((tmp/(key+'.json')).read_text('utf8'))
    owner,ab=raster(np.load(tmp/(key+'_uv.npy'))*N-.5)
    valid=owner>=0;pix=np.flatnonzero(valid.ravel())
    fi=owner.ravel()[pix];order=np.argsort(fi,kind='stable')
    pix=pix[order];fi=fi[order];group=low['i'][fi];del order,owner
    out=np.zeros((N*N,9),'uint8')
    if src_only:
        height=np.zeros(N*N,'uint16');idsout=np.zeros(N*N,'uint8')
    points=low['p'][low['f']]
    for i,(name,kind,_) in enumerate(info):
        left,right=np.searchsorted(group,[i,i+1])
        if left==right:continue
        ids=np.flatnonzero(H['oi']==hidx[name])
        src_scene,session=scene(ids)
        deep=name.startswith(('Seat • shadow','Captive driver'))
        for start in range(left,right,150000):
            sl=slice(start,min(start+150000,right));pidx=pix[sl];face=fi[sl];u,v=ab.reshape(-1,2)[pidx].T
            p=mix(points,face,u,v);n=unit(mix(frame['n'],face,u,v))
            t=mix(frame['t'],face,u,v);t=unit(t-(t*n).sum(1,keepdims=True)*n);b=np.cross(n,t)*frame['s'][face,0]
            # Smooth cylinder polygons are inscribed. Trace through their projected relief from the outside.
            cut=1.81 if deep else .95 if kind else .48
            sel,j,U,V,h=cast(src_scene,ids,p,n,cut,1.83 if deep else 1.1)
            hit=np.full(len(p),-1,'i');a=np.zeros(len(p),'f');z=a.copy();relief=a.copy()
            hit[sel]=j;a[sel]=U;z[sel]=V;relief[sel]=h
            # Scripted marks live on several depths. Only accept relief immediately above this surface.
            if not (kind and not deep and not name.startswith(('Rotor','Iris','Brushed copper','Panel','Knurl','Receiver'))):
                dist=1.0 if deep else .57
                sel,j,U,V,h=cast(detail,aux,p,n,dist,1.07 if deep else .15)
                prefer=(h>=relief[sel]-.04) if not deep else (h>-.95)
                g=sel[prefer]
                hit[g]=j[prefer];a[g]=U[prefer];z[g]=V[prefer];relief[g]=h[prefer]
            # At an open fillet or a shared lip, pull the sample towards its triangle centre.
            for mixrate in (.064,.32,.78):
                miss=np.flatnonzero(hit<0)
                if not len(miss):break
                pos=p[miss]*(1.-mixrate)+points[face[miss]].mean(1)*mixrate
                sel,j,U,V,h=cast(src_scene,ids,pos,n[miss],1.85,2.6)
                g=miss[sel];hit[g]=j;a[g]=U;z[g]=V;relief[g]=h
            miss=hit<0
            hit[miss]=ids[0]
            hn=unit(mix(H['n'],hit,a,z));uv=mix(H['uv'],hit,a,z)
            tex=sample(table,H['m'][hit],uv)
            if src_only:
                y=np.clip((uv[:,1]*N).astype('i'),0,N-1);x=np.clip((uv[:,0]*N).astype('i'),0,N-1)
                src_id=H['m'][hit]
                idsout[pidx]=assign[src_id,y,x]
                delta=(height16[src_id,y,x].astype('f')/65535.-.5)*.08+relief
                height[pidx]=np.uint16(np.clip(.5+delta*.25,0,1)*65535+.5)
            ht=TX[hit];ht=unit(ht-hn*(hn*ht).sum(1,keepdims=True));hb=np.cross(hn,ht)*TS[hit]
            micro=tex[:,6:9]*(2./255.)-1
            hn=unit(ht*micro[:,0:1]+hb*micro[:,1:2]+hn*micro[:,2:3])
            hn[miss]=n[miss]
            local=unit(np.stack([(t*hn).sum(1),(b*hn).sum(1),np.maximum(.18,(n*hn).sum(1))],axis=1))
            tex[:,6:9]=(local*.5+.5)*255.
            out[pidx]=np.clip(tex+.5,0,255).astype('uint8')
        if i%40==0:print(key,i,name,round(time.time()-ts,1),flush=True)
    # Dilate the first 12 pixels of the atlas from the nearest island. Unused texels beyond stay neutral.
    dist,lut=cv2.distanceTransformWithLabels((~valid).astype('uint8'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
    tab=np.zeros(int(lut.max())+1,'i');tab[lut[valid]]=np.flatnonzero(valid.ravel()).astype('i')
    img=out[tab[lut]];img[dist>12]=[85,89,92,255,116,230,128,128,255]
    if not src_only:
        tags=[('BC',img[:,:,:3]),('ORM',img[:,:,3:6]),('N_GL',img[:,:,6:])]
    else:tags=[]
    for tag,data in tags:
        def write(t,x):
            path=dst/'Textures'/('T_EA6_'+key+'_'+t+'.png')
            if not cv2.imwrite(str(path),np.ascontiguousarray(x[::-1,:,::-1]),[cv2.IMWRITE_PNG_COMPRESSION,2]):raise IOError(path)
        write(tag,data)
        if tag=='N_GL':
            dx=data.copy();dx[:,:,1]=255-dx[:,:,1];write('N_DX',dx)
    if src_only:
        folder=dst/'SourceChannels';folder.mkdir(exist_ok=True)
        data=[('Height16',height[tab[lut]]),('MaterialID',idsout[tab[lut]])]
        data.extend([(name,img[:,:,i+3]) for i,name in enumerate(('AO','Roughness','Metallic'))])
        for kind,x in data:
            if not cv2.imwrite(str(folder/('T_EA6_'+key+'_'+kind+'.png')),np.ascontiguousarray(x[::-1]),[cv2.IMWRITE_PNG_COMPRESSION,2]):raise IOError(kind)
    print('SAVED',key,int(valid.sum()),time.time()-ts,flush=True)
src_only='channels' in sys.argv[3:]
if src_only:
    height16=np.empty((3,N,N),'uint16')
    assign=np.empty((3,N,N),'uint8')
    for i,k in enumerate(('Guard','Receiver','Emitter')):
        height16[i]=cv2.imread(str(src/k/('T_EA_'+k+'_Height16.png')),cv2.IMREAD_UNCHANGED)[::-1]
        assign[i]=cv2.imread(str(src/k/('T_EA_'+k+'_MaterialID.png')),cv2.IMREAD_UNCHANGED)[::-1]
ts=time.time()
H=read('high');TX,TS=high_basis()
hidx={v:i for i,v in enumerate(H['names'])}
decals=json.loads((tmp/'relief.json').read_text(encoding='utf8'))
aux=np.flatnonzero(np.isin(H['oi'],[hidx[s] for s in decals]))
detail,mesh=scene(aux)
table=np.empty((3,N,N,9),'uint8')
for i,k in enumerate(('Guard','Receiver','Emitter')):
    for j,tag in enumerate(('BC','ORM','N_GL')):
        table[i,:,:,3*j:3*j+3]=cv2.imread(str(src/k/('T_EA_'+k+'_'+tag+'.png')),cv2.IMREAD_COLOR)[::-1,:,::-1]
for key in [x for x in sys.argv[3:] if x!='channels'] or ('Action','Front'):transfer(key)
