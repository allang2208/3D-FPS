from pathlib import Path
import json, re
base=Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-PlanA48")
import statistics, csv
def pct(vals,q):
    s=sorted(vals);i=(len(s)-1)*q
    return s[int(i)]+(s[min(len(s)-1,int(i)+1)]-s[int(i)])*(i-int(i))
def join(view):
    x,y,z=[r[view] for r in reports]
    assert x['camera']==y['camera']==z['camera']
    diffs=x['gpu_ms']['deltas']+y['gpu_ms']['deltas']+z['gpu_ms']['deltas']
    numbers={}
    for version in ('V47','V48'):
        numbers[version]={}
        for k in ('gpu_ms','wall_ms','game_ms','draw_ms'):
            vals=[float(i[k]) for i in both if i['view']==view and i['variant']==version and float(i[k])>0]
            numbers[version][k]=dict(p50=round(pct(vals,.50),5),p95=round(pct(vals,.95),5),n=len(vals))
    return dict(camera=x['camera'],byVersion=numbers,gpu_ms=dict(deltas=diffs,paired_median=statistics.median(diffs)))
reports=[json.loads((base/b/'stats.json').read_text()) for b in ('Day','Repeat','Check')]
both=[i for b in ('Day','Repeat','Check') for i in csv.DictReader((base/b/'frames.csv').open(encoding='utf-8-sig'))]
rows={view:join(view) for view in reports[0]}
(base/'combined.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
cams={'Near':'近景　1.39 m','Middle':'中景　5.76 m','Court':'中庭　12.64 m','Far':'远景　20.65 m','Raking':'沿墙　0.78 m'}
table=''
for view,name in cams.items():
    r=rows[view];a,b=[r['byVersion'][k] for k in ('V47','V48')]
    t=lambda v,k,p:v[k+'_ms'][p]
    p=lambda v:t(v,'gpu','p50')
    q=lambda v:t(v,'gpu','p95')
    f=lambda v:t(v,'wall','p50')
    assert t(a,'gpu','n')==1200 and t(b,'gpu','n')==1200
    table+=f"<tr><td>{name}</td><td>{p(a):.2f}</td><td>{p(b):.2f}</td><td>{p(b)-p(a):+.2f}</td><td>{r['gpu_ms']['paired_median']:+.2f}</td><td>{q(a):.2f} → {q(b):.2f}</td><td>{f(a):.2f} → {f(b):.2f}</td></tr>"
for batch in ['Day','Dusk','Repeat','Check']:
    result=(base/batch/'run.txt').read_text(encoding='utf8')
    assert 'FINISH reason=complete failures=0' in result
    for n in cams:
        pair=re.findall('SHOT '+n+'_[^ ]+ (at=.*)',result)
        assert len(pair)==2 and pair[0]==pair[1]==rows[n]['camera']
        for version in ['V47','V48']:
            assert (base/batch/(n+'_'+version+'.png')).stat().st_size>1000
page=(Path(__file__).parent/'gallery.html').read_text(encoding='utf8')
(base/'index.html').write_text(page.replace('<!--data-->',table),encoding='utf8')
for cam,r in rows.items():
    a,b=r['byVersion'].values()
    print(cam,*[round(a['gpu_ms']['p50'],3),round(b['gpu_ms']['p50'],3),round(b['gpu_ms']['p50']-a['gpu_ms']['p50'],3),round(r['gpu_ms']['paired_median'],3),a['gpu_ms']['p95'],b['gpu_ms']['p95'],a['wall_ms']['p50'],b['wall_ms']['p50']])
