import numpy as np,os,json
from pathlib import Path
d=Path(os.environ['DN_WORK'])/'Pattern'
read=lambda f:json.loads((d/f).read_bytes())
board=read('CuttingBoard.json');panels=read('Coord.json')
x=np.array(board['state']['x']);out=x*0;mapping=np.full_like(x,-1)
ops=[]
for name,p in panels.items():
    x0,y0=p['offset']
    m=(x[:,0]>=x0-.00001)&(x[:,0]<x0+.46)&(x[:,1]<=y0+.00001)&(x[:,1]>y0-1.54)
    u=x[m,0]-x0;v=y0-x[m,1]
    w=np.interp(v,p['h'],p['w']);r=np.interp(v,p['h'],p['r'])
    frac=np.clip((u-max(p['w'])*.5)/w+.5,0.,1.)
    angle=(p['number']+frac*.98+.01)*np.pi*2*(1.-p['gap'])/p['panels']
    drop=np.interp(v,p['h'],p['vertical'])
    out[m]=np.stack([p['axis']+r*np.cos(angle),1.5-drop,r*np.sin(angle)],1)
    mapping[m]=np.stack([np.full(len(v),p['piece']),v/p['h'][-1],(p['number']+frac)/p['panels']],1)
    for height in [.005,p['h'][-1]-.005]:
        ops.append(dict(tool='pin',piece=name,action='add',at_cm=[max(p['w'])*50,height*100],radius_cm=1.75))
    if p['name'] in ('Tunic','Coat'):
        for side in (-1,1):
            ops.append(dict(tool='pin',piece=name,action='add',at_cm=[(max(p['w'])+side*p['w'][-1]*.95)*50,p['h'][-1]*100-.4],radius_cm=1.95))
if np.any(mapping[:,0]<0): raise RuntimeError('Unplaced garment sections')
board['state'].update(x=out.tolist(),v=np.zeros_like(out).tolist())
(d/'Placed.json').write_text(json.dumps(board),'utf8')
np.savez_compressed(d/'mapping.npz',rest=out,uv=mapping)
ops.extend([dict(tool='simulate',seconds=2.50,until_settled=True),dict(tool='save_project',name='Afternoon.fcraft'),dict(tool='export_garment',format='obj',name='Sewn')])
(d/'SewOps.json').write_text(json.dumps(ops),'utf8')
print('placed',len(x))
