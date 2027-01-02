"""Compare against retained approvals without staging any historical scene as a production input."""
import struct,zlib,json,os,sys,hashlib
import numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from engine import *
def arrays(path):
    raw=path.read_bytes();need(raw.startswith(b'Kaydara FBX Binary'),path)
    fmt=struct.Struct('<QQQB' if struct.unpack_from('<I',raw,23)[0]>=7500 else '<IIIB')
    table={};names=[]
    def prop(p):
        code=chr(raw[p]);p+=1
        if code in 'YCILFD':
            desc={'Y':'h','C':'?','I':'i','L':'q','F':'f','D':'d'}[code]
            return struct.unpack_from('<'+desc,raw,p)[0],p+struct.calcsize(desc)
        if code in 'SR':
            size=struct.unpack_from('<I',raw,p)[0];return raw[p+4:p+4+size],p+4+size
        need(code in 'fdlibc',code)
        size,compressed,length=struct.unpack_from('<III',raw,p);p+=12
        value=raw[p:p+length]
        if compressed:value=zlib.decompress(value)
        a=np.frombuffer(value,dtype={'i':'i4','l':'i8','f':'f4','d':'f8','b':'i1','c':'i1'}[code])
        need(a.size==size,path);return a,p+length
    def scan(p,stop,prefix):
        order={}
        while p+fmt.size<=stop:
            end,count,length,n=fmt.unpack_from(raw,p)
            if not end:return
            p+=fmt.size;name=raw[p:p+n].decode();p+=n
            need(p<=p+length<=end<=stop,name)
            index=order[name]=order.get(name,-1)+1
            key=prefix+'/'+name+'#'+str(index)
            if prefix=='/Objects#0' and count>=2:
                _,h=prop(p);obj,_=prop(h)
                if isinstance(obj,bytes):names.append((name,obj.split(b'\0')[0].decode()))
            if count==1 and chr(raw[p])in 'fdlibc':
                x,q=prop(p);need(p+length==q,key);table[key]=x
            if p+length<end:scan(p+length,end,key)
            p=end
    scan(27,len(raw),'')
    need(bool(table),path)
    return names,table
def compare(src,ref):
    n,a=arrays(src);m,b=arrays(ref)
    delta={}
    for k in sorted(set(a)|set(b)):
        if k not in a or k not in b or a[k].shape!=b[k].shape:delta[k]='structure'
        elif not np.array_equal(a[k],b[k]):delta[k]=float(np.max(abs(a[k].astype('f8')-b[k])))
    def signature(x):
        h=hashlib.sha256()
        for k,v in sorted(x.items()):h.update(k.encode());h.update(v.tobytes())
        return h.hexdigest()
    return dict(arrays=len(a),key_samples=sum(x.size for s,x in a.items() if '/KeyValueFloat#'in s),objects=len(m),objects_matched=m==n,
             source=sha(ref),generated=sha(src),arrays_source=signature(b),arrays_generated=signature(a),delta=delta)
def assess(dest,kind,branch,baseline):
    expected=load(baseline/'result.json');got=load(branch/'result.json')
    checks={}
    for label,row in got['scenes'].items():
        before=expected['scenes'][label]
        diff={k:[n for n in sorted(set(before[k])|set(row[k]))if before[k].get(n)!=row[k].get(n)]for k in row if row[k]!=before[k]}
        checks[label]=dict(differences=diff,bones=len(row['bones']),mesh=[dict(name=m,vertices=x['vertices'],faces=x['faces'])for m,x in row['geometry'].items()],
                           actions=len(row['actions']),keys=sum(t['keys']for t in row['actions'].values()),images=len(row['images']))
        print(kind,label,checks[label]['keys'],str(diff)[:180])
    pairs={};extra=[]
    for p in sorted((branch/'SourceAssets').rglob('*.fbx')):
        n=p.relative_to(branch/'SourceAssets')
        if not (BASE/n).is_file():extra.append(n.as_posix());continue
        x=compare(p,BASE/n);pairs[n.as_posix()]=x
        print(p.name,x['arrays'],x['key_samples'],x['objects_matched'],len(x['delta']),str(x['delta'])[:150])
    need(len(pairs)==(3 if kind=='C04'else 8),len(pairs))
    result=dict(id=got['id'],reference=sha(baseline/'result.json'),rebuilt=sha(branch/'result.json'),stages=checks,fbx=pairs,no_reference_export=extra,
                scene_equal=all(not r['differences']for r in checks.values()),all_arrays_equal=all(not r['delta']and r['objects_matched']for r in pairs.values()),
                runtime=False,seed=sorted(load(branch/'catalog.json')['seeds']),produced_from=got['source_chain'])
    dump(dest,result)
if __name__=='__main__':
    kind,base,branch,out=sys.argv[1:];key='MO-RETIRE-'+kind+'-R01'
    destination=Path(out).resolve();need(destination.is_relative_to(ROOT/'Work')and not destination.exists(),destination)
    assess(destination,kind,Path(branch)/key,Path(base)/kind/key)
