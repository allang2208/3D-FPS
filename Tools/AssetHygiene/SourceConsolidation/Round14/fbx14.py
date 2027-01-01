"""Read the FBX animation graph by object connections, ignoring changing binary IDs, dates and filenames."""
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
    obj={};curves={};links={};timeline=[]
    for typ,_,_,start,stop in nodes(27,len(data)):
        if typ not in (b'Objects',b'Connections'):continue
        for name,n,i,end,j in nodes(start,stop):
            if name==b'C':
                a=properties(n,i,end)
                if a[0]==b'OP':links[a[1]]=(a[2],a[3].decode())
            if name not in (b'Model',b'AnimationCurve',b'AnimationCurveNode'):continue
            val=properties(n,i,end);oid=val[0];obj[oid]=val[1].split(b'\0')[0].decode()
            if name==b'AnimationCurve':
                fields={k:properties(m,x,y)[0]for k,m,x,y,_ in nodes(end,j)if k in (b'KeyTime',b'KeyValueFloat')}
                curves[oid]=(fields[b'KeyTime'],fields[b'KeyValueFloat'])
    tracks={}
    for oid,payload in curves.items():
        node,channel=links[oid];bone,attr=links[node];key=(obj[bone],attr,channel)
        require(key not in tracks,key)
        tracks[key]=payload
    require(len(tracks)>0,path)
    return tracks
def compare(reference,generated):
    import numpy as np
    a=extract(reference);b=extract(generated)
    require(a.keys()==b.keys(),str((set(a)^set(b)))[:200])
    maximum={};changed=0;timing=set();keys=0
    for key,(t,x) in a.items():
        u,y=b[key]
        require(t==u and len(x)==len(y) and len(t)==len(x)*2,('timing',key))
        timing.add(len(x)//4);keys+=len(x)//4
        require(np.isfinite(np.frombuffer(y,dtype='<f4')).all(),key)
        err=0.0
        if x!=y:
            changed+=1
            d=np.abs(np.frombuffer(x,dtype='<f4').astype('d')-np.frombuffer(y,dtype='<f4'))
            if 'Rotation' in key[1]:d=np.abs((d+180)%360-180)
            err=float(d.max())
        maximum[key[1]]=max(err,maximum.get(key[1],0.))
    return dict(channels=len(a),samples=keys,per_curve=sorted(timing),changed=changed,max_abs=maximum)
