"""Compare in-project references and file receipts with production baselines, following each intermediate revision."""
from inventory import *
import csv
def main():
    receipts=batch/'Release';art=review/'Release'
    changes=read(receipts/'binding_changes.json')
    pub=read(receipts/'published.json')
    for name,delta in changes.items():
        live=table(name)
        assert pub[name]['fields']==len(delta)
        for binding in delta:
            member=live
            for key_ in binding['field'][:-1]:member=member[key_]
            assert member.get(binding['field'][-1])==binding['new']
    active=table('modular_outfits')
    recorded=read(batch/'ArmsRoutes.json')
    for driver,entry in recorded['added'].items():assert active['body_variants']['kaitlin']['profiles'][driver]==entry
    assert len(roster())==13 and roster()==read(receipts/'inventory.json')['sets']
    assert table('tailoring-recipes')==read(receipts/'tailoring-recipes.json')
    assert len([q for q in table('tailoring-recipes')['recipes']if q.get('armorSet')=='priestess_guard'])==5
    orders=(review/'FinalOrders/tailor.txt').read_text(encoding='utf-8-sig').splitlines()
    assert orders.pop()=='checks=1881 failed=0 udp=false pie=false'
    assert len(orders)==1881 and all(row.startswith('PASS ')for row in orders)
    for n in next(q['pieces']for q in roster()if q['id']=='priestess_guard'):
        assert any(n in row and 'receive stamped item'in row for row in orders)
    all_parts=read(art/'metrics.json')
    old=read(review/'Before/metrics.json')
    stage_names=['SleeveR1','WorldR1','DrapeR2','FacingR1','WorldR2','NormalsR3','InsetR4','LevelsR5','FinishR5','PiecesR6','PropsR7']
    source_by_ref={}
    for tag in stage_names:
        for path,details in read(batch/tag/'saved.json').items():
            if 'rig'in details or 'change'in details:source_by_ref[key(path)]=[key(details['source']),tag]
    rows=[];totals=[0]*6
    for k,obj in all_parts.items():
        if '/Wardrobe20261226/' not in obj['ref']:continue
        assert sha(disk(obj['ref']))==obj['sha256']
        h=k;chain=[]
        while h in source_by_ref:
            h,tag=source_by_ref[h]
            chain.append(tag)
            if len(chain)>12:raise ValueError('cycle')
        original=old[h]
        counts=[v['render']for mesh in (original,obj)for v in mesh['lods']]
        assert len(counts)==6
        assert all(z['finite']and not (z['degenerate']or z['unbound']or z['invalid_normals']or z['invalid_bones']or z['null_slots'])for z in obj['lods'])
        rows.append([original['ref'],obj['ref'],' / '.join(reversed(chain)),*counts,original['sha256'],obj['sha256']])
        totals=[a+b for a,b in zip(totals,counts)]
    assert len(rows)==590
    with (art/'baseline_to_live.csv').open('w',newline='',encoding='utf-8-sig')as f:
        w=csv.writer(f);w.writerow(['制作前','最终资产','制作版本','修前近','修前中','修前远','修后近','修后中','修后远','修前摘要','修后摘要']);w.writerows(rows)
    checks=read(art/'validation.json')
    assert not checks['failures']and not checks['cautions']
    folio=read(review/'Folio/catalog.json')['counts'];assert not folio['problems']
    proof=read(art/'report.json')
    assert proof['shots']==read(art/'viewer.json')['n']==441 and proof['missed']==0
    assert proof['arm_rows']==936 and not read(art/'summary.json')['issues']
    for n in ('SleeveR1/Pattern/Sleeve.fcraft','SleeveR1/VBD.npz','SleeveR1/Retopo.json','SurfaceR2/Maps/fabric.json'):
        assert (source/n).exists()
    summary=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),version='Release',rows=len(rows),
        fields={k:len(v)for k,v in changes.items()},drivers_added=len(recorded['added']),orders=len(orders),folio=folio,
        level_sums=totals,change_percent=[round(100*(totals[3+i]/totals[i]-1),2)for i in range(3)],
        pose_pairs=proof['shots'],actual_rig_levels=proof['arm_rows'],book_sets=read(art/'viewer.json')['groups'],
        geometry=proof['numbers'],runtime_play_tested=False)
    save(receipts/'live_verified.json',summary)
    print(summary)
if __name__=='__main__':main()
