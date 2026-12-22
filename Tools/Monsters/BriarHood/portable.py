"""Bundle both original PBR sets and the three solved takes into one metre-scale glTF 2.0 file."""
from pathlib import Path
import numpy as np,struct,json,sys
from scipy.spatial.transform import Rotation
import trimesh

def build(src,inputs=None,version='R1'):
    if inputs is None:inputs=src/'Inputs'
    data=dict(np.load(src/'Master/BriarHood.npz'))
    doc={'asset':{'version':'2.0','generator':'FPSGAME BriarHood offline rig '+version},'scene':0,'scenes':[{'nodes':[0]}]}
    blob=bytearray()
    def append(section,value):
        items=doc.setdefault(section,[])
        items.append(value)
        return len(items)-1
    def payload(content):
        item={'buffer':0,'byteOffset':len(blob),'byteLength':len(content)}
        blob.extend(content);blob.extend(b'\0'*(-len(blob)%4))
        return append('bufferViews',item)
    def accessor(a,kind='VEC3',ctype=5126,extent=False):
        a=np.asarray(a,dtype={5126:'<f4',5123:'<u2',5125:'<u4'}[ctype])
        entry={'bufferView':payload(a.tobytes()),'componentType':ctype,'count':len(a),'type':kind}
        if extent:
            entry['min']=np.atleast_1d(a.min(axis=0)).tolist();entry['max']=np.atleast_1d(a.max(axis=0)).tolist()
        return append('accessors',entry)
    ids=list(data['keys'])
    parents=[ids.index(parent) if parent else -1 for parent in data['parent']]
    heads=data['heads']; offset=np.array([0,100,0])
    for j,n in enumerate(ids):
        p=parents[j]
        children=[i for i,v in enumerate(parents) if v==j]
        item={'name':str(n),'translation':((heads[j]-(heads[p] if p>=0 else -offset))*.01).tolist()}
        if children:item['children']=children
        append('nodes',item)
    inv=np.tile(np.eye(4),(len(ids),1,1));inv[:,3,:3]=-(heads+offset)*.01
    append('skins',{'name':'BriarHood','joints':list(range(len(ids))),'inverseBindMatrices':accessor(inv,'MAT4'),'skeleton':0})
    for i,name in enumerate(('BriarHood','Shears')):
        by=(inputs/(name+'.glb')).read_bytes()
        length=struct.unpack_from('<I',by,12)[0];meta=json.loads(by[20:20+length]);binary=by[28+length:]
        indices=[]
        for tex in meta['textures']:
            im=meta['images'][tex['source']];view=meta['bufferViews'][im['bufferView']]
            start=view.get('byteOffset',0);content=binary[start:start+view['byteLength']]
            img=append('images',{'mimeType':im['mimeType'],'bufferView':payload(content),'name':name+'_'+str(len(indices))})
            indices.append(append('textures',{'source':img}))
        mat=meta['materials'][0]
        mat['name']='M_'+name
        for layer in (mat,mat['pbrMetallicRoughness']):
            for key,tex in layer.items():
                if key.endswith('Texture') and 'index' in tex:tex['index']=indices[tex['index']]
        append('materials',mat)
        if i==0:
            v,f,uv,j,w=[data[s] for s in ('body','tri','uv','joint','weight')]
        else:
            v,f,uv=[data[s] for s in ('shears','tooltri','tooluv')]
            j=np.zeros((len(v),4),'i');j[:,0]=data['lever']
            w=np.zeros((len(v),4),'f');w[:,0]=1.
        pos=(v+offset)*.01
        _,uniq,mapping=np.unique(np.column_stack([v.round(5),j[:,0] if i else np.zeros(len(v))]),axis=0,return_index=True,return_inverse=True)
        tm=trimesh.Trimesh(pos[uniq],mapping[f],process=False)
        normals=tm.vertex_normals[mapping].copy()
        normals[np.linalg.norm(normals,axis=1)<.5]=[0,1,0]
        st=uv.copy();st[:,1]=1-st[:,1]
        at={'POSITION':accessor(pos,extent=True),'NORMAL':accessor(normals),'TEXCOORD_0':accessor(st,'VEC2'),
            'JOINTS_0':accessor(j,'VEC4',5123),'WEIGHTS_0':accessor(w,'VEC4')}
        mesh=append('meshes',{'name':name,'primitives':[{'attributes':at,'indices':accessor(f.ravel(),'SCALAR',5125),'material':i}]})
        doc['scenes'][0]['nodes'].append(append('nodes',{'name':name,'mesh':mesh,'skin':0}))
    for name in ('Idle','Walk','Run','Hit','Stun','Knockdown','GetUp','Death','AttackClip','AttackRush','AttackFlurry'):
        if name not in data:continue
        m=data[name]
        durations=accessor(np.arange(len(m))/60.,'SCALAR',extent=True)
        r=m[:,:,:,:3];points=(r@heads[None,:,:,None])[:,:,:,0]+m[:,:,:,3]
        channels=[];samplers=[]
        for j,p in enumerate(parents):
            if p<0:
                if name=='AttackRush':
                    channels.append({'sampler':len(samplers),'target':{'node':j,'path':'translation'}})
                    samplers.append({'input':durations,'output':accessor((points[:,j]+offset)*.01),'interpolation':'LINEAR'})
                continue
            rp=r[:,p].transpose(0,2,1)
            q=Rotation.from_matrix(rp@r[:,j]).as_quat()
            for fi in range(1,len(q)):
                if q[fi]@q[fi-1]<0:q[fi]*=-1.
            tr=(rp@(points[:,j]-points[:,p])[:,:,None])[:,:,0]*.01
            for attr,a,b in [('rotation',q,'VEC4'),('translation',tr,'VEC3')]:
                channels.append({'sampler':len(samplers),'target':{'node':j,'path':attr}})
                samplers.append({'input':durations,'output':accessor(a,b),'interpolation':'LINEAR'})
        append('animations',{'name':name,'samplers':samplers,'channels':channels})
    doc['buffers']=[{'byteLength':len(blob)}]
    js=json.dumps(doc,separators=(',',':')).encode()
    js+=b' '*(-len(js)%4)
    with (src/'Export'/('BriarHood_'+version+'.glb')).open('wb') as stream:
        stream.write(struct.pack('<4sIIII',b'glTF',2,28+len(js)+len(blob),len(js),0x4e4f534a))
        stream.write(js)
        stream.write(struct.pack('<II',len(blob),0x004e4942))
        stream.write(blob)
if __name__=='__main__':build(Path(sys.argv[1]))
