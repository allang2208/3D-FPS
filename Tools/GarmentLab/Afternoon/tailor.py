"""Fit conditioned control rings; transfer Kaitlin weights. All distances in cm."""
from pathlib import Path
import os,sys,json,numpy as np
from scipy.ndimage import map_coordinates,gaussian_filter
from scipy.spatial import cKDTree
root=Path(os.environ['DN_WORK']);a=root/'Author';g=root/'Game'
sys.path.insert(0,str(Path(os.environ['GARMENTLAB'])/'apps/RobustWeightTransfer-1.2.0/robust_weight_transfer'))
import weighttransfer as rwt
if not rwt.available():raise RuntimeError(rwt.load_error)
data=np.load(a/'form.npz'); B=json.loads((a/'rig.json').read_bytes())['bones']
names=[b['name'] for b in B];J={b['name']:np.array(b['tf'][:3]) for b in B}
v,n,t,w=[data[k] for k in ('v','n','t','w')]
W=np.zeros((len(v),len(B)),dtype='f')
W[w['v'],w['b']]=w['w']
layers=np.load(a/'draped_cm.npz')
def unit(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-9)
def fc(rows,cols,closed):
    p=np.arange((rows-1)*cols).reshape(rows-1,cols)
    q=np.roll(p,-1,1)
    if not closed:p=p[:,:-1];q=q[:,:-1]
    return np.stack((np.stack([p,q,q+cols],-1),np.stack([p,q+cols,p+cols],-1)),axis=2).reshape(-1,3)
def normals(r,closed):
    across=np.roll(r,-1,1)-np.roll(r,1,1) if closed else np.gradient(r,axis=1)
    return unit(np.cross(across,np.gradient(r,axis=0)))
def prune(w):
    w=np.maximum(w,0.)
    indices=np.argpartition(w,-6,axis=-1)[...,-6:]
    vals=np.take_along_axis(w,indices,axis=-1)
    vals/=np.maximum(vals.sum(-1,keepdims=True),1e-9)
    return np.stack([indices,vals],-1)
def smoothstep(x):
    x=np.clip(x,0,1)
    return x*x*(3.-2*x)
def sample(r,rows,cols,closed):
    if closed:
        v=np.pad(r,((0,0),(3,3),(0,0)),mode='wrap')
        s=np.linspace(3,r.shape[1]+3,cols,endpoint=False)
    else:v=r;s=np.linspace(0,r.shape[1]-1,cols)
    ij=np.meshgrid(np.linspace(0,len(r)-1,rows),s,indexing='ij')
    return np.stack([map_coordinates(y,ij,order=3,mode='nearest')for y in v.transpose(2,0,1)],-1)
def driver(region,side):
    if region=='Sleeve':return [i for i,z in enumerate(names) if z.endswith('_'+side) and z.startswith(('upperarm','lowerarm','clavicle','hand_'))]
    if region=='Leg':return [i for i,z in enumerate(names)if (z.endswith('_'+side) and z.startswith(('thigh','calf','foot_','knee'))) or z=='pelvis']
    roots=('pelvis','spine_','clavicle_','neck_')
    if region=='Mantle':roots+=('upperarm_l','upperarm_r')
    if region in ['Tunic','Coat']:roots+=('thigh_l','thigh_r','calf_l','calf_r')
    return [i for i,z in enumerate(names) if z.startswith(roots)]
