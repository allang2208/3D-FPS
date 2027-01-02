"""Read saved, uncooked MeshDescription geometry. Never launch UE or write Content.

Rebuild portable glTF geometry from actual source arrays in a pinned 5.8 package.
Keep the original FBX/Blend and UE package for authoring controls, shaders, LOD policy
and collision. The exchange GLBs intentionally do not replace UE authoring packages.
"""
from pathlib import Path
import argparse,hashlib,io,json,os,struct,sys,re
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(HERE.parent/'WeaponCloseout'))
from blocks import blocks,decode
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def read_bulk(file,n):
    b=file.read_bytes()
    descriptors=list(blocks(b))
    return b''.join(decode(b,descriptors[n]))
def as_bytes(data):
    return json.dumps(data,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8')
def header(raw,name,offset=0):
    name=name.encode()+b'\0'
    key=struct.pack('<i',len(name))+name
    pos=raw.find(key,offset)
    if pos<0:raise ValueError('Missing attribute '+repr(name))
    start=pos+len(key)
    return start,struct.unpack_from('<7i',raw,start)
def series(raw,name,width,dtype='<f4',extent=1):
    p,(kind,num,count,channels,n2,stride,m)=header(raw,name)
    if (num,n2,stride,m)!=(extent,extent,4*width,count*extent) or not 1<=channels<=16:
        raise ValueError((name,num,count,channels,stride,m))
    values=[];off=p+16
    for j in range(channels):
        if struct.unpack_from('<3i',raw,off)!=(extent,stride,m):raise ValueError('Channel size')
        off+=12
        v=np.frombuffer(raw,dtype,offset=off,count=m*width).reshape(count,width*extent)
        if not np.isfinite(v).all():raise ValueError(name)
        values.append(v)
        off+=m*stride
    return values
def slotnames(raw):
    p,(_,num,n,channels,_,a,b)=header(raw,'ImportedMaterialSlotName')
    if n!=a or n!=b or num!=1 or channels!=1:raise ValueError('Slot count')
    pos=p+28;names=[]
    for j in range(n):
        length,=struct.unpack_from('<i',raw,pos);pos+=4
        width=length if length>=0 else -2*length
        if not 0<=width<=1024:raise ValueError(length)
        val=raw[pos:pos+width].decode('latin1' if length>=0 else 'utf-16le').rstrip('\0')
        names.append(val if val else 'Slot_'+str(j))
        pos+=width
    return names
def xyz(v):
    # Centimetres, left-handed UE (X forward, Y right, Z up) -> right-handed Y-up glTF.
    a=v[:,[1,2,0]].copy()
    a[:,2]*=-1
    return a
def rebuild(raw,name):
    if not raw.startswith(b'\x07\x00\x00\x00\x09\x00\x00\x00Vertices\x00'):raise ValueError('Unsupported bulk data')
    pos=series(raw,'Position ',3)[0]
    wedges=series(raw,'VertexIndex',1,'<i4')[0].ravel()
    tri=series(raw,'VertexInstanceIndex',1,'<i4',3)[0]
    mat=series(raw,'PolygonGroupIndex',1,'<i4')[0].ravel()
    names=slotnames(raw)
    if len(mat)!=len(tri) or mat.min()<0 or mat.max()>=len(names) or tri.min()<0 or tri.max()>=len(wedges) or wedges.min()<0 or wedges.max()>=len(pos):
        raise ValueError('Bad source index')
    uv=series(raw,'TextureCoordinate',2)
    norm=series(raw,'Normal',3)[0]
    color=series(raw,'Color',4)[0]
    tangent=series(raw,'Tangent',3)[0]
    sign=series(raw,'BinormalSign',1)[0]
    if any(len(t)!=len(wedges)for t in [*uv,norm,color,tangent,sign]):raise ValueError('Incomplete vertex instance stream')
    doc={'asset':{'version':'2.0','generator':'FPSGAME saved mesh recovery'},'scene':0,
         'scenes':[{'nodes':[0]}],'nodes':[{'name':name,'mesh':0}],
         'materials':[{'name':n,'extras':{'importSlot':i}}for i,n in enumerate(names)],
         'meshes':[{'name':name,'primitives':[]}],'accessors':[],'bufferViews':[]}
    buf=bytearray()
    def add(x,isindex=False,bounds=False):
        x=np.ascontiguousarray(x,dtype='<u4' if isindex else '<f4')
        i=len(doc['accessors'])
        doc['bufferViews'].append(dict(buffer=0,byteOffset=len(buf),byteLength=x.nbytes,target=34963 if isindex else 34962))
        a=dict(bufferView=i,componentType=5125 if isindex else 5126,count=len(x),type='SCALAR' if x.ndim==1 else 'VEC'+str(x.shape[1]))
        if bounds:a.update(min=x.min(0).tolist(),max=x.max(0).tolist())
        doc['accessors'].append(a)
        buf.extend(x.tobytes())
        return i
    attrs={}
    has_normal=bool((np.linalg.norm(norm,axis=1)>0.5).all())
    has_uv=any(v.any()for v in uv)
    has_color=not np.all(color==1)
    vertex_only=not(has_normal or has_color or has_uv)
    if vertex_only:tri=wedges[tri]
    verts=xyz(pos if vertex_only else pos[wedges])/np.float32(100)
    attrs['POSITION']=add(verts,bounds=True)
    if has_uv:
        for i,ch in enumerate(uv):attrs['TEXCOORD_'+str(i)]=add(ch)
    if has_normal:
        unit=xyz(norm);unit/=np.linalg.norm(unit,axis=1)[:,None]
        attrs['NORMAL']=add(unit)
        if (np.linalg.norm(tangent,axis=1)>.5).all() and np.all(np.abs(sign)>.5):
            v=xyz(tangent);v/=np.linalg.norm(v,axis=1)[:,None]
            attrs['TANGENT']=add(np.column_stack([v,-np.sign(sign)]))
    if has_color:
        attrs['COLOR_0']=add(color.clip(0,1))
    if not vertex_only:attrs['_UE_VERTEX']=add(wedges)
    for i in np.unique(mat):
        doc['meshes'][0]['primitives'].append(dict(attributes=attrs,indices=add(tri[mat==i].ravel(),True),material=int(i),mode=4))
    doc['buffers']=[dict(byteLength=len(buf))]
    desc=as_bytes(doc);desc+=b' '*((-len(desc))%4)
    blob=struct.pack('<4s4I',b'glTF',2,28+len(desc)+len(buf),len(desc),0x4e4f534a)+desc+struct.pack('<II',len(buf),0x004e4942)+buf
    # Decode the actual serialized accessors before accepting an exchange file.
    got=json.loads(blob[20:20+len(desc)])
    def get(index):
        a=got['accessors'][index];view=got['bufferViews'][a['bufferView']]
        return np.frombuffer(blob,offset=28+len(desc)+view['byteOffset'],count=view['byteLength']//4,dtype='<u4' if a['componentType']==5125 else '<f4')
    coords=get(attrs['POSITION']).reshape(-1,3)
    diff=float(np.max(np.abs(coords*100-xyz(pos if vertex_only else pos[wedges]))))
    if diff>0.001:raise ValueError(('position drift cm',diff))
    if has_uv:
        for i,ch in enumerate(uv):
            if not np.array_equal(ch.ravel(),get(attrs['TEXCOORD_'+str(i)])):raise ValueError('UV drift')
    for primitive in got['meshes'][0]['primitives']:
        group=mat==primitive['material']
        if not np.array_equal(get(primitive['indices']),tri[group].ravel()):raise ValueError('Topology drift')
    result=dict(nativeDigest=sha(raw),outputDigest=sha(blob),vertices=len(pos),corners=len(wedges),triangles=len(tri),slots=names,
                normals=has_normal,uvChannels=len(uv) if has_uv else 0,maxPositionErrorCm=diff,
                positions=sha(pos.tobytes()),topology=sha(tri.tobytes()),groups=sha(mat.tobytes()),uv=[sha(ch.tobytes())for ch in uv])
    return blob,result

def stone_images(file):
    from PIL import Image
    raw=read_bulk(file,0)
    if file.stem.endswith('ORM'):
        if len(raw)!=2048*2048*4:raise ValueError('ORM format changed')
        im=Image.frombytes('RGBA',(2048,2048),raw,'raw','BGRA')
        b=io.BytesIO()
        im.save(b,'PNG',compress_level=6)
        out=b.getvalue()
        if Image.open(io.BytesIO(out)).tobytes('raw','BGRA')!=raw:raise ValueError('Channel loss')
        suffix='.png'
    else:
        out=raw;suffix='.jpg'
        if not raw.startswith(b'\xff\xd8') or Image.open(io.BytesIO(out)).size!=(2048,2048):raise ValueError(file.name)
    return file.stem+suffix,out,dict(pixelsOrSource=sha(raw),bytes=len(out),outputDigest=sha(out),
                              exactImport=hashlib.md5(out).hexdigest()==import_md5(file))
def import_md5(file):
    b=file.read_bytes()[:210000]
    for i in range(2):
        m=re.search(r'"FileMD5"\s*:\s*"([0-9a-fA-F]{32})"',b[i:].decode('utf-16le','ignore'))
        if m:return m[1].lower()
    return ''
def execute(recipe,output=None):
    config=json.loads(Path(recipe).read_bytes())
    if output:
        output=Path(output).absolute()
        if output.resolve()!=output or output.parent!=ROOT/'Work' or output.exists():raise ValueError('Choose a new direct child of Work')
        output.mkdir(exist_ok=False)
    summary={}
    def put(name,raw):
        if output:
            if Path(name).name!=name:raise ValueError(name)
            p=output/name
            with p.open('xb')as f:f.write(raw)
            if sha(p.read_bytes())!=sha(raw):raise ValueError(name)
    for r in config['models']:
        file=Path(r['package'])
        if file.resolve()!=file or sha(file.read_bytes())!=r['packageHash']:raise ValueError('Package changed: '+str(file))
        key=r['name']
        blob,details=rebuild(read_bulk(file,r['lod']),key)
        if r.get('output') and r['output']!=details['outputDigest']:raise ValueError(key)
        summary[key]=details
        put(key+'.glb',blob)
        del blob
    for r in config.get('textures',[]):
        file=Path(r['package'])
        if file.resolve()!=file or sha(file.read_bytes())!=r['packageHash']:raise ValueError(file)
        key,img,details=stone_images(file)
        summary[key]=details
        put(key,img)
    if output:put('recovered.json',as_bytes(summary))
    return summary
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('index',type=Path)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    print(json.dumps(execute(args.index,args.output),ensure_ascii=False,indent=2))
