from pathlib import Path
import struct,numpy as np,sys,collections,hashlib,json,os
from types import SimpleNamespace as NS
A=Path(__file__).resolve().parent;P=A.parents[3];S=A.parent
D=P/'Work/BareSkinV10_20261226/ActionAudit';V=D/'LOD6'
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=1),'utf8')
def load(p):return json.loads(p.read_text('utf8-sig'.replace('utf8','utf-8')))
def asset(n):return P/'Content'/(n.split('.')[0][6:]+'.uasset')
def key(n):return hashlib.sha256(n.split('.')[0].encode()).hexdigest()[:12]
vert=np.dtype([('p','3f4'),('n','3f4'),('uv','2f4'),('id','i4'),('j','12i4'),('w','12f4')])
delta=np.dtype([('v','i4'),('d','3f4')])
def read(p):
    with p.open('rb')as f:
        def take(fmt):
            fmt=struct.Struct('<'+fmt)
            return fmt.unpack(f.read(fmt.size))
        def i():return take('i')[0]
        def string():
            size=i();assert -2000<size<2000
            return f.read(size)[:-1].decode('ascii') if size>=0 else f.read(-2*size)[:-2].decode('utf-16le')
        def arr(tp):
            n=i();assert 0<=n<=10000000,n
            a=np.fromfile(f,dtype=tp,count=n);assert n==len(a);return a
        assert i()==6302,p
        path=string();bones=[string()for _ in range(i())]
        levels=[]
        for level in range(i()):
            l,n,c,auto,base,remap,source,screen,hyst,ratio,thresh=take('7i4f')
            assert level==l
            parts=[]
            for j in range(i()):
                mat,first,num,nt,skin=take('5i')
                slot=string();name=string()
                baduv,badp,flat,tiny,lo,bot,hi,top=take('4i4f')
                parts.append(NS(mat=mat,first=first,num=num,nt=nt,skin=skin,slot=slot,name=name,baduv=baduv,badp=badp,flat=flat,tiny=tiny,rect=[lo,bot,hi,top]))
            v=arr(vert);t=arr('i4').reshape(-1,3)
            assert not len(t)or(0<=t.min() and t.max()<len(v))
            morph={};total={}
            for _ in range(i()):
                ch=string();total[ch]=i();morph[ch]=arr(delta)
            levels.append(NS(l=l,n=n,c=c,auto=auto,base=base,remap=remap,source=source,screen=screen,hyst=hyst,ratio=ratio,thresh=thresh,parts=parts,v=v,t=t,m=morph,total=total))
        assert not f.read(1)
        return NS(path=path,bones=np.asarray(bones),lod=levels)
def desc(m):
    for q in m.lod:
        print(q.l,round(q.screen,4),round(q.hyst,4),q.auto,q.base,q.remap,q.source,'pts',q.n,len(q.v),'faces',len(q.t),'morph',sum(bool(len(d))for d in q.m.values()),sum(len(d) for d in q.m.values()),'flat',sum(s.flat for s in q.parts if s.skin),'tiny',sum(s.tiny for s in q.parts))
        for i,s in enumerate(q.parts):
            if (s.nt and s.flat==s.nt)or s.baduv or s.badp:print('BAD',i,s.slot,s.nt,s.flat,s.rect,s.skin)
if __name__=='__main__':
    for v in sys.argv[2:]:
        f=V/sys.argv[1]/'data'/(v+'.bin')
        if f.exists():print(v);desc(read(f))
