"""Publish passing observations outside the outstanding book/marker and network follow-ups."""
from match import *
rows=manage.extract(manage.read(manage.LIVE))
live={t[0]:t for tab in rows[1:] for t in tab}
tasks={r[0]:r for r in rows[0]}
reserved={x['case_id']for x in load('BookAndMarker')['cases']}
ops=[]
for g in ('PI-MAIN','PI-EDGE','PI-MODS','PI-OTHER'):
    verify(tasks[g][5]==manage.session()and tasks[g][3]=='进行中',g)
    good={key:t for key,t in manage.load(work/(g+'-outcomes.json')).items() if t['result']=='通过'}
    verify(not set(good)&reserved and all(live[k][:-2]==pending[k] and live[k][-2]=='受阻'for k in good),g)
    hashes={filename:manage.sha(doc/filename) for filename in ['delta.json','ServerR2.json','LoadoutsR2.json','Interfaces.json','contact.json','R2-summary.json','FeedsR2.json','DropsR2.json']}
    report=dict(id=g,scope='仅本批已通过的明细，整项仍以台账为准',cases={k:'通过'for k in good},files=[(doc/'delta.json').relative_to(ROOT).as_posix(),(doc/'R2-summary.json').relative_to(ROOT).as_posix()],observations=good,evidence=hashes)
    save(g+'-confirmed',report)
    ops.append(dict(op='result',id=g,results=[dict(case=k,receipt=(doc/(g+'-confirmed.json')).relative_to(ROOT).as_posix())for k in good]))
print([(j['id'],len(j['results']))for j in ops])
verify(sum(len(j['results'])for j in ops)==236,'checkpoint membership')
manage.write(work/'checkpoint.json',ops)
