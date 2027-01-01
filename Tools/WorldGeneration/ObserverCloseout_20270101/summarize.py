"""Collect both local view layers and all-controller authority decisions."""
from pathlib import Path
import re,json,sys
root=Path(__file__).resolve().parents[3]
def parse(line):
    return dict((k,float(v) if '.' in v else int(v)) for k,v in re.findall(r'(\w+)=([-\d.]+)(?=\s|$)',line))
def read(batch):
    f=root/'Work/MinerDetailAudit_20270101'/batch
    result={'batch':batch,'phase':{},'issues':[]}
    for p in ('host','guest'):
        log=(f/(p+'.log')).read_text(encoding='utf8',errors='replace')
        result[p]=dict(lag='PktLag set to 45' in log,loss='PktLoss set to 1' in log,
            done=('MINAB done=1' if p=='host' else 'MINAB received=25') in log,
            errors=log.count('Error:'),ensure=log.count('Ensure condition failed'))
        if not result[p]['done'] or result[p]['errors'] or result[p]['ensure']:result['issues'].append(p+' exit')
        raw=[parse(s) for s in log.splitlines() if 'OBS view=' in s or 'OBS server=' in s]
        for step in range(6):
            stats=result['phase'].setdefault(step,{})
            if p=='host':
                a=[x for x in raw if x.get('server')==step and x['t']>=2.5]
                stats['authority']=a[-1] if a else {}
                stats['decisions']=len(a)
                want=(0,3,4,4,0) if step==3 else (1,0,4,0,6)
                if not a or any(tuple(r[k] for k in ('awake','sleeping','wagons','data','boxes'))!=want for r in a):
                    result['issues'].append(f'step {step} authority')
            r=[x for x in raw if x.get('view')==step]
            if not r:
                result['issues'].append(f'step {step} {p} no sample')
                continue
            stats[p]=r[-1]
            near=step in (0,1,5) or (step==4 if p=='host' else step==2)
            settled=r[-3:]
            def valid(x):
                if not near:return all(x[k]==0 for k in ('bound','show','tools','head','hair','chassis'))
                expected=(0,1,2) if step in (1,2) else (1,1,1)
                return (x['actors']==x['bound']==x['show']==x['head']==x['tools']==3 and
                    tuple(x[k] for k in ('A','S','C'))==expected and x['chassis']==4)
            stats[p+'_first_match']=next((x['t'] for x in r if valid(x)),None)
            if len(settled)<2 or not all(valid(x) for x in settled):result['issues'].append(f'step {step} {p} residency/look')
    for step,v in result['phase'].items():
        print(step,*(tuple(v.get(k,{}).get(t) for t in ('show','chassis','A','S','C')) for k in ('host','guest')),v.get('authority',{}).get('data'),v.get('decisions'))
    print('assessment',result['issues'],result['host'],result['guest'])
    (f/'observations.json').write_text(json.dumps(result,indent=1),encoding='utf8')
    return result
if __name__=='__main__':
    if read(sys.argv[1])['issues']:sys.exit(1)
