"""Summarize paired captures without mixing the two GPUs/processes or the telemetry intervals."""
from pathlib import Path
import sys,csv,json,re,statistics,collections
import numpy as np
ROOT=Path(__file__).resolve().parents[3]
WORK=ROOT/'Work/MinerDetailAudit_20270101'
def parse(s):
    return {k:v for k,v in re.findall(r'(\w+)=([^\s]+)',s)}
def rows(path):
    with path.open('r',encoding='utf-8-sig',errors='replace') as f:
        for line in f:
            if 'MINAB ' in line:yield line.split('MINAB ',1)[1].strip()
def report(folder):
    d=json.loads((folder/'summary.json').read_text(encoding='utf-8-sig'))
    m=list(csv.DictReader((folder/'memory.csv').open(encoding='utf-8-sig')))
    d['peers']={}
    for role in ('host','guest'):
        lines=list(rows(folder/(role+'.log')))
        data={k:[parse(a) for a in lines if a.startswith(k+('=' if k in ('drop','pickup') else ' '))]
              for k in ['pose','scene','timing','resident','ore','map','pickup','drop']}
        groups=collections.defaultdict(list)
        for row in data['pose']:
            a,b,c=row['file'].split('_')
            groups[(int(a),c)].append(row)
        actions={}
        for (a,c),rs in groups.items():
            held=[r for r in rs if int(r['held'])]
            states=collections.Counter(int(r['state']) for r in rs)
            actions.setdefault(a,{})[c]=dict(samples=len(rs),states=states,held=len(held),
                tool=sorted(set(r['tool'] for r in held)),lod=sorted(set(int(r['lod']) for r in rs)),
                phase=[min(float(r['phase']) for r in rs),max(float(r['phase']) for r in rs)],
                grip_cm=max([float(r['grip']) for r in held] or [-1]),angle_deg=max([float(r['ang']) for r in held] or [-1]))
        scenes={}
        for a in sorted(set(int(r['step']) for r in data['scene'])):
            rr=[r for r in data['scene'] if int(r['step'])==a]
            scenes[a]={'end':rr[-1],'first_empty':next((r['t'] for r in rr if r['loaded']=='0'),None),
                'first_full':next((r['t'] for r in rr if r['visible']=='3'),None)}
        d['peers'][role]=dict(scenes=scenes,actions=actions,pickup=data['pickup'],ore=data['ore'],drop=data['drop'],
            remaining=[s for s in lines if s.startswith('remaining=')][-1:],phases=[s for s in lines if s.startswith('received=')])
        if role!=d['render']:continue
        perf={}
        for a in [0,1,2,3,5,7,11,12,13,14,15,16,17,18,19,20,21,22]:
            frame=[r for r in data['timing'] if int(r['step'])==a and float(r['t'])>(2.0 if a in (1,19) else .85)]
            memory=[v for v in m if int(v['phase'])==a and v['dedicated']]
            tm=[r for r in data['resident'] if int(r['stage'])==a]
            p=perf[a]={}
            if frame:
                dt=[float(v['ms']) for v in frame]
                p.update(frames=len(frame),fps=round(1000/statistics.mean(dt),2),p95_ms=round(float(np.percentile(dt,95)),2),
                     **{k:round(statistics.median(float(v[k]) for v in frame),3) for k in ('gpu','gt','rt')})
            if memory:
                p.update(vram_mib=round(statistics.median(int(v['dedicated']) for v in memory)/2**20,2),
                     vram_peak=round(max(int(v['dedicated']) for v in memory)/2**20,2),polls=len(memory),
                     total_gpu_mib=round(statistics.median(int(v['device_mib']) for v in memory),1))
            if tm:
                p.update(**{k+'_mib':round(int(tm[-1][k])/2**20,3) for k in ('base','new')},count=tm[-1]['count'])
        d['perf']=perf
        d['panel']={p.name:p.stat().st_size for p in (folder/role/'Saved/MinerResults').glob('*.png')}
    (folder/'data.json').write_text(json.dumps(d,indent=1),encoding='utf8')
    print(folder.name,d['render'],d['host'],d['client'],d['perf'].get(1),d['perf'].get(19),len(d['panel']))
    for role,peer in d['peers'].items():
        print(role,[(s,r['end']['loaded'],r['end']['visible'],r['end']['tool']) for s,r in peer['scenes'].items() if s in (2,3,5,11,13,15,16,17,18,19)],peer['remaining'])
    return d
if __name__=='__main__':
    for arg in sys.argv[1:]:report(WORK/arg)
