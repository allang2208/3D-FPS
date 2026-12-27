"""Animation, timing, reach and release checks. Run in the CombatR6 environment."""
import sys,json,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'FlightReview'))
from motion import *
from shots import moves,travel
quarter=json.loads((work/'ue-quarter.json').read_bytes())
meta=json.loads((batch.parent/'installed.json').read_bytes())
backup=json.loads((batch.parent/'Before/manifest.json').read_text(encoding='utf-8-sig'))
pose=project/'Content/Monsters/CrimsonAntlerMoth/Animations'
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
stats={'clips':{},'samples_hz':240,'other_packages':0}
for row in backup:
    if not row['path'].endswith('.uasset'):continue
    asset=project/row['path']
    if asset.stem in meta:
        k=asset.stem.replace('AS_CrimsonAntlerMoth_','')
        assert digest(asset)==meta[asset.stem]['sha256']==data['sha256'][k]
        assert digest(src/'FBX_UE5_CM'/(asset.stem+'.fbx'))==meta[asset.stem]['fbx_sha256']
    else:
        assert row['sha256'].lower()==digest(asset)
        stats['other_packages']+=1
assert stats['other_packages']==8 and len(meta)==5
for key,clip,_,num,event in moves:
    main=ue[clip]
    sub=mirror@toframe(quarter[clip])@np.linalg.inv(rest)@mirror
    assert np.all(np.isfinite(sub))
    assert len(main)==(85 if key=='gust' else num+1)
    assert (len(main)-1)*4==len(sub)-1
    center=pos(sub,'thorax')
    root=pos(sub,'root')
    span=np.ptp(root,axis=0)
    def peak(a):return float(np.max(np.linalg.norm(a,axis=-1)))
    maxstep=peak(np.diff(center,axis=0))
    steps=np.linalg.norm(np.diff(np.stack([pos(sub,n) for n in bones]),axis=1),axis=-1)
    # Sample skin on all authored frames. Check intersample minima around low paws.
    lo=np.array([skin(x)[:,2].min()+58.2 for x in main])
    mins=[skin(sub[f])[:,2].min()+58.2 for f in range(len(sub)) if lo[f//4]<10]
    lowest=float(min([lo.min()]+mins))
    reach=[]
    for mask,a,b in {'ram':[('antenna',21,35)],'sweep':[('wing_l',19,27),('wing_r',43,52)],'dive':[('leg_fore',33,43)]}.get(key,[]):
        ids=np.flatnonzero(np.isin(geom['groups'],[j for j,n in enumerate(bones) if n.startswith(mask)]))
        ex=[skin(x,ids)[:,0].max() for x in main[a:b+1]]
        reach.append((mask,int(np.argmax(ex))+a,round(float(max(ex)),2)))
    endpoints=[travel(key,t/60) for t in range(num+1)]
    totals=[]
    for hz in (15,20,30,60,90,120):
        s=0.
        for i in range(hz*2):
            s+=travel(key,(i+1)/hz)-travel(key,i/hz)
        totals.append(s)
    assert np.ptp(totals)<.01
    info=dict(frames=len(main),root_cm=np.round(span,2).tolist(),ground_cm=round(lowest,3),
              peak_chest_step=round(maxstep,3),peak_joint_step=round(float(steps.max()),3),
              peak_contact_frames=reach,unobstructed_cm=round(max(endpoints),1))
    print(key,info,flush=True)
    stats['clips'][key]=info
    assert lowest>-.5 and maxstep<6
    if key=='dive':assert span[2]>80
(work/'measure.json').write_text(json.dumps(stats,indent=2))
