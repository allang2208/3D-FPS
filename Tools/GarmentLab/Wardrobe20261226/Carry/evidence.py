"""Build stage-by-stage source, UE geometry, camera and active configuration evidence."""
from binding import *
from fit_scan import contact_map
import csv,datetime
gallery=art/'Compare'
def ratio(n,k):return round(100.*n/max(k,1),4)
def scan(ver):
    levels={}
    for lod in range(4):
        bypose={}
        for pose in ['rest','Rifle.Idle','Crouch.Idle']:
            raw=read(cache/ver/(pose+'_LOD'+str(lod)+'.json'))
            assert len(raw)==286
            stats={}
            for part in ['full','mid','strap','saddle','shell','pads']:
                q=[v[part]for v in raw.values()if part in v and v[part]['n']]
                n=sum(s['n']for s in q)
                below=sum(s['penetrating']for s in q)
                above=sum(s['floating']for s in q)
                stats[part]=dict(rows=len(q),samples=n,under=below,under_pct=ratio(below,n),over=above,over_pct=ratio(above,n))
            both=read(cache/ver/('simultaneous_'+pose+'_LOD'+str(lod)+'.json'))
            assert len(both)==728
            n=sum(r['samples']for r in both.values())
            q=sum(r['deep']for r in both.values())
            stats['paired']=dict(rows=len(both),samples=n,over_1cm=q,over_1cm_pct=ratio(q,n),cases=sum(int(r['deep']>0)for r in both.values()),
                                 worst=sorted(((v['peak'],k)for k,v in both.items()if v['peak']>1.),reverse=True)[:10])
            bypose[pose]=stats
        levels[str(lod)]=bypose
    return levels
