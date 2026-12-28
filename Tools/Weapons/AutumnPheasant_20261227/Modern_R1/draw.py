"""R1 exterior projection. Reflected artwork axes, fixed R1 scale and depth-resolved contours."""
from layout import *
from types import SimpleNamespace
import numpy as np
sys.path.insert(0,str(HERE.parents[1]/'Lockwood300_Ortho_20261227'))
from projection import CAMERAS,edges,visible,raster
import plate as r1
data=np.load(GEO/'project.npz')
keys=[s[:-2] for s in data.keys() if s.endswith('_p')]
parts=[]
for k in keys:
    parts.append(SimpleNamespace(key=k,p=data[k+'_p']*[-1,-1,1],n=data[k+'_n']*[-1,-1,1],tri=data[k+'_tri'].astype(np.int32)))
def draw(view,cam,dpi=7900):
    ext=np.max(np.abs(np.vstack([p.p for p in parts])@cam.T),0)[:2]
    w,h=(np.ceil(ext*dpi).astype(int)+10)*2
    middle=np.array([w//2,h//2,0])
    ids=np.full((h,w),-1,np.int32);depth=np.full((h,w),-1e9,np.float32)
    start=0;maps=[]
    for obj in parts:
        vs=obj.p@cam.T*dpi+middle
        raster(vs,obj.tri,ids,depth,start)
        maps.append((obj,start,vs));start+=len(obj.tri)
    paths=[]
    for obj,start,vs in maps:
        for a,b,kind in edges(obj,cam):
            v,u=vs[a],vs[b]
            for l,r in visible(depth,ids,start,start+len(obj.tri),v,u):
                pos=(v[None,:2]+np.array([[l],[r]])*(u-v)[None,:2]-middle[None,:2])/dpi
                paths.append((obj.key,int(kind),*np.round(pos.flatten(),7).tolist()))
    print(view,len(paths),flush=True)
    (GEO/(view+'.json')).write_text(json.dumps(paths,separators=(',',':')))
    return paths
views={view:draw(view,cam) for view,cam in CAMERAS.items()}
r1.CAD=OUT/'CAD';r1.CAD.mkdir(exist_ok=True)
r1.PARTS=keys
r1.LAYERS={'barrel':5,'grip':34,'forend':34,'receiver':7,'frame':8,'details':32,'pad':9,'inlay':42,'comb':30,'optic':4,'device':6}
# Leave sufficient headroom for the RD01 sight and the tactical saddle.
r1.VIEWS={'top':(3000,531),'side':(3000,1376),'front':(394,1376)}
cad=r1.vector_data(views)
r1.dxf(cad)
(r1.CAD/'LW300_R1.dxf').replace(r1.CAD/'725_X.dxf')
r1.svg(cad)
for name in ('side','front','top','all'):
    f=r1.CAD/('LW300_'+name+'.svg')
    old=f.read_text(encoding='utf8')
    import re
    box={'side':(720,711,4560,1125),'top':(720,345,4560,365),'front':(224,711,340,1125),'all':(140,336,5180,1520)}[name]
    xml=re.sub(r'width="[0-9]+" height="[0-9]+" viewBox="[^"]+"',f'width="{box[2]}" height="{box[3]}" viewBox="{" ".join(map(str,box))}"',old,1)
    xml=xml.replace('Lockwood 300 / R1','725 X / Modern R1')
    f.write_text(xml,encoding='utf8')
    f.replace(r1.CAD/f'725_X_{name}.svg')