def skin(key,p,nn,tri):
    region=key.split('_')[0];side=key[-1]; ids=driver(region,side)
    valid=W[:,ids].sum(1)>.49
    A,F=np.unique(t[valid[t].all(1)],return_inverse=True)
    P=p.reshape(-1,3);N=nn.reshape(-1,3)
    ww=W[A][:,ids].astype('f')
    ww/=ww.sum(1)[:,None]
    h=7.5 if region in ['Coat','Mantle','Scarf'] else 4.65
    ok,match=rwt.find_matches_closest_surface(v[A],F.reshape(-1,3),n[A],P,N,ww,h*h,86.,False)
    if not ok.any():raise ValueError('No anchors '+key)
    mix=rwt.inpaint(P,tri.astype('i'),match,ok,False) if not ok.all() else match
    result=np.zeros((len(P),len(B)),dtype='f')
    result[:,ids]=np.maximum(0,np.nan_to_num(mix))
    z=P[:,2]
    if region in ['Tunic','Coat']:
        # Split skirt follows same-side hip and knee, centre folds keep a pelvis contribution.
        blend=smoothstep((94-z)/15)[:,None]
        result*=1-blend
        calf=smoothstep((58-z)/25)*.73
        result[:,1]+=.17*blend[:,0]
        for sg,code in [(1,'l'),(-1,'r')]:
            f=.83*blend[:,0]*smoothstep((P[:,0]*sg+5)/10)
            result[:,names.index('thigh_'+code)]+=f*(1-calf)
            result[:,names.index('calf_'+code)]+=f*calf
    if region=='Mantle':
        f=smoothstep((abs(P[:,0])-14)/10)*.66
        result*=1-f[:,None]
        for sg,code in [(1,'l'),(-1,'r')]:
            result[:,names.index('upperarm_'+code)]+=f*(P[:,0]*sg>0)
    if region=='Scarf':
        result*=.38
        result[:,names.index('neck_01')]+=.3;result[:,names.index('spine_05')]+=.32
    if region in ['Sleeve','Leg']:
        # Avoid opposite-side weights at the crotch and hand/finger attraction at sleeve mouths.
        fallback='upperarm_'+side if region=='Sleeve' else 'thigh_'+side
    else:fallback='spine_05'
    result[result.sum(1)<1.e-6,names.index(fallback)]=1.
    stats[key]=dict(surface=int(ok.sum()),inpaint=int((~ok).sum()),limit_cm=h)
    return prune(result).reshape(*p.shape[:2],6,2)
sizes=dict(Tunic=(37,56),Coat=(69,89),Mantle=(26,80),Scarf=(19,54),Sleeve=(37,32),Leg=(41,32))
stats={};panels={};hi={}
if __name__=='__main__':
    for key in layers.files:
        tag=key.split('_')[0];closed=key!='Coat'
        raw=layers[key];nr,nc=sizes[tag]
        p=sample(raw,nr,nc,closed);N=normals(p,closed)
        H,S=np.meshgrid(np.linspace(0,1,nr),np.linspace(0,1,nc,endpoint=not closed),indexing='ij')
        phi=S*2*np.pi
        if tag=='Coat':
            p[:,:,1]+=np.maximum(p[:,:,1]-5,0)*.024
            p[:,:,2]+=.68*np.sin(9*phi+1.1)*H**5
        if tag=='Sleeve':
            p+=N*(.42*np.exp(-((H-.55)/.115)**2)*np.sin(94*H+2*phi)+.33*np.exp(-((H-.86)/.094)**2)*np.cos(78*H-2*phi))[...,None]
        if tag=='Mantle':
            p+=N*(.24+.51*H)[...,None]
        # Outward local projection over the measured surface at the elbows, shoulder caps and knees.
        if tag in ['Leg','Sleeve']:
            s=1 if key.endswith('_l') else -1
            mask=(W[:,driver(tag,key[-1])].sum(1)>.6)&(s*v[:,0]>0)
            tree=cKDTree(v[mask])
            d,idx=tree.query(p,k=5)
            hit=v[mask][idx].mean(2)
            vec=unit(n[mask][idx].mean(2))
            miss=np.sum((p-hit)*vec,-1)
            p+=vec*(np.clip(.83-miss,0,2.25)*(d[:,:,0]<3.8))[...,None]
        if tag=='Scarf':
            p+=N*(.32*np.sin(5.5*np.pi*H+1.4*np.sin(phi)+phi)+.39)[...,None]
        tri=fc(nr,nc,closed)
        N=normals(p,closed)
        weights=skin(key,p,N,tri)
        # Retain sampled high-surface displacement and corresponding tangents for baking.
        rows=4*(nr-1)+1;cols=4*nc if closed else 4*(nc-1)+1
        hp=sample(p,rows,cols,closed)
        H,S=np.meshgrid(np.linspace(0,1,rows),np.linspace(0,1,cols,endpoint=not closed),indexing='ij')
        ang=S*2*np.pi
        ridge=(.04*np.sin(3*ang+H*84+2*np.sin(4*ang))+.029*np.sin(25*ang+np.sin(H*17+4*ang)))
        ridge*=.45+.55*np.cos(H*6.28+ang)**2
        seam=np.abs((S*({'Coat':8,'Tunic':6,'Mantle':8}.get(tag,4))+.5)%1-.5)
        ridge+=.077*np.exp(-(seam/.011)**2)
        hp+=normals(hp,closed)*ridge[...,None]
        hi[key]=hp.astype('f')
        panels[key]=p;panels[key+'_w']=weights
        print(key,stats[key],flush=True)
    np.savez_compressed(a/'tailored.npz',**panels)
    np.savez_compressed(a/'high.npz',**hi)
    (a/'weight_transfer.json').write_text(json.dumps(stats,indent=2))
