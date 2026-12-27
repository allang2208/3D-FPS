from start27 import *
import struct,numpy as np
def raw_source(path):
    buf=Path(path).read_bytes();at=0
    def take(fmt,*size):
        nonlocal at
        a=np.frombuffer(buf,fmt,int(np.prod(size)),at).reshape(size);at+=a.nbytes
        return a
    def integer():return int(take('i',1)[0])
    parts=[]
    for lod in range(integer()):
        generated=integer();sec=take('i',integer(),3)
        rows=take([('v','i'),('i','i'),('slot','i'),('p','f',3),('n','f',3),('uv','f',2)],integer())
        parts.append(dict(gen=generated,sec=sec,rows=rows))
    cloth=[]
    for item in range(integer()):
        owned=integer()
        for l in range(integer()):
            v=take('f',integer(),3);t=take('I',integer()).reshape(-1,3);n=take('f',integer(),3)
            weights={integer():take('f',integer())for _ in range(integer())}
            cloth.append(dict(owned=owned,v=v,t=t,n=n,w=weights))
    assert at==len(buf)
    return parts,cloth
if __name__=='__main__':
    for tag,entry in read(stage/'dress_sources.json').items():
        lods,cloth=raw_source(entry['file'])
        print(tag,[(p['gen'],len(p['rows']),p['sec'][p['sec'][:,1]>0].tolist())for p in lods])
        for m in cloth:print(m['owned'],len(m['v']),len(m['t']),m['v'].min(0),m['v'].max(0),[(k,len(t))for k,t in m['w'].items()][:4])
