"""Recover R4's working inputs from the R3 authored hand animation."""
import shutil
from field import out, O, step, heights, np, edt, gaussian_filter
r3=out.parent/'DE50XViewStudy_R3_20261216'
for fn in ('bind.npz','R3.npy'):
    if not (out/fn).exists():shutil.copyfile(r3/fn,out/fn)
s=np.load(r3/'motion.npz')
f=76
x=(s['pos'][f]-s['off'][f])@s['rot'][f]
indices=s['faces']
t=indices[s['sideR'][indices].all(axis=1)]
inside=heights((x-O)/step,t).cumsum(0)>0
d=edt(~inside).astype('f')-edt(inside).astype('f')
np.save(out/'IdleShadow.npy',gaussian_filter((d-.5*np.sign(d))*step,1.25))
