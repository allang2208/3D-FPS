"""Collect an immutable, per-branch handoff, with source and saved-game evidence."""
from publish import *
import csv

def record():
    rec=load(PROOF/'Release.json')
    candidate=load(PROOF/('Candidate-'+rec['approved']['ticket']+'.json'))
    replay=ROOT/'Work/LeatherPantsReplay-20270102/Replay.json'
    topology=load(WORK/'Topology/TopologyManifest.json')
    if load(replay)['outputs']!=topology['indices']:raise ValueError('Topology source not reproducible')
    save(PROOF/'IndependentReplay.json',load(replay))
    save(PROOF/'Manifest.json',topology)
    old=sum(r['previous']['bytes']for r in candidate)
    new=sum(r['candidate']['bytes']for r in candidate)
    report=PROOF/'Levels.csv'
    names={'regular':'普通','short':'短靴','tall':'高靴','regular-robe':'法袍内穿普通','short-robe':'法袍内穿短靴','tall-robe':'法袍内穿高靴','world_mesh':'掉落','ue_equipment_icon_mesh':'背包陈列'}
    identities=[]
    with report.open('x',encoding='utf-8-sig',newline='')as f:
        writer=csv.writer(f)
        writer.writerow(['物品','角色','分支','UE 包名','旧近景','新近景','旧中景','新中景','旧远景','新远景','旧近景顶点','新近景顶点','屏幕尺寸','材质槽','现役 SHA-256'])
        for q,d in selection.items():
            a,b=rec['baseline'][q],rec['production'][q]
            if any(len(l['parts'])!=6 or min(l['parts'])<=0 for l in b):raise ValueError(q)
            h=sha(physical(q))
            if h!=next(v['release']for v in rec['approved']['releases']if v['package']==q):raise ValueError(q)
            writer.writerow([ITEM,d.get('person','共用'),names[d['style']],q,a[0]['triangles'],b[0]['triangles'],a[1]['triangles'],b[1]['triangles'],a[2]['triangles'],b[2]['triangles'],a[0]['vertices'],b[0]['vertices'],' / '.join(str(level['screen'])for level in b),6,h])
            identities.append(dict(package=q,before=d['old'],after=h,branch=names[d['style']],wearer=d.get('person'),boots=d.get('boots'),levels=b))
    for p in [WORK/'Build01.json',WORK/'Capture01.log',*WORK.glob('Bake-*.log'),*WORK.glob('Readback-*.log')]:
        if p.exists():
            out=PROOF/'Native'/p.name;out.parent.mkdir(parents=True,exist_ok=True)
            with out.open('xb')as f:f.write(p.read_bytes())
    for phase in ('Capture','Bake','Readback'):
        session=load(PROOF/'Capture.json')['ticket'] if phase=='Capture'else rec['approved']['ticket']
        p=WORK/phase/session/'levels.tsv'
        with (PROOF/'Native'/(phase+'.tsv')).open('xb')as f:f.write(p.read_bytes())
    member=load(PROOF/'ContactBands.json')
    bands=[c for b in member.values()for c in b.get('contactBands',[])]
    if any(b['maxAxisDeltaCm']!=0 for b in member.values())or any(t['missing']for t in bands):raise ValueError('Protected seam lost')
    index=dict(boundary='ue_leather_pants and its active boot and robe variants, shared body use, world and inventory companions',revision=BATCH,packages=identities,
        originalBytes=old,productionBytes=new,solver=(TOOLS/'panels.mjs').relative_to(ROOT).as_posix(),source=(MOTHER/'PanelSources.zip').as_posix(),
        highNative=(MOTHER/'NativeHighSurface.zip').as_posix(),replay=(TOOLS/'restore.py').relative_to(ROOT).as_posix(),originalBackup=NAS.as_posix(),sharedPolicy=rec['sharedPolicy'],
        contactPoints=sum(t['points']for t in bands),contactMissing=0,sixBoxAxisDelta=0,
        compiled=load(WORK/'Build01.json')['Batch'],capture=load(PROOF/'Capture.json')['ticket'],native=rec['approved']['ticket'],resolution='Readback policy mismatch resolved from exact initial section table against the retained shared DA_Wear_World_leather asset. See PolicyDiff.json.',
        report=report.as_posix(),testedInGame=False,visualAcceptance=False)
    save(PROOF/'Edition.json',index)
    save(MOTHER/'Edition.json',index)
    print('Edition',old,new,old-new,index['contactPoints'],len(identities))
if __name__=='__main__':record()
