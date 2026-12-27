"""Refresh only signatures that correspond to actual newly mounted output packages."""
from binding import *
import runpy
def register(ver):
    pub=read(ac/ver/'published.json')
    if pub['status']!='saved_and_integrated':raise RuntimeError('no publication')
    root=ac/ver/'BackpackFit'
    os.environ['BACKPACK_FIT_RUN_DIR']=str(root)
    os.environ['BACKPACK_FIT_CLEAN_BASE']='0'
    sys.path.insert(0,str(P/'Tools/BackpackFit'))
    from pending import REG,signatures
    runpy.run_path(str(P/'Tools/BackpackFit/prepare.py'),run_name='__main__')
    production=read(root/'plan.json')
    new={k['dest']for k in aliases() if k['item']in bags}
    if len(production['rows'])!=210:raise ValueError('reconcile new bag/garment roster')
    eligible=[r for r in production['rows'] if r['mesh']in new or r.get('rigid_mesh')in new]
    contacts=contact_map(ver)
    for r in eligible:
        q=contacts[r['rig'],r['item'],r['shirt']]
        assert q['harness']==r['mesh'] and q['rigid_mesh']==(r.get('rigid_mesh') or '')
    production['rows']=eligible
    stamps=signatures(production)
    if len(stamps)<182:raise ValueError(len(stamps))
    live=REG.read_bytes()
    config=json.loads(live)
    prior=config['routes']
    initial=root/'registry_before.json'
    if not initial.exists():initial.write_bytes(live)
    changes=[dict(route=k,old=prior.get(k),new=v)for k,v in stamps.items()if prior.get(k)!=v]
    if (root/'affected.json').exists()and not (root/'first_affected.json').exists():save(root/'first_affected.json',read(root/'affected.json'))
    save(root/'affected.json',dict(registered=list(stamps),changes=changes))
    if changes:
        prior.update(stamps);config['revision']='Wardrobe20261226_Carry'
        commit_json(REG,live,config)
    if not all(read(REG)['routes'].get(k)==v for k,v in stamps.items()):raise RuntimeError('registry conflict')
    print('CARRY_ROUTES',len(stamps),'registered;',len(changes),'changed')
if __name__=='__main__':register('After')
