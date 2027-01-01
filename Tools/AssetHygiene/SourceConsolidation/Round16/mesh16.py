import struct,zlib,hashlib,math
from pathlib import Path
def require(ok,msg):
    if not ok:raise ValueError(str(msg))
def extract(path):
    data=Path(path).read_bytes()
    require(data.startswith(b'Kaydara FBX Binary'),path)
    version=struct.unpack_from('<I',data,23)[0]
    header=struct.Struct('<IIIB'if version<7500 else '<QQQB')
    def prop(i):
        kind=chr(data[i]);i+=1
        if kind in 'YCILFD':
            fmt={'Y':'h','C':'?','I':'i','L':'q','F':'f','D':'d'}[kind]
            return struct.unpack_from('<'+fmt,data,i)[0],i+struct.calcsize('<'+fmt)
        if kind in 'SR':
            n=struct.unpack_from('<I',data,i)[0];i+=4
            return data[i:i+n],i+n
        require(kind in 'fdlibc',kind)
        n,packed,size=struct.unpack_from('<III',data,i);i+=12
        raw=data[i:i+size]
        if packed:raw=zlib.decompress(raw)
        require(n*struct.calcsize('<'+('q' if kind=='l' else kind))==len(raw),path)
        return raw,i+size
    def nodes(i,end):
        while i+header.size<=end:
            stop,count,num,size=header.unpack_from(data,i);i+=header.size
            if not stop:break
            require(i<=stop<=end,stop)
            name=data[i:i+size];i+=size
            yield name,count,i,i+num,stop
            i=stop
    def properties(count,lo,hi):
        res=[]
        for j in range(count):
            val,lo=prop(lo);res.append(val)
        require(lo==hi,'record');return res
    geom={};mats=[]
    def visit(lo,hi,prefix):
        for name,n,x,y,z in nodes(lo,hi):
            label=prefix+'/'+name.decode()
            if n==1 and chr(data[x])in 'fdlibc':
                while label in geom:label=label+'#'
                geom[label]=(chr(data[x]),properties(n,x,y)[0])
            if y<z:visit(y,z,label)
    for typ,_,_,start,stop in nodes(27,len(data)):
        if typ!=b'Objects':continue
        for name,n,i,end,j in nodes(start,stop):
            if name==b'Material':mats.append(properties(n,i,end)[1].split(b'\0')[0].decode())
            if name==b'Geometry':visit(end,j,'')
    require('/Vertices'in geom and '/PolygonVertexIndex'in geom and mats,path)
    return geom,mats
def mesh(p):
    import numpy as np
    d,m=extract(p)
    return {k:np.frombuffer(x,dtype={'d':'<f8','f':'<f4','i':'<i4','l':'<i8','c':'i1','b':'i1'}[t])for k,(t,x)in d.items()},m
def check(a,b):
    import numpy as np
    x,m=mesh(a);y,n=mesh(b);require(set(x)==set(y)and m==n,(a,m,n))
    diffs={}
    for k in x:
        if x[k].shape!=y[k].shape:diffs[k]=[x[k].shape,y[k].shape];continue
        if not np.array_equal(x[k],y[k]):diffs[k]=[int((x[k]!=y[k]).sum()),float(np.max(abs(x[k]-y[k])))]
    return diffs
