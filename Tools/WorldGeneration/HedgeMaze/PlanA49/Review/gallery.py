from pathlib import Path
import json,re
base=Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-PlanA49")
records=json.loads((base/'FinalDay/stats.json').read_text(encoding='utf8'))
labels=['近景','中景','中庭','远景','沿墙','门洞','通道','石柱','墙角']
assert len(records)==len(labels)
table=''
for label,(cam,r) in zip(labels,records.items()):
    v=r['byVersion']
    a,b=[v[k] for k in ('V48','V49')]
    assert a['gpu_ms']['n']==b['gpu_ms']['n']==400
    p,q=[i['gpu_ms']['p50'] for i in (a,b)]
    x,y=[i['gpu_ms']['p95'] for i in (a,b)]
    u,w=[i['wall_ms']['p50'] for i in (a,b)]
    diff=r['gpu_ms']['paired_median']
    table+=f"<tr><td>{label}</td><td>{p:.2f}</td><td>{q:.2f}</td><td>{q-p:+.2f}</td><td>{diff:+.2f}</td><td>{x:.2f} → {y:.2f}</td><td>{u:.2f} → {w:.2f}</td></tr>"
    for run in ['FinalDay','FinalDusk']:
        folder=base/run
        trace=(folder/'run.txt').read_text(encoding='utf8')
        shots=re.findall('SHOT '+cam+'_[^ ]+ (at=.*)',trace)
        assert 'FINISH reason=complete failures=0' in trace
        assert len(shots)==2 and shots[0]==shots[1]==r['camera']
        for image in [cam+'_V48',cam+'_V49','Compare_'+cam]:
            assert (folder/(image+'.png')).stat().st_size>1000
    print(cam, round(q-p,3),diff,round(y-x,3))
run=(base/'Seeds/run.txt').read_text(encoding='utf8')
log=(base/'Seeds/game.log').read_text(encoding='utf8',errors='replace')
assert 'FINISH reason=complete failures=0' in run
layouts=''
total={}
for row in [s for s in run.splitlines() if s.startswith('AUDIT')]:
    d={k:int(val) for k,val in re.findall(r'(\w+)=(\d+)',row)}
    seed=d['seed']
    assert d['valid']==1 and d['missing']==0 and d['missingDoors']==0 and d['badFlanks']==0
    turns=re.findall(f'V49 seed={seed} bays=[0-9]+ turns=([0-9]+)',log)
    d['turns']=int(turns[-1])
    rooms=re.findall(f'LAND {seed} (T[1-6]) .*ground=1',run)
    assert len(set(rooms))==6
    for code in rooms:
        assert re.search(r'Teleported to '+code+' .*?Seed='+str(seed)+r'\]',log)
    cells=''
    for key,shot in [('rooms','T6'),('corridors','Corridor'),('bodies','View'),('doors','Portal'),('turns','Corner'),('pillars','Pillar')]:
        total[key]=total.get(key,0)+d[key]
        file=f'{seed}_{shot}.png' if shot!='View' else f'View_{seed}.png'
        assert (base/'Seeds'/file).is_file()
        cells+=f'<td><a href="Seeds/{file}">{d[key]}</a></td>'
    layouts+=f'<tr><td><a href="Seeds/{seed}.json">{seed}</a></td>{cells}<td>6 / 6</td></tr>'
assert layouts.count('<tr>')==5
print(total)
page=(Path(__file__).parent/'gallery.html').read_text(encoding='utf8')
(base/'index.html').write_text(page.replace('<!--layout-->',layouts).replace('<!--data-->',table),encoding='utf8')
