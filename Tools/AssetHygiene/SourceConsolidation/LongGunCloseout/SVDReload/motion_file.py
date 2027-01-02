"""Fingerprint the FBX animation curves and links while excluding file metadata and transient IDs."""
from pathlib import Path
import hashlib,zlib,struct
def fbx(path):
    b=Path(path).read_bytes()
    if not b.startswith(b'Kaydara FBX Binary'):raise ValueError(path)
    version=struct.unpack_from('<I',b,23)[0]
    h=struct.Struct('<IIIB' if version<7500 else '<QQQB')
    def nodes(i,end):
        while i+h.size<=end:
            stop,n,ln,sz=h.unpack_from(b,i);i+=h.size
            if stop==0:break
            if stop>end or stop<i+sz+ln:raise ValueError(path)
            name=b[i:i+sz];i+=sz
            yield name,n,i,i+ln,stop
            i=stop
    def values(n,i,end):
        out=[]
        for j in range(n):
            t=chr(b[i]);i+=1
            if t in 'YCILFD':
                fmt='<'+dict(Y='h',C='?',I='i',L='q',F='f',D='d')[t]
                v=struct.unpack_from(fmt,b,i)[0];i+=struct.calcsize(fmt)
            elif t in 'SR':
                ln=struct.unpack_from('<I',b,i)[0];i+=4;v=b[i:i+ln];i+=ln
            elif t in 'fdlibc':
                count,packed,ln=struct.unpack_from('<III',b,i);i+=12
                raw=b[i:i+ln];i+=ln
                if packed:raw=zlib.decompress(raw)
                if len(raw)!=count*dict(f=4,d=8,l=8,i=4,b=1,c=1)[t]:raise ValueError(path)
                v=(t,count,hashlib.sha256(raw).hexdigest())
            else:raise ValueError(t)
            out.append(v)
        if i!=end:raise ValueError(path)
        return out
    objects={0:0};records=[];links=[];curves=0;keys=0
    def walk(lo,hi):
        nonlocal keys
        rows=[]
        for label,n,i,j,k in nodes(lo,hi):
            v=values(n,i,j)
            if label==b'KeyTime':keys+=v[0][1]
            rows.append((label,v,walk(j,k)))
        return rows
    for group,_,_,start,stop in nodes(27,len(b)):
        if group==b'Objects':
            for kind,n,i,j,k in nodes(start,stop):
                ident,*meta=values(n,i,j)
                objects[ident]=len(objects)
                if kind==b'AnimationCurve':curves+=1
                records.append((kind,meta,walk(j,k)))
        elif group==b'Connections':
            for kind,n,i,j,k in nodes(start,stop):
                t,p,q,*meta=values(n,i,j)
                links.append((t,objects[p],objects[q],meta))
    if not (curves and keys and links):raise ValueError(path)
    digest=lambda x:hashlib.sha256(repr(x).encode()).hexdigest()
    return dict(version=version,objects=len(records),curves=curves,keys=keys,graph=digest(links),payload=digest(records))
