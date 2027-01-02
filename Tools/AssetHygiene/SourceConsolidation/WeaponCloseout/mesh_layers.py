"""UE 5.8 MeshDescription source geometry, full-precision corner layers and weights.
The typed, editable arrays plus small serialization gaps recompose the full editor bulk chunk.
No Unreal process. No content modification, derived cache or automatic reimport."""
from pathlib import Path
import json,io,zipfile,sys,os,hashlib,struct
import numpy as np
def need(v,m):
    if not v:raise ValueError(m)
def h(b):return hashlib.sha256(b).hexdigest()
def parse(buf):
    arrays={};slots={};gaps=[];lengths=[];counts={};cursor=p=0
    def i():
        nonlocal p
        x=struct.unpack_from('<i',buf,p)[0];p+=4;return x
    def name():
        nonlocal p
        n=i();k=abs(n)*(1 if n>0 else 2)
        need(0<k<8192 and p+k<=len(buf),(p,k))
        v=buf[p:p+k].decode('latin1' if n>0 else 'utf-16-le').rstrip('\0');p+=k;return v
    def take(key,kind,size,dim):
        nonlocal cursor,p
        need(key not in arrays and size>=0 and dim>0 and p>=cursor,(key,p))
        a=np.frombuffer(buf,kind,count=size*dim,offset=p)
        arrays[key]=a.reshape(size,dim) if dim>1 else a
        lengths.append(p-cursor);gaps.append(buf[cursor:p])
        p+=a.nbytes;cursor=p
    def weights(key,count):
        nonlocal p
        chunks=i();need(0<=chunks<100000,chunks)
        starts=[];values=[];used=0;length=0
        for _ in range(chunks):
            n=i();need(0<=n<=65536,n)
            vals=np.frombuffer(buf,'<u4',count=n,offset=p);p+=n*4
            rows=i();need(0<rows<=256,rows)
            raw=np.frombuffer(buf,'<i4',count=rows*3,offset=p).reshape(3,rows);p+=rows*12
            ix,ct,cap=raw;need(np.all((ix>=0)&(ct>=0)&(ct<=cap)&(ix+cap<=n)),(ix.min(),ct.min(),n))
            starts.append(np.stack((ix+used,ct,cap),axis=1));values.append(vals);used+=n;length+=rows
        need(i()==count==length,(key,length,count));p+=4
        return starts,values
    total=i();need(7<=total<=32,total)
    for _ in range(total):
        group=name();mult=i();need(0<=mult<32,(group,mult))
        for c in range(mult):
            seq=group+('_'+str(c)if c else'')
            n=i();need(0<=n<=150000000,(n,seq))
            p+=4*((n+31)//32)
            holes=i();elems=i();num=i()
            need(0<=holes<=n and 0<=num<=1024 and n==elems,(seq,n,holes,elems,num,p))
            counts[seq]=n
            for a in range(num):
                attr=name().strip();kind=i();extent=i();rows=i();ch=i()
                need(0<=kind<=7 and 0<=ch<=128 and 0<=extent<128 and n==rows,(group,attr,kind,ch,extent,n,rows,p))
                typ=('<f4','<f4','<f4','<f4','<i4','u1',None,'<f8')[kind]
                dim=(4,3,2,1,1,1,1,10)[kind]
                for j in range(ch):
                    key=seq+'__'+attr+('_'+str(j)if j else'')
                    if extent==0:
                        need(kind==4,(kind,attr))
                        start=p;ix,vals=weights(key,n);end=p
                        # Store the original chunk tables with their anchors. Authoring uses flattened rows.
                        p=start;take(key+'__Storage','u1',end-start,1)
                        if n:
                            arrays[key+'__Rows']=np.concatenate(ix);arrays[key]=np.concatenate(vals)
                        continue
                    need(i()==extent,(key,extent,p))
                    if kind==6:
                        size=i();need(size==n*extent,(key,size,n))
                        if size:
                            unique=i();need(0<unique<=size,(key,unique))
                            names=[name()for _ in range(unique)]
                            if unique not in (size,1):
                                code=buf[p];p+=1;need(code<3,code)
                                take(key+'__NameIndex',('u1','<u2','<u4')[code],size,1)
                            slots[key]=names
                    elif kind==7:
                        need(i()==n*extent,key);take(key,typ,n,dim*extent)
                    else:
                        width=i();size=i()
                        need(size==n*extent and width==np.dtype(typ).itemsize*dim,(key,size,n,extent,width,p))
                        take(key,typ,n,extent*dim)
                if kind==6:name()
                else:p+=(16,12,8,4,4,4,0,80)[kind]
                p+=4
    need(p==len(buf),(p,len(buf)))
    gaps.append(buf[cursor:]);arrays['layout']=np.frombuffer(b''.join(gaps),'u1')
    arrays['lengths']=np.asarray(lengths,'<i8')
    return arrays,dict(counts=counts,names=slots)
def pack(path,arr):
    path.parent.mkdir(exist_ok=True,parents=True)
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True)as z:
        for k,x in arr.items():
            need('/'not in k and '\\' not in k,k)
            with z.open(k+'.npy','w',force_zip64=True)as f:
                np.lib.format.write_array(f,x,allow_pickle=False)
