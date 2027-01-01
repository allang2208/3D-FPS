"""Summaries exclusively over measured branches; no pass is inferred from process exit alone."""
from pathlib import Path
import re,csv,sys,json,collections,statistics
from summary import WORK,parse,rows
def record(name):
    d=WORK/name
    ref=json.loads((d/'data.json').read_bytes())
    surf=json.loads((d/'surface.json').read_bytes())
    role=ref['render']
    lines=list(rows(d/(role+'.log')))
    f={'batch':name,'render':role,'old':ref['original'],'perf':ref['perf'],'geometry':{},'live':{},'actors':{}}
    for st,title in ((2,'挖矿'),(3,'搬运'),(5,'左上'),(6,'驾车'),(7,'左下'),(8,'右上'),(9,'驾车二'),(10,'右下'),(11,'入座')):
        for k in ('Smith','Artisan','Carpenter'):
            subset=[x for x in surf if x['stage']==st and x['suit']==k]
            f['geometry'].setdefault(k,{})[title]=dict(n=len(subset),hand=sum(bool(x['hand']) for x in subset),
               hand_edges_peak=max((x['hand'] for x in subset),default=None),
               forearm_other_than_shirt=sum(bool(set(x['arm_slots'])-{'0'}) for x in subset),
               min_floor=min((x['sole'] for x in subset),default=None),
               seat=min((x['seat_delta'] for x in subset if 'seat_delta' in x),default=None))
    f['samples']=len(surf)
    f['crossed']=sum(bool(x['hand']) for x in surf)
    f['arm_other']=sum(bool(set(x['arm_slots'])-{'0'}) for x in surf)
    for k,v in ref['peers'].items():
        f['actors'][k]=dict(phases=len(v['phases']),remaining=v['remaining'],ores=v['ore'],pickup=v['pickup'],drop=v['drop'],
            far={i:v['scenes'].get(i,{}) for i in ('16','17','18')})
    stock={'sulfurOre':'3','leadOre':'4','tungstenOre':'5'}
    host=f['actors']['host']
    assert len(host['pickup'])==len(host['drop'])==3
    assert {a['pickup']:a['taker'] for a in host['pickup']}==stock
    assert all(a['ok']=='1' and a['replay']==a['giver']=='0' for a in host['pickup'])
    assert all(a['ok']=='1' and a['left']=='0' for a in host['drop'])
    for peer in f['actors'].values():
        assert {r['def']:r['amount'] for r in peer['ores']}==stock and peer['remaining']==['remaining=0']
    poses=[parse(l) for l in lines if l.startswith('pose ')]
    for row in poses:row.update(step=int(row['file'][:2]),wear=row['file'].split('_')[-1])
    grip=[p for p in poses if p['step'] in (1,2,12,13,14,18,19) and p['held']=='1' and p['state']=='2']
    f['grips']=len(grip)
    f['grip_error']=max((float(p['grip']) for p in grip),default=None)
    f['angle']=max((float(p['ang']) for p in grip),default=None)
    f['arm_mats']=sorted(set(parse(l)['arm_mat'] for l in lines if l.startswith('binding ')))
    for k in ('Artisan','Smith','Carpenter'):
        pp=[p for p in poses if p['wear']==k]
        f['live'][k]=dict(held=[int(p['held']) for p in grip if p['wear']==k],screens=sorted(set(p['lod'] for p in pp if 12<=p['step']<=15)))
    staircase=[]
    for p in poses:
        if p['step']==24 and p['wear']=='Smith' and (not staircase or staircase[-1][0]!=p['lod']):
            staircase.append((p['lod'],float(p['t'])))
    f['sweep']=staircase
    f['mips_end']=[l for l in lines if l.startswith('resident stage=24')][-1:]
    f['d3d12']=sum(1 for l in (d/(role+'.log')).read_text(encoding='utf-8-sig',errors='replace').splitlines() if 'LogD3D12RHI:' in l)
    for a in ('host','guest'):
        s=(d/(a+'.log')).read_text(encoding='utf-8-sig',errors='replace')
        f['actors'][a].update(lag='PktLag set to 45' in s,loss='PktLoss set to 1' in s,ensures=s.count('Ensure condition failed'),errors=s.count('Error:'))
    (d/'evidence.json').write_text(json.dumps(f,indent=1,ensure_ascii=False),encoding='utf8')
    print(name,role,[(k,v.get('fps'),v.get('p95_ms'),v.get('vram_mib')) for k,v in ref['perf'].items() if k in ('1','14','15','19')],f['samples'],f['crossed'],f['arm_other'],f['grips'],f['grip_error'],f['angle'],f['sweep'],f['arm_mats'])
    return f
if __name__=='__main__':
    for n in sys.argv[1:]:record(n)
