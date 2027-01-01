"""Compare nonvolatile FBX numeric array payloads, including normals, UVs, skins, transforms, morphs, plus original metrics."""
import hashlib, json, sys, struct, zlib
from pathlib import Path

import numpy as np
def arrays(p, tangent):
    b=p.read_bytes()
    assert b.startswith(b'Kaydara FBX Binary')
    head=struct.Struct('<QQQB' if struct.unpack_from('<I',b,23)[0]>=7500 else '<IIIB')
    result={}
    def walk(pos,end,prefix):
        while pos+head.size<=end:
            stop,count,size,n=head.unpack_from(b,pos)
            if stop==0: break
            i=pos+head.size
            path=prefix+'/'+b[i:i+n].decode()
            i+=n
            if count==1 and b[i:i+1] in (b'd',b'f',b'i',b'l',b'b',b'c'):
                length,encoding,num=struct.unpack_from('<III',b,i+1)
                x=b[i+13:i+13+num]
                if encoding:x=zlib.decompress(x)
                if path.endswith(('/Tangents','/Binormals')):
                    tangent.setdefault(path,[]).append(np.frombuffer(x,dtype='<f8' if b[i:i+1]==b'd' else '<f4'))
                result.setdefault(path,[]).append(hashlib.sha256(b[i:i+5]+x).hexdigest())
            walk(i+size,stop,path)
            pos=stop
    walk(27,len(b),'')
    assert result
    return result
def load(p):return json.loads(p.read_text('utf-8-sig'))
def compare(source,dest):
    de=source/'M1911DeadeyeOpt_20261228'
    sb=source/'M1911SplitBolt_20261227/BodyRetopo_20261228'
    mg=source/'M1911SplitBolt_20261227/MagRoundsUpgrade_20261228'
    report={}
    for branch,p in [('split',sb),('deadeye',de),('magazines',mg)]:
        out=dest/branch
        if branch=='split':
            original=load(p/'fbx_6rigs_receipt.json')
            fresh=load(out/'fbx_6rigs_receipt.json')
        elif branch=='deadeye':
            original=load(p/'opt_manifest.json')['rigs']
            fresh=load(out/'opt_manifest.json')['rigs']
        else:
            original=load(p/'step11a_receipt.json')['polymer_mags']
            fresh=load(out/'counts.json')
        assert set(original)==set(fresh)
        assert len(list(out.rglob('*.fbx')))=={'split':6,'deadeye':10,'magazines':2}[branch]
        for new in sorted(out.rglob('*.fbx')):
            old=(p/'FBX_Mags'/new.name if branch=='magazines' else p/new.relative_to(out))
            ta,tb={},{}
            a,b=arrays(old,ta),arrays(new,tb)
            delta={}
            for k in ta:
                if a[k]!=b.get(k):
                    d=np.abs(np.concatenate(ta[k])-np.concatenate(tb[k]))
                    delta[k]=dict(max_abs=float(d.max()),count=int((d>0).sum()),n=int(d.size))
            metrics=fresh.get(new.stem,{})
            diff={k:[original[new.stem].get(k),v] for k,v in metrics.items() if k!='fbx' and original[new.stem].get(k)!=v}
            report[new.stem]=dict(delta=delta,metrics=diff,arrays=sum(map(len,a.values())),different=[k for k in set(a)|set(b) if a.get(k)!=b.get(k)],prior=hashlib.sha256(old.read_bytes()).hexdigest(),rebuilt=hashlib.sha256(new.read_bytes()).hexdigest())
    (dest/'compare.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print('max errors',[max([v['max_abs'] for v in i['delta'].values()] or [0]) for i in report.values()])
    print('FBX',len(report),'arrays',sum(i['arrays'] for i in report.values()),'different',[(k,v['different'],v['metrics']) for k,v in report.items() if v['different'] or v['metrics']][:2])
    # Binary FBX exporters recalculate tangent bases. Allow four float32 epsilons exclusively there.
    for row in report.values():
        if row['metrics'] or set(row['different'])!=set(row['delta']) or any(not v['max_abs']<=4*np.finfo(np.float32).eps for v in row['delta'].values()):
            raise SystemExit(1)
if __name__=='__main__':compare(*map(Path,sys.argv[1:]))
