"""Translate local movie-scene controls into regular NumPy author layers and reconstruct the original curve section.
The result is source data, not an importable UE package or a baked skeleton pose."""
import os,sys,json,struct,hashlib,io
import numpy as np
from pathlib import Path
import zipfile
def require(x,n):
    if not x:raise ValueError(n)
def digest(x):return hashlib.sha256(x).hexdigest()
def read(p):return json.loads(Path(p).read_bytes())
def put(p,x):
    with Path(p).open('x',encoding='utf-8')as f:json.dump(x,f,ensure_ascii=False,sort_keys=True)
def layers(buf,records):
    family=('Translation','Rotation','Scale')
    index=[];labels=[];keys=[];attrs=[];metadata=[];skeleton=[];totals=[0];cursor=0
    for j,(name,t) in enumerate(records):
        labels.append(name)
        for (part,axis),(start,n,pre,times,values,tail)in t.items():
            frame=np.frombuffer(times,'<i4')
            samples=np.frombuffer(values,'u1').reshape(n,28)
            require(len(frame)==n and (n<2 or np.all(np.diff(frame)>0)),(name,part,axis))
            header=buf[cursor:start];skeleton.append(header)
            index.append([j,family.index(part),axis,len(header)])
            metadata.append(pre+tail)
            keys.append(frame);attrs.append(samples);totals.append(totals[-1]+n)
            cursor=start+38+n*32
    skeleton.append(buf[cursor:])
    head=np.frombuffer(b''.join(metadata),dtype='u1').reshape(-1,22)
    samples=np.concatenate(attrs)
    constants=head[:,2:6].copy().view('<f4').reshape(-1)
    rates=head[:,10:18].copy().view('<i4').reshape(-1,2)
    return dict(controls=np.array(labels),channels=np.array(index,dtype='<i4'),offsets=np.array(totals,dtype='<i4'),
                times=np.concatenate(keys),values=samples[:,:4].copy().view('<f4').reshape(-1),handles=samples[:,4:],
                extrapolation=head[:,:2],defaults=constants,has_default=head[:,6:10].copy().view('<i4').reshape(-1),
                tick_rate=rates,flags=head[:,18:],layout=np.frombuffer(b''.join(skeleton),dtype='u1'))
def rebuild(data):
    chart=data['channels'];layout=data['layout'].tobytes()
    count=len(chart);ptr=0
    require(len(data['controls'])*9==count and len(data['offsets'])==count+1,'curve count')
    require(len(data['values'])==len(data['times'])==data['offsets'][-1],'length')
    require(np.isfinite(data['values']).all() and np.isfinite(data['defaults']).all(),'invalid curve value')
    samples=np.hstack((data['values'].view('u1').reshape(-1,4),data['handles'])).tobytes()
    footer=np.hstack((data['defaults'].view('u1').reshape(-1,4),data['has_default'].view('u1').reshape(-1,4),
        data['tick_rate'].view('u1').reshape(-1,8),data['flags'])).tobytes()
    times=data['times'].tobytes();edge=data['extrapolation'].tobytes()
    buf=io.BytesIO()
    for i,(_,kind,axis,size)in enumerate(chart.tolist()):
        require(0<=kind<3 and 0<=axis<3,'axis')
        buf.write(layout[ptr:ptr+size]);ptr+=size
        a,b=map(int,data['offsets'][i:i+2]);n=b-a
        buf.write(edge[2*i:2*i+2]);buf.write(struct.pack('<ii',4,n));buf.write(times[4*a:4*b])
        buf.write(struct.pack('<ii',28,n));buf.write(samples[28*a:28*b]);buf.write(footer[20*i:20*i+20])
    buf.write(layout[ptr:])
    return buf.getvalue()
def run():
    root=Path.cwd().resolve();seen=set()
    def guard(event,args):
        if event in ('subprocess.Popen','socket.connect','os.system'):raise RuntimeError(event)
        if event!='open'or not isinstance(args[0],(str,bytes)):return
        p=Path(os.fsdecode(args[0])).resolve()
        if p.is_relative_to(root):seen.add(p.relative_to(root).as_posix())
        elif not p.is_relative_to(Path(sys.base_prefix)):raise PermissionError(p)
    sys.addaudithook(guard)
    x=read('index.json');out={}
    for package,r in x.items():
        p=Path(r['file']);require(digest(p.read_bytes())==r['sha256'],p)
        with np.load(p,allow_pickle=False)as z:
            a={k:z[k]for k in z.files}
        data=rebuild(a)
        require(len(data)==r['bytes']and digest(data)==r['section'],package)
        require(a['controls'].tolist()==r['names'],package)
        # Save plain editable key curves, keyed by bone control, TRS channel and axis.
        target=Path('Editable')/r['group']/p.name
        target.parent.mkdir(parents=True,exist_ok=True)
        moves={k:v for k,v in a.items()if k!='layout'}
        with target.open('xb')as f:np.savez(f,**moves)
        with np.load(target,allow_pickle=False)as z:
            require(all(z[k].tobytes()==v.tobytes()for k,v in moves.items()),target)
        out[package]=dict(sha=digest(data),controls=len(a['controls']),curves=len(a['channels']),keys=len(a['values']),file=target.as_posix())
    put('generated.json',out);put('reads.json',sorted(seen))
if __name__=='__main__':run()
