"""Compare FBX independently of timestamp, material ID and normal table order."""
from pathlib import Path
from PIL import Image
import numpy as np
import struct,hashlib,zlib
def sha(data):return hashlib.sha256(data).hexdigest()
def geom(file):
    raw=file.read_bytes()
    if raw[:23]!=b'Kaydara FBX Binary  \0\x1a\0':raise ValueError(file)
    bits=struct.Struct('<QQQB'if struct.unpack_from('<I',raw,23)[0]>=7500 else'<IIIB')
    vectors={};ordinary={};refs=[]
    def node(pos,end,stack):
        while pos+bits.size<=end:
            stop,n,sz,cap=bits.unpack_from(raw,pos)
            if not stop:break
            if not pos<stop<=end:raise ValueError(file)
            pos+=bits.size
            key=raw[pos:pos+cap].decode()
            pos+=cap;keys=stack+[key];label='/'.join(keys)
            limit=pos+sz;props=[]
            for _ in range(n):
                typ=chr(raw[pos]);pos+=1
                if typ in 'SR':
                    length=struct.unpack_from('<I',raw,pos)[0];pos+=4
                    props.append(raw[pos:pos+length]);pos+=length
                elif typ in 'DIFLYC':
                    size={'D':8,'I':4,'F':4,'L':8,'Y':2,'C':1}[typ]
                    props.append(raw[pos:pos+size]);pos+=size
                elif typ in 'fdilbc':
                    num,method,length=struct.unpack_from('<III',raw,pos);pos+=12
                    data=raw[pos:pos+length];pos+=length
                    if method:data=zlib.decompress(data)
                    if keys[:2]==['Objects','Geometry'] and key in ('Normals','NormalsIndex','Tangents','Binormals'):
                        a=np.frombuffer(data,dtype={'f':'<f4','d':'<f8','i':'<i4'}[typ])
                        if len(a)!=num:raise ValueError(label)
                        vectors.setdefault(key,[]).append(a)
                    elif keys[:2] in (['Objects','Geometry'],['Objects','Deformer'],['Objects','AnimationCurve']):
                        ordinary.setdefault(label,[]).append([typ,num,sha(data)])
                        if keys[:2]==['Objects','Geometry'] and key in ('Vertices','PolygonVertexIndex','UV','UVIndex','Color','ColorIndex','Materials','Edges'):
                            vectors.setdefault(key,[]).append(np.frombuffer(data,dtype={'f':'<f4','d':'<f8','i':'<i4'}[typ]))
                else:raise ValueError(typ)
            if pos!=limit:raise ValueError(pos)
            if keys==['Objects','Material']:refs.append(props[1].split(b'\0')[0].decode())
            if keys==['Objects','Model','Properties70','P'] and props and props[0].startswith((b'Lcl ',b'Geometric',b'RotationOrder')):
                ordinary.setdefault('transform',[]).append([v.hex() for v in props])
            if keys[:2]==['Objects','Geometry']and key in ('MappingInformationType','ReferenceInformationType','Name'):
                ordinary.setdefault(label,[]).append([x.hex() for x in props])
            if pos<stop:node(pos,stop,keys)
            pos=stop
    node(27,len(raw),[])
    for key in ('Vertices','PolygonVertexIndex','LayerElementUV/UV','LayerElementMaterial/Materials'):
        if not ordinary.get('Objects/Geometry/'+key):raise ValueError(key)
    for key in ('Normals','NormalsIndex','Tangents','Binormals'):
        if not vectors.get(key):raise ValueError(key)
    return ordinary,vectors,refs

def compare(a,b):
    hard,u,mats=geom(a);soft,v,matched=geom(b)
    delta={k for k in set(hard)|set(soft) if hard.get(k)!=soft.get(k)}
    if delta or mats!=matched:raise ValueError((a,delta,mats,matched))
    errors={}
    for name in ('Normals','Tangents','Binormals'):
        if len(u[name])!=len(v[name]):raise ValueError(name)
        for i,(aa,bb)in enumerate(zip(u[name],v[name])):
            if name=='Normals':
                aa=aa.reshape(-1,3)[u['NormalsIndex'][i]]
                bb=bb.reshape(-1,3)[v['NormalsIndex'][i]]
            if aa.shape!=bb.shape:raise ValueError(name)
            errors[name+str(i)]=float(np.max(np.abs(aa-bb)))
    return dict(slots=mats,domains={k:v for k,v in hard.items()if k!='transform'},maxPerComponent=errors)
def textures(a,b):
    results={}
    for p in a.glob('*.png'):
        with Image.open(p)as old,Image.open(b/p.name)as new:
            assert old.mode==new.mode and old.size==new.size
            src=np.asarray(old);dst=np.asarray(new)
            delta=np.abs(src.astype(np.int16)-dst)
            results[p.name]=dict(size=list(old.size),reference=sha(src.tobytes()),recovered=sha(dst.tobytes()),max=int(delta.max()),changedChannels=int(np.count_nonzero(delta)))
    return results