def publish():
    proof=read(art/'After/audit.json')
    rows=aliases();live=[table(n)for n in tables]
    outputs=read(ac/'After/inventory.json')
    ref=references(*live)
    assert ref==references(*read3('After'))and roster()==sets
    for k,a in outputs['assets'].items():assert sha(disk(ref[k]['ref']))==a['sha256']
    for k,q in read(ac/'Before/inventory.json')['assets'].items():assert sha(disk(q['ref']))==q['sha256']
    for name,changes in read(ac/'After/changes.json').items():
        active=table(name)
        for d in changes:
            p=d['field'];assert parent(active,p)[p[-1]]==d['new'],p
    native=read(art/'After/native_contacts.json')
    assert native['passed'] and native['gravity_movement_check']and len(native['cases'])==210 and native['fallback_cases']==14
    comps=contact_map('After')
    scripts=read(ac/'R1/surfaces.json')
    for source,v in scripts.items():
        assert sha(disk(v['ref']))==v['sha256']
        if source.startswith('/Game/'):
            assert sha(disk(source))==v['source_sha256'] and min(v['ps'],v['vs'])>0
    for a in outputs['rows']:
        g=next(g for g in sets if g['id']==a['group'])
        choice=outfit(rigged(live[1],a['rig']),rigged(live[0],a['rig']),a['rig'],g)
        if a['item']in bags:
            q=comps[a['rig'],a['item'],a['shirt']]
            assert a['selected'][0]==q['harness']and (a['selected'][1] or '')==q['rigid_mesh']
        else:assert a['selected'][0]==a['selected'][1]
    assert len(proof['ledger'])==151 and len(proof['details'])==len(rows)and not proof['errors']
    before_levels=[l for r in proof['ledger']for l in r['lods']]
    new_levels=[l for r in proof['details'].values()for l in r['result']]
    def status(q):
        return dict(lods=len(q),degenerate=sum(l['degenerate']for l in q),invalid_normals=sum(l['invalid_normals']for l in q),unbound=sum(l['unbound']for l in q),invalid_bones=sum(l['invalid_bones']for l in q),null_materials=sum(len(l['null_slots'])for l in q))
    report=dict(issued=datetime.datetime.now(datetime.timezone.utc).isoformat(),originals=len(proof['ledger']),original_lods=status(before_levels),
        source_count=len(set(r['source_key']for r in rows)),outputs=collections.Counter(r['kind']for r in rows),all_output_lods=status(new_levels),
        active_packages=len(ref),sockets=sum(len(level) for r in rows for level in r.get('mounts',[])),rwt=sum(q['barycentric']for r in rows for q in r.get('rwt',[])),
        shader_graphs=len(scripts)-1,simulations=read(author/'Cloth/Sources/Cloth/simulation.json'),
        cases=len(outputs['rows']),simultaneous=728,component_tests=len(comps),fallback=native['fallback_cases'],native_passed=native['passed'],
        measurements={v:scan(v)for v in ['Before','After']},interpretation='Projection samples in cm. Belt & webbing under -0.2, over +3. Simultaneous deep candidates use 1 cm. Cavity, raised relief and ventilation can cause projected overlap. Source and fitted counts differ where geometry changes. LOD selection clamps each part to its last available level. Held poses are not a running client.',
        files=read(ac/'locations.json'))
    for ver in ('Before','After'):
        out=art/ver/'Measurements';out.mkdir(parents=True,exist_ok=True)
        for n in (cache/ver).glob('*_LOD*.json'):save(out/n.name,read(n))
    if (gallery/'cameras.json').is_file():
        ck=read(gallery/'cameras.json')
        report.update(pairs=ck['count'],identical=ck['identical'],inspect=ck['inspect'])
    active=read(art/'After/metrics.json')
    assert set(active)==set(ref)
    report['active_geometry']=status([l for m in active.values()for l in m['lods']])
    unique={k for row in proof['ledger']for k in row['outputs']}
    assert len(unique)==169
    report['direct_replacements']=dict(meshes=len(unique),**status([l for k in unique for l in active[k]['lods']]))
    report['simultaneous_deep_hits']=read(gallery/'deep.json')
    report['saddles']={k:dict(stations=q['stations'],over3cm_pct=q['over3cm_pct'],missing=q['missing'])for k,q in read(gallery/'saddles.json').items()}
    inputs=read(ac/'After/original151.json')
    master=read(review/'Release/report.json')['untouched_accessories']
    assert [row['source'].split('.')[0]for row in inputs]==[n.split('.')[0]for n in master]
    assert not ({key(x)for x in master}&set(ref))
    assert {key(r['dest'])for r in rows}==set(proof['details'])
    for phase in ['Before','After']:
        d=read(art/phase/'defaults.json')
        assert len(d)==28
        report[phase+'_default_probes']=sum(len(row)for row in d.values())
    for q in comps.values():
        assert q['stop_settled']and q['separation_within_limit']and len(q['current_and_previous_wpo'])==30
    corners=read(art/'After/corners.json')
    assert set(corners)=={key(row['dest'])for row in rows if row['skin']}
    report['original_corner_checks']={k:sum(q[k]for entry in corners.values()for q in entry)for k in ['original_corners','moved_more_than_1um','cpd_mismatch','skin_delta_over_4e5']}
    reg=read(P/'Tools/BackpackFit/fit_registry.json')['routes']
    affected=read(ac/'After/BackpackFit/affected.json')
    assert len(affected['registered'])==210 and all(k in reg for k in affected['registered'])
    assert all(reg[r['route']]==r['new']for r in affected['changes'])
    report['pack_registry_count']=len(affected['registered'])
    archive=read(author/'Cloth/source.json')
    assert sha(author/'Cloth'/archive['file'])==archive['sha256']
    report['source_archive']={k:archive[k]for k in ('file','sha256','files','bytes')}
    arrows=read(ac/'Finish/arrows.json')
    checks=[m for x in arrows['checks']for m in x['measurements']]
    assert len(checks)==198 and min(min(x['after']) for x in checks)>.12
    report['quiver']=dict(fits=len(arrows['checks']),placements=len(checks)*5,sections_per_placement=100,
      min_wall_clearance_cm=min(min(x['after']) for x in checks),min_floor_clearance_cm=min(q['floor']for q in checks))
    if (ac/'Holster/published.json').exists():
        walls=read(art/'Holster/shaft_clearance.json')
        arms=read(art/'Holster/forearms.json')
        assert len(walls)==198 and len(arms)==26
        report['quiver'].update(min_wall_clearance_cm=min(min(t['min_side']) for t in walls),min_floor_clearance_cm=min(t['floor_cm']for t in walls),
            min_crouch_forearm_to_shaft_sample_cm=min(v['Crouch.Idle']['shaft_cm']for v in arms.values()),
            min_crouch_forearm_to_housing_sample_cm=min(min(v['Crouch.Idle']['housing_cm'])for v in arms.values()),
            min_pack_to_arrow_sample_cm=min(min(p['packs_cm'].values())for q in arms.values()for p in q.values()))
    save(gallery/'report.json',report)
    print('CARRY_PROOF',report['outputs'],report['all_output_lods'],report['active_packages'])
if __name__=='__main__':publish()
