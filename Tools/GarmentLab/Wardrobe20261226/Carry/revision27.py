"""Re-evaluate replacement harnesses before publication. Rigid cargo and support bindings must be identical."""
from scan27 import *
from routes27 import assemble
from schedule27 import build
import importlib.util
spec=importlib.util.spec_from_file_location('local_report',tools/'evidence.py')
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
def update():
    ver='Contact27'
    if (stage/'published.json').exists():raise RuntimeError('Existing release')
    orig=read(stage/'Contact27_WebFinal/saved.json')
    adjusted=read(stage/'Contact27_GuardEdge/saved.json')
    assert len(adjusted)==10
    for k,r in adjusted.items():
        assert orig[k]['source']==r['source']and r.get('support')==orig[k].get('support')
        assert not read(deliver/'Contact27_GuardEdge.json')[k]['issues']
    assemble(ver,['Hip02','Contact27_WebFinal','Contact27_PadFinal','Contact27_Waist02','Contact27_GuardEdge'])
    build()
    cs=contact_map(ver)
    counts=collections.Counter()
    g=sets[3]
    for lod in range(4):
        for pose in ('rest','Rifle.Idle','Crouch.Idle'):
            name=pose+'_LOD'+str(lod)+'.json'
            data=read(cache/ver/name)
            for r in adjusted.values():
                sex=r['sex'];item=r['item']
                q=cs[sex,item,g['pieces'][1]]
                assert r['dest']==q['harness']
                f=fields('Before',sex,g,pose)
                label='/'.join([sex,g['id'],item])
                old=data[label]
                new=pack_points(q['harness'],sex,pose,q,f,lod)
                updated=dict(kind='pack',ref=q['harness'],rigid=q['rigid_mesh'] or None,**dict(zip(('shell','pads','strap','saddle'),map(sampling,new))))
                assert old['rigid']==updated['rigid'] and old['pads']==updated['pads']and old['saddle']==updated['saddle']
                for metric in ['penetrating','floating']:
                    counts[metric]+=updated['strap'][metric]-old['strap'][metric]
                data[label]=updated
            save(cache/ver/name,data)
            save(deliver/'Measurements'/name,data)
    save(deliver/'assessment.json',{s:mod.scan(s)for s in ('After',ver)})
    print('GUARD_EDGE_120',counts)
if __name__=='__main__':update()
