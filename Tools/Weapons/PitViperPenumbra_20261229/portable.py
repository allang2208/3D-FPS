"""Portable LOD0 game prop with embedded PBR, independent of Blender and Windows fonts."""
from pathlib import Path
import json,struct,sys,zlib
import numpy as np
root=Path(sys.argv[sys.argv.index('--')+1])
base=root/'GameMesh'
revision=next((v for v in ('R4','R3','R2') if root.name.startswith('Model_'+v)),'R1')
parts=json.loads((base/'parts.json').read_text())
spans=json.loads((base/'ranges.json').read_text())
doc={'asset':{'version':'2.0','generator':f'FPSGAME / DEB-01 {revision}',
              'copyright':'D_U, Low Poly TTI JW4 Pit Viper 2011. CC BY 4.0. Surface and silhouette adaptations by FPSGAME.',
              'extras':dict(source='https://sketchfab.com/3d-models/low-poly-tti-jw4-pit-viper-2011-2daaf7fe78604ee7941a4ad5fd4d0153',
                            license='https://creativecommons.org/licenses/by/4.0/')},
     'scenes':[{'name':f'DEB-01  /  {revision}','nodes':[]}],'scene':0,'nodes':[],'meshes':[],
     'materials':[],'images':[],'textures':[],'bufferViews':[],'accessors':[]}
blob=bytearray()
def block(buf,target=0):
    view=dict(buffer=0,byteOffset=len(blob),byteLength=len(buf))
    if target:view['target']=target
    doc['bufferViews'].append(view)
    blob.extend(buf);blob.extend(bytes((-len(blob))%4))
    return len(doc['bufferViews'])-1
def attr(data,field):
    idx=field=='INDEX'
    record=dict(bufferView=block(data.astype('<u4' if idx else '<f4').tobytes(),34963 if idx else 34962),
                componentType=5125 if idx else 5126,count=len(data),type='SCALAR' if idx else 'VEC'+str(data.shape[1]))
    if field=='POSITION':record.update(min=data.min(0).tolist(),max=data.max(0).tolist())
    doc['accessors'].append(record)
    return len(doc['accessors'])-1
def chunk(typ,data):
    return struct.pack('>I',len(data))+typ+data+struct.pack('>I',zlib.crc32(typ+data))
def texture(key):
    name='T_DEB01_'+key
    raw=(root/'Textures'/(name+'.tga')).read_bytes()
    w,h=struct.unpack_from('<HH',raw,12)
    pixels=np.frombuffer(raw,np.uint8,offset=18).reshape(h,w,3)[::-1,:,::-1].copy()
    if key=='N':pixels[:,:,1]=255-pixels[:,:,1]
    # PNG Sub filtering on RGB triplets.
    pixels[:,1:]-=pixels[:,:-1].copy()
    rows=np.zeros((h,1+3*w),np.uint8);rows[:,0]=1;rows[:,1:]=pixels.reshape(h,-1)
    png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(rows.tobytes(),3))+chunk(b'IEND',b'')
    doc['images'].append(dict(bufferView=block(png),mimeType='image/png',name=name))
    doc['textures'].append(dict(source=len(doc['images'])-1))
for channel in ('BC','ORM','N'):texture(channel)
for name in ('Ceramic','Face','Magazine','Grip'):
    doc['materials'].append(dict(name='DEB01 / '+name,pbrMetallicRoughness=dict(baseColorTexture=dict(index=0),
                  metallicRoughnessTexture=dict(index=1)),normalTexture=dict(index=2),occlusionTexture=dict(index=1)))
with np.load(base/'DEB01_LOD0.npz') as mesh:
    coords=mesh['pos'][:,[1,2,0]]
    coords=(coords-[ -43.24,-34.43,0])/1000
    faces=mesh['tri'];normals=mesh['norm'][:,:,[1,2,0]]
    uv=mesh['uv'].reshape(-1,3,2);uv[:,:,1]=1.-uv[:,:,1]
    occ=mesh['occlusion']
groups={}
for name,(a,b) in spans.items():
    group=parts[name]['bone'],parts[name]['slot']
    groups.setdefault(group,[]).extend(range(a,b))
for (bone,si),ids in groups.items():
    vs=faces[ids].reshape(-1)
    values=np.column_stack([coords[vs],normals[ids].reshape(-1,3),uv[ids].reshape(-1,2),np.repeat(occ[vs,None],3,axis=1)])
    values,remap=np.unique(values.astype('f'),axis=0,return_inverse=True)
    attrs={name:attr(values[:,i:j],name) for name,i,j in [('POSITION',0,3),('NORMAL',3,6),('TEXCOORD_0',6,8),('COLOR_0',8,11)]}
    label=bone+' / '+doc['materials'][si]['name']
    doc['scenes'][0]['nodes'].append(len(doc['nodes']))
    doc['nodes'].append(dict(name=label,mesh=len(doc['meshes'])))
    doc['meshes'].append(dict(name=label,primitives=[dict(attributes=attrs,indices=attr(remap.reshape(-1),'INDEX'),material=si)]))
doc['buffers']=[dict(byteLength=len(blob))]
header=json.dumps(doc,separators=(',',':')).encode()
header+=b' '*((-len(header))%4)
dest=base/f'PitViper2011_DEB01_{revision}.glb'
with dest.open('wb') as f:
    f.write(struct.pack('<4sIII4s',b'glTF',2,28+len(header)+len(blob),len(header),b'JSON'))
    f.write(header);f.write(struct.pack('<I4s',len(blob),b'BIN\0'));f.write(blob)
print('DEB01 GLB',dest,len(blob),flush=True)
