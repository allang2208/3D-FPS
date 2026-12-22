"""Write the full high poly sculpture AND transfer its tangent frame and height on the
matching control surface. The UV correspondence is explicit so folds on adjacent panels never
bleed through from a different component."""
from layout import *
import numpy as np, json, math
from scipy.ndimage import map_coordinates
hdir=OUT/'High';hdir.mkdir(exist_ok=True)
D=np.load(A/'Tailoring.npz');parts=json.loads((A/'tailoring.json').read_text())['parts']
u0=np.load(A/'BakingUV.npz')
def norm(v):return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-10)
def ridge(x):return np.exp(-x*x)
def step(a,b,t):
    x=np.clip((t-a)/(b-a),0.,1.);return x*x*(3.-2*x)
def surface(a,b):return np.cross(a,b)
def ply(name,p,uv,f):
    with (hdir/(name+'.ply')).open('wb') as dest:
        head='ply\nformat binary_little_endian 1.0\ncomment DN R3 metres Z-up\nelement vertex %d\nproperty float x\nproperty float y\nproperty float z\nproperty float s\nproperty float t\nelement face %d\nproperty list uchar int vertex_indices\nend_header\n'%(len(p),len(f))
        dest.write(head.encode('ascii'))
        np.c_[p,uv].astype('<f4').tofile(dest)
        data=np.empty(len(f),dtype=[('n','u1'),('idx','<i4',3)])
        data['n']=3;data['idx']=f;data.tofile(dest)
stats={}
for item in parts:
    k=item['name'];closed=item['closed'];src=D[k].copy()
    nrow,ncol=src.shape[:2]
    stepN=7 if k in ('Gown','Surcoat','Bodice','SleeveL','SleeveR','Veil','Cape','CuffL','CuffR') else 5
    n=(ncol if closed else ncol-1)*stepN+1;m=(nrow-1)*stepN+1
    col,row=np.meshgrid(np.linspace(0,1,n),np.linspace(0,1,m))
    # Cubic subdivision with cyclic columns and mirrored face-side bounds.
    ctrl=np.pad(src,((0,0),(3,3),(0,0)),mode='wrap' if closed else 'edge')
    crd=[row*(nrow-1),3+col*(ncol if closed else ncol-1)]
    pt=np.stack([map_coordinates(ctrl[...,i],crd,order=3,mode='nearest') for i in range(3)],-1)
    tangent=norm(np.gradient(pt,axis=1));tv=-np.gradient(pt,axis=0)
    bitangent=norm(tv-(tv*tangent).sum(-1,keepdims=True)*tangent)
    reverse=-1 if item['reverse'] else 1
    normal=reverse*norm(np.cross(tangent,bitangent))
    g=tiles[k];u=col*2*np.pi;t=row;w,h=g[3]
    err=.0016*np.sin(u*3+3*t)+.0008*np.sin(u*17-t*7)
    grain=col*w+err;along=t*h
    # Raised double-needle seams with a pressed groove, bias folds, and strain ridges.
    channels=dict(Gown=8,Surcoat=8,Bodice=8,SleeveL=4,SleeveR=4,CuffL=2,CuffR=2,Veil=4,Cape=4,Yoke=2,Cap=2).get(k,1)
    x=(np.mod(col*channels+.5,1.)-.5)*w/channels
    seams=.00068*ridge((abs(x)-.0039)/.0023)-.00088*ridge(x/.0024)
    seams+=.00024*np.cos(2*np.pi*along/.0058)*ridge((abs(x)-.005)/.0016)
    fall=step(0,.05,t)*step(1,.955,t)
    pleat=np.sin(u*24+.74*np.sin(u*8+5*t)+t*3)+.38*np.sin(51*u+1.32*np.cos(9*u+t*4))
    gather=np.zeros_like(u)
    if k in ('Gown','Surcoat','Bodice'):
        waist=t if k!='Bodice' else 1-t
        u0g=32*u+2.72*np.sin(8*u)+.75*np.cos(8*waist)+.8*np.sin(19*u)
        gather=.0018*ridge(waist/.225)*(np.sin(u0g)+.43*np.cos(2*u0g))
        gather+=.00115*ridge(waist/.28)*np.sin(117*waist+3*np.sin(u*3+waist*5)+9*np.cos(6*u))
        if k=='Bodice':gather+=.0019*ridge((t-.54)/.34)*np.sin(47*t+5*np.cos(4*u+3*t))
    elif k.startswith(('Sleeve','Cuff')):
        fold=57*t+2.5*np.sin(2*u-6*t)+1.6*np.sin(u+5*t)
        gather=.00215*ridge((t-.62)/.27)*(np.sin(fold)+.41*np.cos(2*fold))
        gather+=.0011*ridge((t-.84)/.2)*np.sin(98*t+2*np.sin(3*u)+u*3)
    elif k in ('Veil','Cape'):gather=.00124*ridge((t-.51)/.36)*np.sin(u*18+1.7*np.sin(2*u+4*t))
    else:gather=.00068*np.sin(t*26+np.sin(2*u+3*t))
    tiny=.00014*np.sin(grain*542.+1.6*np.cos(123.*along))+.00011*np.sin(along*376+np.sin(grain*132))
    trim=.00079*ridge((h-along-.006)/.0021)+.0004*ridge((h-along-.011)/.0015)
    amp=.00069 if k in ('Gown','Surcoat','Veil','SleeveL','SleeveR','Cape') else .00026
    disp=seams+trim+fall*(amp*pleat+gather+tiny)
    if k in ('Veil','Cap'):disp*=step(.015,.145,t)
    if closed:disp[:,-1]=disp[:,0]
    high=pt+normal*disp[...,None]
    nh=reverse*norm(np.cross(np.gradient(high,axis=1),-np.gradient(high,axis=0)))
    basis=np.stack([(nh*tangent).sum(2),(nh*bitangent).sum(2),(nh*normal).sum(2)],-1)
    basis[...,2]=np.maximum(.36,basis[...,2]);basis=norm(basis)
    coord=u0[k];lu=np.interp(col[0],np.linspace(0,1,coord.shape[1]),coord[0,:,0])
    lv=np.interp(row[:,0],np.linspace(0,1,coord.shape[0]),coord[:,0,1])
    uv=np.stack(np.meshgrid(lu,lv),-1)
    ix=np.arange(m*n,dtype='i').reshape(m,n)[:-1,:-1].reshape(-1,1,1)
    ff=(ix+np.array([[[0,n,n+1],[0,n+1,1]]],dtype='i')).reshape(-1,3)
    if item['reverse']:ff=ff[:,::-1]
    ply(k,high.reshape(-1,3),uv.reshape(-1,2),ff)
    # Independent draw in the material atlas, carrying real high-surface normals.
    attrs=np.concatenate([uv,basis,disp[...,None]],-1).astype('f')
    np.savez(A/('bake_'+k+'.npz'),x=attrs,tri=ff.astype('i'))
    stats[k]=dict(triangles=len(ff),vertices=m*n,atlas=g[0],subdivision=stepN)
    print('Sculpt',k,len(ff),flush=True)
    del attrs,high,normal,bitangent,tangent,nh,pt,uv,basis,ff
(hdir/'sculpt.json').write_text(json.dumps(dict(parts=stats,triangles=sum(v['triangles'] for v in stats.values()),space='metres Z-up, model-space PLY, matching surface s/t coordinates'),indent=2))
