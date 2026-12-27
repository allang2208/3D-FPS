"""Produce one row per set and actual skeleton. Keep short sleeve exceptions explicit."""
from arms import *
import csv
def counts(d):return [d[q]for q in ['wrist_missing','arm_missing','cuff_missing']]
def overview(ver):
    inv=read(batch/'Routed/inventory.json')
    bandit=read(review/'Routed/bandit_elbows.json')
    rows=[];issues=[];summaries={}
    for g in inv['sets']:
        label=g['id'];sums=np.zeros(6,dtype=int)
        for r in inv['rigs']:
            old=read(review/'Before/Arms'/label/(r+'.json'))
            new_path=review/ver/'Arms'/label/(r+'.json')
            shared=label=='priestess_guard' and ver=='Draft'
            selected=old if shared else read(new_path)
            f=review/ver/'Kaitlin'/label/(r+'.json')
            female=read(f) if f.exists() else selected
            if (label in ('bandit_marksman','ranger_field') or (label in ('archmage','observatory_scholar') and r=='Body')) and not f.exists():raise RuntimeError('missing Kaitlin '+label+' '+r)
            if old['samples']!=selected['samples'] or old['sides']!=selected['sides'] or old['samples']!=female['samples']:raise ValueError(r)
            first=counts(old);last=counts(selected);extra=counts(female)
            sums+=np.array(first+last)
            checkid='closed'
            if label=='bandit_marksman':
                for sex in ('Jason','Kaitlin'):
                    geometries=[x for x in bandit[sex].values() if x['rig']==r]
                    if not geometries or any(q['open_edges_in_10cm'] for x in geometries for q in x['results'].values()):issues.append((sex,r,'open skin'))
                checkid='short sleeves, elbow skin boundary checked separately'
                failed=last[0]+last[2]+extra[0]+extra[2]
            else:failed=sum(last)+sum(extra)
            if failed:issues.append((label,r,last,extra))
            rows.append([g['name'],label,r,'/'.join(selected['sides']),old['poses'],old['samples'],*first,*last,*extra,'shared' if selected is female else 'independent',checkid])
        summaries[label]=dict(name=g['name'],before=sums[:3].tolist(),after=sums[3:].tolist(),rigs=len(inv['rigs']))
    assert len(rows)==len(inv['sets'])*24
    with (review/ver/'arms.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.writer(f);writer.writerow(['套装','id','骨架','有效侧','姿态含参考','单侧样本','修前腕口','修前前臂','修前上臂','男腕口','男前臂','男上臂','女腕口','女前臂','女上臂','共享或独立','判定依据'])
        writer.writerows(rows)
    report=dict(phase=ver,rows=len(rows),rigs=inv['rigs'],total_single_side_samples=sum(r[5]for r in rows),sets=summaries,issues=issues)
    save(review/ver/'summary.json',report)
    print(ver,'rig rows',len(rows),'side samples',report['total_single_side_samples'],'issues',len(issues),issues[:4])
    if issues:raise RuntimeError('Unresolved sleeves')
if __name__=='__main__':overview(sys.argv[1])
