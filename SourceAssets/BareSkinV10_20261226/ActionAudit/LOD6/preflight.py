"""Validate staged/current assets and fresh UE readback against the original rendering data."""
from assemble import *
from collections import Counter
import os
def rows(path):
    return {s['k']:s for s in load(path)}
def verify_staging():
    manifest={}
    for k,meta in catalog().items():
        root=V/meta['batch'];src=asset(meta['path']);backup=Path(meta['backup'])
        assert src.stat().st_size==backup.stat().st_size and sha(src)==sha(backup)==meta['source'],('source drift',k)
        dest=root/'assets'/(k+'.uasset')
        assert dest.is_file()and dest.stat().st_size>100000,(k,'missing candidate')
        manifest[k]=dict(meta,stage=sha(dest))
    save(V/'staged.json',manifest)
    print('Originals unchanged',len(manifest))
def validate(shape,initial):
    errors=[]
    if len(shape['levels'])<3:errors.append('insufficient')
    for q in shape['levels']:
        if q['invalid_morph']or q['bad_weights']or q['nonfinite']or q['degenerate']:errors.append('invalid')
        if q['flat_uv']:errors.append(f"flat-{q['lod']}:{q['flat_uv']}")
        if q['lod'] and q['active']<min(8,shape['levels'][0]['active']):errors.append('sparse')
    return errors
def verify_geometry():
    records={};unexpected={}
    for k,r in catalog().items():
        b=r['batch']
        data=audit(k,b)
        records[k]=data
        flags=validate(data,k)+data['faults']
        if flags:unexpected[k]=flags
    print('geometry',len(records),'issues',len(unexpected),flush=True)
    save(V/'surface-gates.json',records)
    if unexpected:print(list(unexpected.items())[:12])
    assert not unexpected,unexpected
    return unexpected
def verify_readback(batch):
    records=load(V/'staged.json')
    issues={};summary={}
    for k in list(live)+[glove]+([blue]if blue in records else []):
        f=V/batch/'data'/(k+'.bin')
        source=V/records[k]['batch']/'data'/f.name if k in records else V/'survey/data'/f.name
        if batch=='readback':source=V/('blueChecked/data' if k==blue else 'pitChecked/data' if k in load(V/'renewed.json') else 'checked/data')/f.name
        if not f.is_file():issues[k]='missing';continue
        if sha(f)!=sha(source):
            if batch=='readback':issues[k]='published data differ from staged readback'
            a=read(source);b=read(f)
            diff=compare(a,b)
            differ=[]
            for j,(x,y)in enumerate(zip(a.lod,b.lod)):
                if not np.array_equal(x.v,y.v)or not np.array_equal(x.t,y.t)or x.m.keys()!=y.m.keys()or any(not np.array_equal(x.m[n],y.m[n])for n in x.m):differ.append(j)
                if x.screen!=y.screen or x.remap!=y.remap:differ.append(j)
            if not all(diff.values())or differ:issues[k]=[diff,differ]
        summary[k]=sha(f)
    save(V/(batch+'-verify.json'),{'hashes':summary,'issues':issues})
    conflicts=[r for r in resolve([batch])if r['conflicts']or r['invalid']]
    print('fresh readback',len(summary),len(issues),'material conflicts',len(conflicts),list(issues.items())[:5])
    assert not issues and not conflicts
if __name__=='__main__':
    if sys.argv[1]=='sources':verify_staging()
    elif sys.argv[1]=='geometry':verify_geometry()
    else:verify_readback(sys.argv[1])
