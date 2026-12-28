"""FBX source-to-catalog fit, doorway and support measurements, cm."""
import math,sys,types,json,os
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root/'SourceAssets/FacilityHillsFinish20261201/BlackoutR9'))
from batch import *
from design import *
pkg=types.ModuleType("fbx")
pkg.__path__=['E:/Program Files/Blender Foundation/Blender 5.1/5.1/scripts/addons_core/io_scene_fbx']
sys.modules['fbx']=pkg
from fbx.parse_fbx import parse
from functools import lru_cache
def sub(el,k):return next(v for v in el.elems if v.id==k.encode())
def coords(p):
    doc,_=parse(str(p))
    obj=sub(doc,'Objects')
    geom=sub(obj,'Geometry')
    data=sub(sub(obj,'Model'),'Properties70')
    props={v.props[0]:np.array(v.props[4:]) for v in data.elems}
    scale=props.get(b'Lcl Scaling',np.ones(3)); pos=props.get(b'Lcl Translation',np.zeros(3))
    v=np.array(sub(geom,'Vertices').props[0]).reshape(-1,3)
    return (v*scale+pos)*np.array([1,-1,1])
def box(v):return np.round([v.min(0),v.max(0)],4)
def analyze(c,folder,kitfiles):
    m={x['id']:x for x in c['modules']}
    stats=Counter();errors=defaultdict(list);clips=[];spans=[];bases={}
    for key,r in read(BATCH/'components.json').items():
        if not isinstance(r,dict):continue
        v=coords(SRC/'TangentExchange'/(key+'.fbx'))
        bounds=box(v)
        delta=abs(bounds-np.array(r['bounds'])).max()
        stats['components']+=1
        if not np.isfinite(v).all() or delta>2:errors['source'].append([key,delta,bounds.tolist(),r['bounds']])
        bases[r['path'].split('/')[-1]]=bounds
    @lru_cache(None)
    def kit(key):
        p=kitfiles/(key+'.fbx')
        return coords(p if p.exists() else SRC/'Meshes'/(key+'.fbx'))
    for name,row in m.items():
        if not name.startswith('B9_'):continue
        stats['transfer_rooms']+=1
        z=row['zone'];k=int(name[-1])-1
        L,H,D,W,side,A,B=profile(z,k)
        H=row['max'][2]-20
        for p in row['parts']:
            tag=p['id'].split('.')[-1]
            key=p['mesh'].split('/')[-1].split('.')[0]
            cs=math.cos(math.radians(p['yaw']));sn=math.sin(math.radians(p['yaw']))
            v=(kit(key)*p['scale'])@np.array([[cs,sn,0],[-sn,cs,0],[0,0,1]])+p['position']
            lo,hi=box(v);x,y,h=p['position']
            if not np.isfinite(v).all():errors['finite'].append([name,tag])
            if tag=='Structure':
                for X,Z in [(0,0),(L,D)]:
                    rim=v[(abs(v[:,0]-X)<1.)&(abs(v[:,1])<200)&(abs(v[:,2]-Z)<2)]
                    if not len(rim):errors['rim'].append([name,X,Z,lo.tolist(),hi.tolist()])
                continue
            if tag=='Fittings':continue
            floor=0 if x<=A else D if x>=B else D*(x-A)/(B-A)
            if hi[2]>H+1:errors['ceiling'].append([name,tag,hi[2]-H])
            if 'Cage' in tag or tag.startswith('Luminaire'):
                if abs(hi[2]-H)>1:errors['fixture'].append([name,tag,hi[2]-H])
                continue
            cell=row['cells'][1 if x<A else 3]
            inner=(cell['max'][1]-20) if y>0 else (-cell['min'][1]-20)
            gap=inner-(hi[1] if y>0 else -lo[1])
            if tag.startswith('Bay'):
                stats['machines']+=1
                if abs(lo[2]-floor)>.15:errors['feet'].append([name,tag,lo[2]-floor])
                if gap<0 or lo[0]<cell['min'][0]+20 or hi[0]>cell['max'][0]-20:errors['machine'].append([name,tag,gap,lo[0]-cell['min'][0],cell['max'][0]-hi[0]])
            else:
                stats['wall_mounts']+=1
                if gap>0.25 or gap< -2.1:errors['wall'].append([name,tag,gap])
                if hi[2]>H-56.1:errors['header'].append([name,tag,hi[2]-(H-56.)])
                if lo[2]<floor+111.8:errors['rail'].append([name,tag,lo[2]-floor])
        for a in row['anchors']:
            if not a['role'].startswith(('E_Spawn','E_Flank')):continue
            x,y,h=a['position'];floor=0 if x<=A else D if x>=B else D*(x-A)/(B-A)
            if abs(h-floor)>.01 or H-h<210 or abs(y)>190:errors['spawn'].append([name,x,y,h])
            stats['spawn_pads']+=1
    print(stats,{k:len(v) for k,v in errors.items()})
    write(folder/'geometry.json',dict(counts=stats,issues=errors,bounds={k:v.tolist() for k,v in bases.items()}))
if __name__=='__main__':
    label=sys.argv[1]
    a=ROOT/'Saved/FacilityR10'/label
    analyze(read(a/'snapshot.json'),a,Path(sys.argv[2]) if len(sys.argv)>2 else SRC/'Meshes')
