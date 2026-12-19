"""Corrective basis for V9 bound to the project mannequin. Keep the approved R5 local finger correction on its own channel."""
from recipe import *
def matrix(a):return (wts@a[:,:3].reshape(-1,12)).reshape(-1,3,4)
def solve(m,offset):
    J=m[:,:,:3];jt=J.transpose(0,2,1)
    return np.linalg.solve(jt@J+.0008*np.eye(3),mv(jt,offset)[...,None])[:,:,0]
def residual(b):
    m=matrix(b@convert)
    n=matrix(b@inv(bind))
    return solve(m,mv(n[:,:,:3],ref)+n[:,:,3]-mv(m[:,:,:3],RAW)-m[:,:,3])
def night():
    base=residual(take('idle')['bones'][0].astype('d'))
    # All animation channels share the same rest mapping. Fit a compact subspace to joint transitions.
    frames=[];starts={}
    for n in roles.values():
        m,b,flags=sample(n);ids=np.unique(np.r_[np.arange(0,len(b),20 if n.startswith('idle') else 3),len(b)-1])
        start=len(frames)
        for i in ids:frames.append((residual(b[i])-base).ravel().astype('f'))
        starts[n]=(start,len(frames),ids,len(b))
    raw=np.stack(frames)
    vals,v=np.linalg.eigh(raw@raw.T)
    v=np.ascontiguousarray(v[:,::-1][:,:23]);scale=np.maximum(abs(v).max(0),.0001)
    shapes=((v.T@raw)*scale[:,None]).reshape(len(scale),-1,3)
    shapes[norm(shapes)<.001]=0
    d=np.load(approved/'V9_Index.npz');ids=d['zone']
    delta=np.zeros_like(RAW);a=take('inspect')['bones'][156].astype('d')
    delta[ids]=mv(matrix(a@inv(bind))[ids,:,:3],d['delta'])
    finger=solve(matrix(a@convert),delta)
    curves={}
    for n,(i,j,t,count) in starts.items():
        x=take(n);u=x['index_weight'] if 'index_weight'in x else np.zeros(count)
        curves[n]=np.stack([np.interp(np.arange(count),t,col) for col in (v[i:j]/scale).T]+[u],1)
    np.savez(job/'Basis.npz',base=RAW+base,shapes=np.concatenate((shapes,finger[None])),**curves)
    print('V9',len(frames),flush=True)
def desert():
    # Append a local residual only. Original R12 rest, channels 0..63 and all non-inspection animations stay intact.
    target=job/'DE13';(target/'Single').mkdir(exist_ok=True,parents=True)
    for name in ('Mesh.npz','rig.npz'):shutil.copy2(donors/name,target/name)
    d=np.load(eagle13/'V9_Index_R13.npz');idx=d['zone']
    basis=np.load(donors/'Basis.npz');b=eagle()['bones'][::3].astype('d')
    data=eagle()['p'][::3].copy();p=d['coords']
    for i,k in enumerate(d['ids']):
        if k%3:continue
        a=matrix(b[k//3]@inv(bind))[idx]
        data[k//3,idx]=mv(a[:,:,:3],p[i])+a[:,:,3]
    now=basis['base'][idx]+np.einsum('fi,ijk->fjk',basis['inspect'],basis['shapes'][:,idx],optimize=True)
    raw=[]
    for j,y in enumerate(b):
        a=matrix(y@convert)[idx]
        raw.append(solve(a,data[j,idx]-mv(a[:,:,:3],now[j])-a[:,:,3]).ravel())
    raw=np.stack(raw)
    _,v=np.linalg.eigh(raw@raw.T);v=v[:,::-1][:,:10];scale=abs(v).max(0)
    more=np.zeros((10,len(RAW),3),'f');more[:,idx]=((v.T@raw)*scale[:,None]).reshape(10,len(idx),3)
    np.savez(target/'Basis.npz',shapes=np.vstack([basis['shapes'],more]))
    for key0 in ['inspect','inspect_empty']:
        clip=np.load(donors/'Single'/(key0+'.npz'))
        np.savez(target/'Single'/(key0+'.npz'),channels=clip['channels'],fps=clip['fps'],weights=np.hstack((clip['weights'],v/scale)))
    print('DE13',len(b),flush=True)
if __name__=='__main__':desert();night()
