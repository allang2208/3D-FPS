"""Publish quiver-specific mesh and attachment entries only, after reload."""
from binding import *
from shutil import copyfile
def publish_seat():
    s=ac/'Holster';a=ac/'After';view=art/'Holster'
    proof=read(view/'audit.json')
    assert not proof['errors']and proof['jobs']==397 and proof['original_entries']==151
    corners=read(art/'After/corners.json')
    assert len(corners)==298 and all(not(t['moved_more_than_1um']or t['skin_delta_over_4e5']or t['cpd_mismatch'])for r in corners.values()for t in r)
    assert all(key(r['dest'])in corners for r in aliases()if r['skin'])
    walls=read(view/'shaft_clearance.json')
    assert len(walls)==198 and min(min(q['min_side'])for q in walls)>.08
    frame=read(view/'forearms.json')
    assert len(frame)==26
    for k,v in frame.items():
        if min(min(x['packs_cm'].values())for x in v.values())<.4:raise ValueError(('arrow under cargo',k))
        if min(v['Crouch.Idle']['housing_cm'])<.15 or v['Crouch.Idle']['shaft_cm']<.65:raise ValueError(k)
    assert read(s/'items.json')==read(a/'items.json') and read(s/'player_body.json')==read(a/'player_body.json')
    before=a/'BeforeSeat'
    before.mkdir(parents=True,exist_ok=True)
    for file in ('modular_outfits.json','inventory.json','original151.json','changes.json','published.json'):
        if not (before/file).exists():copyfile(a/file,before/file)
    path=DATA/'modular_outfits.json'
    raw=path.read_bytes();current=json.loads(raw)
    edits=[]
    for p,old,new in fields(read(before/path.name),read(s/path.name)):
        if belts[-1] not in p or p[-2]not in ('rig_meshes','owner_body_meshes','quiver_motion'):raise ValueError(p)
        target=parent(current,p)
        if target[p[-1]]not in (old,new):raise ValueError(('external edit',p))
        target[p[-1]]=new;edits.append(dict(field=list(p),old=old,new=new))
    assert sum(c['field'][-2]=='rig_meshes'for c in edits)==22
    assert references(table('player_body'),current,table('items'))==references(*read3('Holster'))
    for r in aliases():
        if r['item']==belts[-1] and sha(disk(r['dest']))!=proof['details'][key(r['dest'])]['sha256']:raise RuntimeError(r['id'])
    save(s/'incremental.json',edits)
    commit_json(path,raw,current)
    assert read(path)==current
    for f in ('modular_outfits.json','inventory.json','changes.json','original151.json'):
        save(a/f,read(s/f))
    for f in ('audit.json','metrics.json','capture.json'):
        if not (art/'After/BeforeSeat'/f).exists():save(art/'After/BeforeSeat'/f,read(art/'After'/f))
        save(art/'After'/f,read(view/f))
    report=read(before/'published.json')
    report.update(quiver_revision='Holster',quiver_fields=len(edits),quiver_published=datetime.datetime.now(datetime.timezone.utc).isoformat())
    report['modular_outfits']['new']=sha(path)
    save(a/'published.json',report);save(s/'published.json',report)
    print('CARRY_SEAT_COMMIT',len(edits))
def sync():
    fs=list((cache/'Holster').glob('*_LOD*.json'))
    if len(fs)!=24:raise ValueError('incomplete')
    for p in fs:
        prev=cache/'BeforeSeat'/p.name
        if not prev.exists():save(prev,read(cache/'After'/p.name))
        save(cache/'After'/p.name,read(p))
if __name__=='__main__':
    if sys.argv[1]=='sync':sync()
    else:publish_seat()
