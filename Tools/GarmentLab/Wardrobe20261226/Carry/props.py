"""Individual pickup, fallback and contact views, using the same neutral studio for both passes."""
from pathlib import Path
exec(compile(Path(__file__).with_name('photos.py').read_text(encoding='utf-8-sig').split('def render(g,rig):')[0],__file__,'exec'))
def aliases():
    rows=db.read(db.ac/'R1/jobs.json')
    changes=db.ac/'R1/replacements.json'
    if changes.exists():
        links=db.read(changes)
        for r in rows:r.update(links.get(r['id'],{}))
    return rows
out=root/job/'Companions';out.mkdir(parents=True,exist_ok=True)
prior=root/'Before/Companions/cameras.json'
before=read(prior)if job!='Before'else {}
cameras=read(out/'cameras.json')if (out/'cameras.json').exists()else {}
for r in aliases():
    if r['kind']!='Companions'and not r.get('companion'):continue
    asset_ref=r['source']if job=='Before'else r['dest']
    mark=r['source_key'];name=r.get('companion',r['id'])
    if mark in cameras and (out/(mark+'.png')).is_file():continue
    belt=r['item']in db.belts
    z=104.
    if r['skin']:
        c=skin(asset_ref)
        z=119.
        distance=175.
    else:
        a=stat(asset_ref);move(a,[0.,0.,z],[0.,0.,0.,1.])
        distance=184.
        if 'Contact'in name:z-=4.
        if 'Alice'in name:distance=152.
        if 'SlingPouch'in name:distance=94.
        if belt:distance=130. if 'Quiver'in name else 100.
    eye=V(.51*distance,(.83 if belt or 'Contact'in name else -.83)*distance,z+distance*.22)
    shoot(mark,eye,V(0.,0.,z),34.)
    reset();gc.collect();u.GuardPoseLibrary.free_batch()
    u.log('CARRY_PROP '+name+' '+str(len(cameras)))
if len(cameras)!=25:raise RuntimeError('incomplete props')
