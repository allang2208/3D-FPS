"""Rebind the solved V9 surfaces, then reduce the pre-skin residuals to signed morph channels."""
from recipe import *
def reduce():
    # The project wardrobe shares the original V9 rest, not the preview contact bind.
    frames=[];sources={};at=0
    for n in names_map:
        m,b,p=sample(n)
        if n=='idle':b=b[0:1];p=p[0:1]
        start=at
        for transforms,v in zip(b,p):
            a=transforms@chain
            mix=(wts@a[:,:3].reshape(-1,12)).reshape(-1,3,4)
            J=mix[:,:,:3]
            offset=v-mv(J,RAW)-mix[:,:,3]
            jt=J.transpose(0,2,1)
            # Regularize only the almost singular soft-tissue joins.
            correction=np.linalg.solve(jt@J+.0025*np.eye(3),mv(jt,offset)[...,None])[:,:,0]
            frames.append(correction.ravel().astype('f'));at+=1
        sources[n]=(start,at)
        print(n,start,at,flush=True)
    raw=np.stack(frames)
    base=raw[sources['idle'][0]].copy();raw-=base
    # PCA via the small time/time matrix; a single channel dictionary for every action.
    vals,vectors=np.linalg.eigh(raw@raw.T)
    vectors=np.ascontiguousarray(vectors[:,::-1][:,:64])
    scale=np.maximum(abs(vectors).max(0),.0001)
    channels=vectors/scale
    shapes=(vectors.T@raw)*scale[:,None]
    shapes=shapes.reshape(len(shapes),-1,3)
    shapes[norm(shapes)<.003]=0
    keys={n:channels[i:j] for n,(i,j) in sources.items()}
    np.savez(job/'Basis.npz',base=RAW+base.reshape(-1,3),shapes=shapes,**keys)
    print('basis complete',shapes.shape,flush=True)
if __name__=='__main__':reduce()
