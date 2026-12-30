from paths10 import *
import struct, numpy as np
class Mesh:
    def __init__(self,k,phase='export',lod=0):
        f=W/phase/(k+'_'+str(lod)+'.bin')
        if phase in ('export', 'check') and os.environ.get('FPS_HAND_V10_REPLAY') == '1':
            if not (W/'replay.json').is_file():
                raise RuntimeError('Frozen binding inputs require a private replay workspace')
            profiles = Path(os.environ.get('FPS_HAND_V10_PROFILES',R/'Foundation'/'Profiles'))
            f=profiles/phase/f.name
        self.k=k
        with f.open('rb') as src:
            def read(fmt):
                s=struct.Struct('<'+fmt)
                return s.unpack(src.read(s.size))
            def i():return read('i')[0]
            def string():
                n=i()
                return src.read(n)[:-1].decode('ascii') if n>0 else src.read(-2*n)[:-2].decode('utf-16-le')
            def array(dtype):return np.fromfile(src,dtype,count=i())
            self.bones={}
            for j in range(i()):
                name=string();p,*v=read('i10d')
                self.bones[name]=dict(index=j,parent=p,t=v[:3],q=v[3:7],s=v[7:])
            self.lod=[read('ii') for j in range(i())]
            self.slots=[(string(),string()) for j in range(i())]
            self.other=read('I')[0]
            self.v=array([('id','i4'),('p','3f4'),('bone','12i4'),('w','12f4')])
            self.c=array([('v','i4'),('id','i4'),('mat','i4'),('n','3f4'),('uv','2f4')]).reshape(-1,3)
            self.morph={string():array([('v','i4'),('d','3f4')]) for j in range(i())}
            self.runtime=[string() for j in range(i())]
            assert not src.read(1)
        self.lookup=np.full(self.v['id'].max()+1,-1,dtype=int)
        self.lookup[self.v['id']]=np.arange(len(self.v))
        self.p=self.v['p'].astype(float)
        self.t=self.lookup[self.c['v']]
        self.uv=self.c['uv'].astype(float)
        self.n=self.c['n'].astype(float)
        self.names=np.array(list(self.bones))
        self.dom=self.names[self.v['bone'][np.arange(len(self.v)),self.v['w'].argmax(1)]]
    def weights(self):
        names=list(self.bones)
        return [{names[i]:float(x) for i,x in zip(b,w) if x>0} for b,w in zip(self.v['bone'],self.v['w'])]
    def delta(self,name):
        result=np.zeros_like(self.p);m=self.morph[name]
        result[self.lookup[m['v']]]=m['d']
        return result
if __name__=='__main__':
    log={}
    for k,n in group(sys.argv[1] if len(sys.argv)>1 else 'main').items():
        if not (W/'export'/(k+'_0.bin')).exists():continue
        x=Mesh(k)
        log[k]=dict(pk=n,nv=len(x.p),nt=len(x.t),lod=x.lod,morph=len(x.morph),runtime=len(x.runtime),wrists=sum(n.startswith('JC_Wrist') for n in x.morph),uv_err=int(((x.uv<0)|(x.uv>1)).any((1,2)).sum()),weights=int((x.v['w']>0).sum(1).max()),armBones=[n for n in x.bones if 'lowerarm' in n or 'wrist' in n],slots=[x.slots[i] for i in np.unique(x.c['mat'])])
    save(W/'inventory.json',log)
    from collections import Counter
    print(len(log),Counter((v['nt'],v['wrists']) for v in log.values()))
    for k,v in list(log.items())[:12]: print(k,v['pk'].split('/')[-1],v['nt'],v['lod'],v['wrists'],v['morph'],v['runtime'],v['uv_err'])
