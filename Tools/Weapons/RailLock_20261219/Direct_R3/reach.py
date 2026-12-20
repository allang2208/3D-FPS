"""Compare housing reach along the installed rail normal, using the actual UE assembly outputs."""
from common import *
old=batch.parent/'Wrap_R2'
sol=json.loads((batch/'placements.json').read_text())
lift=json.loads((old/'calibrated.json').read_text())
plan=json.loads((batch/'Inputs/plan.json').read_text())
dirs={name(d):d for d in body_files()}
report={}
for label,rec in sol.items():
    st,tag=label.rsplit('_',1);gear=plan[label]['kind'];folder=dirs[st]
    v,index=part(old/'Fitted'/folder.name,gear)
    oldx=float(v[index.ravel(),0].max()+lift[st+'_RL']['lift']-plan[label]['ref'][0])
    path=batch/'Game'/folder.name/(gear+'.bin')
    if path.exists():
        p,t=raw(path)
        newx=float(p[t.ravel(),0].max()-sol[st+'_RL']['datum'][0])
    else:
        p,t=get(w/(tag+'_bare.npz'))
        newx=float(p[t.ravel(),0].max()-rec['datum'][0])
    report[label]=dict(old_mm=round(oldx,4),new_mm=round(newx,4),inward_mm=round(oldx-newx,4),from_game=path.exists())
for k in donors:
    d=[p['inward_mm'] for label,p in report.items() if label.endswith(k)]
    print(k,min(d),max(d))
print('Game',sum(r['from_game'] for r in report.values()))
(batch/'reach.json').write_text(json.dumps(report,indent=2))
