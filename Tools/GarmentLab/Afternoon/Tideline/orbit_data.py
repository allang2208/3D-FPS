"""Offline selection asset. Store the same two skinned meshes and GPU material mip levels.
Each payload is a local binary array. No external library, API or network connection."""
import sys,base64,zlib
from studio import *
def packed(array):
    raw=array if isinstance(array,bytes) else array.tobytes()
    return base64.b64encode(zlib.compress(raw,4)).decode('ascii')
models=[]
for path,offset in [(clothes/'Game/Traveler.json',0),(day/'Game/Hood.json',4)]:
    d=json.loads(path.read_bytes())
    p=np.array(d['positions'],dtype='<f4')
    n=np.array(d['normals'],dtype='<f4')
    uv=np.array(d['uv'],dtype='<f4')
    v=np.zeros((len(p),8,2),'<f4')
    for i,row in enumerate(d['weights']):v[i,:len(row)]=row
    m=np.asarray(d.get('motion',np.zeros(len(p))),'<f4')/255.
    vertices=np.column_stack([p,n,uv,v[:,:,0],v[:,:,1],m]).astype('<f4')
    tri=np.asarray(d['triangles'],dtype='<u4')
    slots=np.asarray(d['slots'])+offset
    groups=[dict(slot=int(j),count=int((slots==j).sum())*3) for j in sorted(np.unique(slots))]
    models.append(dict(vertices=packed(vertices),triangles=packed(tri[np.argsort(slots,kind='stable')]),groups=groups))
textures={}
for k in (0,1,2,4,6):
    arr=[]
    for j,q in enumerate(materials[k][:1 if k==6 else 3]):
        level=0
        while (q.size[0]>>level)>(1024 if j==0 else 512):level+=1
        arr.append(dict(w=q.size[0]>>level,h=q.size[1]>>level,pixels=packed(q.read(level=level,alignment=1))))
    textures[str(k)]=arr
poses=[]
for take in globals().get('take_paths',range(1,5)):
    if isinstance(take,Path):
        with np.load(take) as capture:T,b=capture['matrices'],capture['carry']
    else:
        T,b,P=sequence(take)
    poses.append(packed(np.concatenate([T,b[:,None,:,:]],axis=1).astype('<f4')))
def es(filename):
    return file(filename).replace('#version 330','#version 300 es\nprecision highp float;\nprecision highp int;\nprecision highp sampler2D;\nprecision highp sampler2DShadow;')
pkg=dict(models=models,textures=textures,poses=poses,count=len(bones)+1,vs=es('skin.vert'),fs=es('studio.frag'),floor=es('ground.frag'))
(out:=root/'Tide_3d.js').write_text('window.TideScene='+json.dumps(pkg,separators=(',',':'))+';','utf8')
print('Packed',out.name,out.stat().st_size)
