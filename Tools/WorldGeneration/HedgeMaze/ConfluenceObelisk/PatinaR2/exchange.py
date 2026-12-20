"""Create the portable assembly with the same calibrated images, split normals and component axes."""
from pathlib import Path
import numpy as np,json,cv2,sys,struct
cache=Path(sys.argv[1]);src=Path(sys.argv[2])
spec=json.loads((src/'Assembly.json').read_text())
doc=dict(asset=dict(version='2.0',generator='FPSGAME / Confluence Obelisk · Patina R2'),scene=0,scenes=[dict(nodes=[])],
    nodes=[],meshes=[],accessors=[],bufferViews=[],materials=[],textures=[],images=[],
    extensionsUsed=['KHR_materials_transmission','KHR_materials_ior'])
buf=bytearray()
def add(key,v):
    doc[key].append(v);return len(doc[key])-1
def data(bytes_,kind=None):
    if len(buf)%4:buf.extend(b'\0'*(4-len(buf)%4))
    item=dict(buffer=0,byteOffset=len(buf),byteLength=len(bytes_))
    if kind:item['target']=kind
    buf.extend(bytes_)
    return add('bufferViews',item)
def accessor(q,ispos=False,index=False):
    v=np.ascontiguousarray(q,dtype='<u4' if index else '<f4')
    typ='SCALAR' if index else 'VEC'+str(v.shape[1])
    desc=dict(bufferView=data(v.tobytes(),34963 if index else 34962),componentType=5125 if index else 5126,count=len(v),type=typ)
    if ispos:desc.update(min=v.min(0).tolist(),max=v.max(0).tolist())
    return add('accessors',desc)
textureIds={}
def tex(sheet,key,alpha=False):
    name='T_HC_'+sheet+'_'+key
    file=src/'Textures'/sheet/(name+'.png')
    if alpha:name+='_Silk'
    if name not in textureIds:
        if alpha:
            col=cv2.imread(str(file));opacity=cv2.imread(str(file.with_name('T_HC_Relic_Opacity.png')),0)
            png=cv2.imencode('.png',np.dstack((col,opacity)),[cv2.IMWRITE_PNG_COMPRESSION,3])[1].tobytes()
        else:png=file.read_bytes()
        im=add('images',dict(name=name,mimeType='image/png',bufferView=data(png)))
        textureIds[name]=add('textures',dict(name=name,source=im))
    return dict(index=textureIds[name])
materials={}
for k in ('Shaft','Plinth','Bronze','Glass','Silk'):
    name='M_HC_'+k
    sheet='Relic' if k in ['Glass','Silk'] else k
    pbr=dict(baseColorTexture=tex(sheet,'BaseColor',k=='Silk'),metallicRoughnessTexture=tex(sheet,'ORM'))
    m=dict(name=name,pbrMetallicRoughness=pbr,normalTexture=tex(sheet,'NormalGL'),
           occlusionTexture=dict(**tex(sheet,'ORM'),strength=.75))
    if k=='Silk':m.update(doubleSided=True,alphaMode='MASK',alphaCutoff=.5)
    if k=='Glass':
        m.update(emissiveFactor=[.65]*3,emissiveTexture=tex(sheet,'Emissive'),
          extensions=dict(KHR_materials_transmission=dict(transmissionFactor=1.,transmissionTexture=tex(sheet,'Transmission')),
                          KHR_materials_ior=dict(ior=1.493)))
    materials[name]=add('materials',m)
def conv(q):
    return np.stack((-q[...,1],q[...,2],-q[...,0]),axis=-1)
for key,group in spec['parts'].items():
    mesh=np.load(cache/(key+'.npz'))
    pos=conv(mesh['P'])*.01;normal=conv(mesh['N']);tang=conv(mesh['T'])
    tangent=np.column_stack((tang,mesh['S']))
    uv=mesh['A'].copy();uv[:,1]=1.-uv[:,1]
    secondary=mesh['B'].copy();secondary[:,1]=1.-secondary[:,1]
    prim=[]
    for i,name in enumerate(group['slots']):
        sel=np.repeat(mesh['id']==i,3)
        stream=np.hstack((pos[sel],normal[sel],tangent[sel],uv[sel],secondary[sel]))
        unique,mapping=np.unique(stream,axis=0,return_inverse=True)
        attrs=dict(POSITION=accessor(unique[:,:3],True),NORMAL=accessor(unique[:,3:6]),TANGENT=accessor(unique[:,6:10]),
                   TEXCOORD_0=accessor(unique[:,10:12]),TEXCOORD_1=accessor(unique[:,12:14]))
        prim.append(dict(attributes=attrs,indices=accessor(mapping.flatten(),index=True),material=materials[name]))
    handle=add('meshes',dict(name=group['mesh'],primitives=prim))
    tr=conv(np.array(group['assembly_blender_cm']))*.01
    node=add('nodes',dict(mesh=handle,name=group['mesh'],translation=tr.tolist()))
    doc['scenes'][0]['nodes'].append(node)
if len(buf)%4:buf.extend(b'\0'*(4-len(buf)%4))
doc['buffers']=[dict(byteLength=len(buf))]
head=json.dumps(doc,ensure_ascii=False,separators=(',',':')).encode('utf8')
head+=b' '*((-len(head))%4)
length=28+len(head)+len(buf)
with (src/'Export/HC_SplitHalo_Patina_R2.glb').open('wb') as out:
    out.write(struct.pack('<4sIII4s',b'glTF',2,length,len(head),b'JSON'));out.write(head)
    out.write(struct.pack('<I4s',len(buf),b'BIN\x00'));out.write(buf)
print('Portable GLB',length,'bytes')