def hydrate(path):
    with np.load(path,allow_pickle=False)as z:return {k:z[k]for k in z.files}
def serialize_weights(storage,starts,values):
    result=bytearray(storage);p=4;used=cursor=0
    for _ in range(struct.unpack_from('<i',result,0)[0]):
        size=struct.unpack_from('<i',result,p)[0];p+=4
        result[p:p+size*4]=values[used:used+size].tobytes();p+=size*4
        n=struct.unpack_from('<i',result,p)[0];p+=4
        section=starts[cursor:cursor+n].copy();section[:,0]-=used
        result[p:p+12*n]=section.T.tobytes();p+=12*n;used+=size;cursor+=n
    need(used==len(values)and cursor==len(starts)and p+8==len(result),'skin rows')
    return result
def chunks(arrays):
    idx=p=0;g=memoryview(arrays['layout']);lengths=arrays['lengths']
    for key,x in arrays.items():
        if key in ('layout','lengths')or key.endswith('__Rows') or key+'__Storage'in arrays:continue
        n=int(lengths[idx]);idx+=1
        yield g[p:p+n];p+=n
        if key.endswith('__Storage') and key.removesuffix('__Storage') in arrays:
            base=key.removesuffix('__Storage')
            yield serialize_weights(x,arrays[base+'__Rows'],arrays[base])
        elif x.size:yield memoryview(x).cast('B')
    need(idx==len(lengths),'layout count')
    yield g[p:]
def rebuild(arrays,stream=None):
    sig=hashlib.sha256();size=0
    for chunk in chunks(arrays):
        if stream is not None:stream.write(chunk)
        size+=len(chunk);sig.update(chunk)
    return sig.hexdigest(),size
def geometry(x):
    pos=x['Vertices__Position'];vi=x['VertexInstances__VertexIndex'];tr=x['Triangles__VertexInstanceIndex']
    need(len(pos)>0 and len(tr)>0 and np.isfinite(pos).all(),'invalid vertices')
    need(0<=tr.min()<=tr.max()<len(vi) and 0<=vi.min()<=vi.max()<len(pos),'invalid vertex ids')
    need(x['VertexInstances__Normal'].shape==(len(vi),3)and len(x['VertexInstances__TextureCoordinate'])==len(vi),'missing corner attributes')
    skin='Vertices__SkinWeights'
    if skin in x:
        row=x[skin+'__Rows'];need(len(row)==len(pos),'wrong skin rows')
        influences=int(row[:,1].sum())
    else:influences=0
    return dict(vertices=len(pos),triangles=len(tr),corners=len(vi),influences=influences,positions=h(pos),uv=h(x['VertexInstances__TextureCoordinate']),faces=h(tr),links=h(vi))
