"""Generate the exact per-viewmodel deltas for future native Blender exports."""
from verify import *
model=np.load(R/'Master/M4_native.npz')
for k in ['3300f11c5d3e','8169cac2fbe0','3b9bbfcca18b']:
    mesh=Mesh(k);v,t,n,uv,mats,morph,_=unpack(mesh)
    assert len(v)==len(model['p']) and np.allclose(model['uv'][:,:,0],uv,atol=1e-6)
    data={'p':v['p']}
    for name,(idx,d) in morph.items():
        delta=np.zeros_like(v['p']);delta[idx]=d;data[name]=delta
    np.savez_compressed(R/'Master'/(k+'.npz'),**data)
    print(k,len(morph))
