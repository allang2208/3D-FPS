"""Integrate three lightweight flight tracks into the 10-action GLB.
Share the template mesh and its PBR material across all three shots. No external paths."""
import json,struct,os
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
w=Path(os.environ['DN_WORK']);e=w/'Export';a=w/'Author'
def get(name):
    with (e/(name+'.glb')).open('rb') as f:
        _,_,_,length,_=struct.unpack('<5I',f.read(20))
        obj=json.loads(f.read(length))
        nb,_=struct.unpack('<2I',f.read(8));buf=bytearray(f.read(nb))
        return obj,buf
doc,buf=get('DrownedNun_Chalice_R10')
fx,blob=get('SpringLance_R10')
events=json.loads((a/'ReleaseEvents.json').read_text())['events']
root=doc['scenes'][doc['scene']]['nodes']
vo=next(k for k in doc['animations'] if k['name']=='A_DrownedNun_Volley')
def pad():buf.extend(b'\0'*(-len(buf)%4))
pad()
start=len(buf)
base_view=len(doc['bufferViews']);base_acc=len(doc['accessors']);base_mat=len(doc['materials'])
for view in fx['bufferViews']:
    view['byteOffset']=view.get('byteOffset',0)+start;doc['bufferViews'].append(view)
for ac in fx['accessors']:
    ac['bufferView']+=base_view;doc['accessors'].append(ac)
buf.extend(blob);doc['materials'].extend(fx['materials'])
for ext in fx.get('extensionsUsed',[]):
    if ext not in doc['extensionsUsed']:doc['extensionsUsed'].append(ext)
m=fx['meshes'][0]
for prim in m['primitives']:
    prim['indices']+=base_acc;prim['material']+=base_mat
    for key in prim['attributes']:prim['attributes'][key]+=base_acc
mesh=len(doc['meshes']);doc['meshes'].append(m)
def channel(values,kind):
    arr=np.ascontiguousarray(values,dtype='<f4');pad()
    view=dict(buffer=0,byteOffset=len(buf),byteLength=arr.nbytes)
    ac=dict(componentType=5126,type=kind,bufferView=len(doc['bufferViews']),count=len(arr))
    if kind=='SCALAR':ac.update(min=[float(arr.min())],max=[float(arr.max())])
    doc['bufferViews'].append(view);buf.extend(arr.tobytes())
    doc['accessors'].append(ac);return len(doc['accessors'])-1
def add(clip,node,key,times,values):
    clip['channels'].append(dict(sampler=len(clip['samplers']),target=dict(node=node,path=key)))
    clip['samplers'].append(dict(input=times,output=values,interpolation='LINEAR'))
T=np.arange(187,dtype=float)/60.
ticks=channel(T,'SCALAR');zero_time=channel([0.],'SCALAR')
zero=channel([[0.,0.,0.]],'VEC3')
def xyz(p):return np.array([p[0],p[2],-p[1]])
for ev in events:
    tip=xyz(ev['origin_m']);axis=xyz(ev['direction'])
    x=np.cross([0,1,0],axis);x/=np.linalg.norm(x);y=np.cross(axis,x)
    orient=Rotation.from_matrix(np.stack([x,y,axis],1))
    k=len(doc['nodes']);root.append(k)
    doc['nodes'].append(dict(name='Lance_%02d'%ev['index'],mesh=mesh,scale=[0.,0.,0.],extras=ev))
    age=np.maximum(0.,T-ev['sec']);dist=np.minimum(12.6,age*ev['speed_mps'])
    presence=np.minimum(np.clip(dist/.16,0.,1.),np.clip(12.6-dist,0.,1.))
    thickness=presence*(1.17 if ev['index']==3 else 1.)
    scale=np.stack([thickness,thickness,presence*np.minimum(dist,ev['length_m'])/1.72],1)
    quat=(orient*Rotation.from_euler('z',(age*6.+ev['index']*.89)[:,None])).as_quat()
    add(vo,k,'translation',ticks,channel(tip+axis*dist[:,None],'VEC3'))
    add(vo,k,'rotation',ticks,channel(quat,'VEC4'))
    add(vo,k,'scale',ticks,channel(scale,'VEC3'))
    for clip in doc['animations']:
        if clip is not vo:add(clip,k,'scale',zero_time,zero)
vo['extras']={'events':events,'mode':'Preview, not gameplay collision.'}
pad();doc['buffers'][0]['byteLength']=len(buf)
meta=json.dumps(doc,ensure_ascii=False,separators=(',',':')).encode('utf8');meta+=b' '*(-len(meta)%4)
with (e/'DrownedNun_Volley_R10.glb').open('wb') as f:
    f.write(struct.pack('<5I',0x46546c67,2,len(meta)+len(buf)+28,len(meta),0x4e4f534a));f.write(meta)
    f.write(struct.pack('<2I',len(buf),0x004e4942));f.write(buf)
print('Actor GLB',len(doc['animations']),'actions,',len(events),'release tracks')
