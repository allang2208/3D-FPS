"""Prepare native authoring data for Blender without replacing the earlier edition."""
from derive import *
from verify import unpack
v,t,n,uv,mats,morph,_=unpack(base)
# Preserve the neutral editable mesh. A final 27-vertex sliver correction
# belongs to the M4 export only and must not migrate to every other weapon.
neutral=derive(base)[0]
delta=W/'slivers'/(base.k+'.npy')
if delta.is_file():
    corrected=neutral+np.load(delta)
    if not np.array_equal(corrected.astype(v['p'].dtype),v['p']):
        raise ValueError('Unexpected M4 hand offset, refresh the profile before packing')
    v['p']=neutral
mapped,region,aux,_,_,_,_=atlas()
keys=list(cor)
pk=R/'Master/M4_native.npz'
out=dict(p=v['p'],tri=t,normal=n,region=region,uv=aux,bone=base.names[v['bone']],weight=v['w'])
for key in keys:
    ids,d=morph[key];delta=np.zeros_like(base.p);delta[ids]=d;out[key]=delta
np.savez_compressed(pk,**out)
print(pk,region.shape)
