"""Offline FBX geometry comparison; ignore date and object IDs, not topology."""
from pathlib import Path
import hashlib,json,struct,zlib,array,math
from collections import Counter


def sha(data):return hashlib.sha256(data).hexdigest()


def read_fbx(path,axis):
    raw=path.read_bytes()
    if raw[:23]!=b'Kaydara FBX Binary  \0\x1a\0':raise ValueError(path)
    version=struct.unpack_from('<I',raw,23)[0]
    rec=struct.Struct('<QQQB'if version>=7500 else'<IIIB')
    values={};material_names=[];transforms=[]
    widths={'D':8,'I':4,'F':4,'L':8,'Y':2,'C':1}
    def readnodes(pos,end,stack):
        while pos+rec.size<=end:
            stop,num,span,cap=rec.unpack_from(raw,pos)
            if not stop:break
            if stop<=pos or stop>end:raise ValueError('Invalid FBX boundary')
            pos+=rec.size
            label=raw[pos:pos+cap].decode()
            pos+=cap
            leaf=stack+[label]
            nextpos=pos+span
            props=[]
            for j in range(num):
                kind=chr(raw[pos]);pos+=1
                if kind in 'SR':
                    n=struct.unpack_from('<I',raw,pos)[0];pos+=4
                    props.append(raw[pos:pos+n]);pos+=n
                elif kind in widths:
                    size=widths[kind];props.append(raw[pos:pos+size]);pos+=size
                elif kind in 'fdilbc':
                    n,method,length=struct.unpack_from('<III',raw,pos);pos+=12
                    data=raw[pos:pos+length];pos+=length
                    if method:data=zlib.decompress(data)
                    if leaf[:2]==['Objects','Geometry']:
                        key='/'.join(leaf)
                        if label in ('Tangents','Binormals'):
                            if kind not in ('f','d'):raise ValueError('Bad tangent type')
                            axis.setdefault(key,[]).append(array.array(kind,data))
                        values.setdefault(key,[]).append([kind,n,sha(data)])
                else:raise ValueError(kind)
            if pos!=nextpos:raise ValueError('Property length')
            if leaf==['Objects','Material']:material_names.append(props[1].split(b'\0')[0].decode('utf8'))
            if leaf==['Objects','Model','Properties70','P']and props and props[0].startswith((b'Lcl ',b'Geometric',b'RotationOrder')):
                transforms.append([v.hex() for v in props])
            if leaf[:2]==['Objects','Geometry']and label in ('MappingInformationType','ReferenceInformationType','Name'):
                values.setdefault('/'.join(leaf),[]).append([x.hex() for x in props])
            if pos<stop:readnodes(pos,stop,leaf)
            pos=stop
    readnodes(27,len(raw),[])
    for component in ('Vertices','PolygonVertexIndex','LayerElementNormal/Normals','LayerElementUV/UV','LayerElementMaterial/Materials'):
        if not values.get('Objects/Geometry/'+component):raise ValueError((path,component))
    return dict(arrays=values,materialSlots=material_names,transforms=transforms)


def compare(baseline,rebuilt):
    a,b={},{}
    old=read_fbx(baseline,a)
    new=read_fbx(rebuilt,b)
    if sorted(a)!=sorted(b):raise ValueError('Missing tangent or binormal')
    max_error=0.
    for key in a:
        if old['arrays'][key]==new['arrays'][key]:continue
        if len(a[key])!=len(b[key]):raise ValueError(key)
        for v,w in zip(a[key],b[key]):
            if len(v)!=len(w)or v.typecode!=w.typecode:raise ValueError(key)
            for x,y in zip(v,w):
                e=abs(x-y)
                if not math.isfinite(e)or e>1e-6:raise ValueError((key,e))
                if e>max_error:max_error=e
        # Only these normalized basis components use a numerical tolerance.
        new['arrays'][key]=old['arrays'][key]
    if old!=new:
        detail=[k for k in old['arrays'].keys() | new['arrays'].keys() if old['arrays'].get(k)!=new['arrays'].get(k)]
        if old['materialSlots']!=new['materialSlots']:detail.append('slotNames')
        if old['transforms']!=new['transforms']:detail.append('transform')
        raise ValueError((baseline.name,detail))
    return dict(domainSha=sha(json.dumps(old,sort_keys=True).encode()),slots=old['materialSlots'],maxBasisError=max_error,
                vertexCount=old['arrays']['Objects/Geometry/Vertices'][0][1]//3,
                compared=len(old['arrays']),fields=list(old['arrays']))
