from base import *
import numpy as np
dest=work/'SleeveR1/Pattern'
d=read(dest/'CuttingBoard.json')
form=read(dest.parent/'measure.json')
coord=read(dest/'Coord.json')
x=np.array(d['state']['x']);placed=np.zeros_like(x)
uv=np.full_like(x,-1)
ops=[]
for i,(name,p) in enumerate(coord.items()):
    a,b=p['offset']
    mask=(x[:,0]>=a-.00001)&(x[:,0]<a+.2)&(x[:,1]<=b+.00001)&(x[:,1]>b-.7)
    u=x[mask,0]-a;v=b-x[mask,1]
    width=np.interp(v,p['h'],p['w'])
    s=np.clip((u-max(p['w'])*.5)/width+.5,0.,1.)
    angle=(p['number']+s*.974+.013)*np.pi*.5
    spec=form[p['label']]
    radius=np.interp(v,p['h'],spec['outer'])*.01
    placed[mask]=np.stack([p['axis']+radius*np.cos(angle),1.-v,radius*np.sin(angle)],1)
    uv[mask]=np.stack([np.full(len(v),i//4),v/p['h'][-1],(p['number']+s)*.25],1)
    for height in [.004,p['h'][-1]-.004]:
        ops.append(dict(tool='pin',piece=name,action='add',at_cm=[max(p['w'])*50,height*100],radius_cm=1.65))
assert (uv[:,0]>=0).all()
d['state'].update(x=placed.tolist(),v=np.zeros_like(placed).tolist())
save(dest/'Placed.json',d)
np.savez_compressed(dest/'PanelMap.npz',rest=placed,uv=uv)
ops.extend([dict(tool='simulate',seconds=1.2,until_settled=True),dict(tool='save_project',name='Sleeve.fcraft'),dict(tool='export_garment',format='obj',name='Sewn')])
save(dest/'SewOps.json',ops)
