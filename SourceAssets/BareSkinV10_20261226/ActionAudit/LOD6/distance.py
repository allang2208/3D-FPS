"""Check actual automatic mode draws and screen-size feedback in both directions."""
from preflight import *
from collections import defaultdict
import csv
def summarize(batch):
    data=defaultdict(list)
    root=V/batch
    if batch!='autoAll':
        assert ((root.parent if root.name=='sweep' else root)/'exit.txt').read_text('utf-8-sig').strip()=='0'
    intended=set(load(V/'distance-plan.json')[batch])
    camera=load(V/'camera.json')
    with (root/'distance.csv').open(encoding='utf-8-sig')as f:
        for r in csv.reader(f):
            if not r or r[0]not in intended:continue
            k,i,n,screen,seen,cm,desired,actual,predicted,leader,forced,forceleader=r
            assert int(i)==len(data[k])
            assert not int(forced) and not int(forceleader)
            data[k].append(dict(levels=int(n),target=float(screen),projected=float(seen),cm=float(cm),
                desired=int(desired),actual=int(actual),prediction=int(predicted),leader=int(leader)))
    assert set(data)==intended
    stats=Counter();alerts={};total=0;trans=0;follow=0
    for k,rows in data.items():
        total+=len(rows)
        seq=[r['actual']for r in rows];n=rows[0]['levels']
        h=len(seq)//2
        trans+=sum(x!=y for x,y in zip(seq,seq[1:]))
        issues=[]
        if seq[0]or seq[-1]:issues.append('near')
        if set(seq)!=set(range(n)):issues.append('missing')
        if seq[:h+1]!=sorted(seq[:h+1]) or seq[h:]!=sorted(seq[h:],reverse=True):issues.append('order')
        if any(x['prediction']!=x['actual'] for x in rows):issues.append('stale')
        if len(rows)%2!=1 or rows[-1]['cm']!=0 or rows[0]['cm']!=0:issues.append('incomplete')
        if set(seq[:h+1])!=set(range(n)) or set(seq[h:])!=set(range(n)):issues.append('skipped')
        if any(x['actual']!=min(n-1,x['leader'])for x in rows):issues.append('leader')
        if any(x['desired']!=x['actual'] for x in rows):
            if camera[k][1]==camera[k][6]:issues.append('desired')
            else:follow+=1
        if issues:alerts[k]=issues;stats.update(issues)
    result=dict(meshes=len(data),samples=total,transitions=trans,follower_adjustments=follow,alerts=alerts,data=data)
    save(root/'report.json',result)
    print('automatic',batch,len(data),total,trans,stats)
    for k in list(alerts)[:4]:print(k,alerts[k],[x['actual']for x in data[k]],[x['desired']for x in data[k]])
    return result
def combine():
    table={}; counts=Counter()
    for batch in load(V/'distance-plan.json'):
        r=summarize(batch)
        assert not r['alerts'],(batch,r['alerts'])
        assert not (set(r['data'])&set(table))
        table.update(r['data'])
        counts.update({k:r[k]for k in ('meshes','samples','transitions','follower_adjustments')})
    assert set(table)==set(load(V/'camera.json')) and counts['transitions']==2080
    save(V/'automatic.json',dict(stats=dict(counts),rows=table))
    print('All automatic runs',counts)
if __name__=='__main__':
    if sys.argv[1]=='all':combine()
    else:summarize(sys.argv[1])
