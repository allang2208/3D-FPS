from contacts import *
inv=cKDTree(np.load(src/'Mesh.npz')['raw'])
remap=inv.query(inv.data*[-1,1,1])[1]
sh=np.load(src/'Basis.npz')['shapes']
np.savez(job/'mirrored.npz',deltas=sh[:,remap]*[-1,1,1],index=remap)
out=job/'Export';out.mkdir(exist_ok=True)
c={}
for x in (src/'Single').glob('*.npz'):
    data=np.load(x)
    c[x.stem]=dict(fps=int(data['fps']),weights=data['weights'].round(6).tolist())
(out/'curves.json').write_text(json.dumps(c,separators=(',',':')))
