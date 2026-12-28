"""Keep shell roots keyed to the moving clothing panel, retaining a stiff keratin tip."""
from needle import *
def contact_weights():
    for anchor,prefixes in [('Coat',('Scale_',)),('Sleeve_l',('Shell_mantle_l',)),('Sleeve_r',('Shell_mantle_r',))]:
        q,w,N=M.all_layers[anchor]
        ref=q.reshape(-1,3);fields=w.reshape(-1,6,2)
        support=cKDTree(ref)
        bones=np.unique(fields[:,:,0].astype(int));slot=np.zeros(len(M.names),int);slot[bones]=np.arange(len(bones))
        wt=np.zeros((len(fields),len(bones)),dtype='f')
        np.add.at(wt,(np.arange(len(fields))[:,None],slot[fields[:,:,0].astype(int)]),fields[:,:,1])
        for j,(p,W,uv,f,id,tag) in enumerate(M.parts):
            if not tag.startswith(prefixes):continue
            ds,ids=support.query(p,k=6)
            proximity=np.exp(-(ds**2-ds[:,0:1]**2)/.84)
            projected=np.einsum('ij,ijk->ik',proximity,wt[ids])/proximity.sum(1,keepdims=True)
            rigid=np.zeros_like(projected)
            np.add.at(rigid,(np.arange(len(W))[:,None],slot[W[:,:,0].astype(int)]),W[:,:,1])
            # At the armpit there is a soft, reinforced return instead of a locked joint.
            # The outer tip retains a larger share of its plate's centre binding.
            t=np.clip(((uv[:,1]*4.)%1.-.05)/.9,0,1)
            bend=.96 if tag=='Scale_axilla' else .86 if tag.startswith(('Scale_skirt','Scale_haunch')) else .72
            weights=rigid+(projected-rigid)*(bend-.225*t[:,None])
            ids=np.argsort(-weights,axis=1)[:,:8]
            values=np.take_along_axis(weights,ids,axis=1)
            values/=np.maximum(values.sum(1,keepdims=True),1.e-10)
            M.parts[j]=(p,np.stack([bones[ids],values],axis=2),uv,f,id,tag)
