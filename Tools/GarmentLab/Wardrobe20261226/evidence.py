"""Link explicit readbacks by reference, never promote estimates to verified results."""
from inventory import *
import shutil,csv
import catalogue,equivalent
from fittings import bundle
def main():
    final='Release'
    fit='ReviewR6'
    views='ReviewR5'
    out=review/final
    data=read(batch/final/'inventory.json')
    baseline=read(batch/fit/'inventory.json')
    assert bundle(batch/final)==bundle(batch/fit)
    for tab in ('modular_outfits.json','player_body.json'):
        if read(batch/fit/tab)!=read(batch/final/tab):raise RuntimeError(tab+' mismatch')
    for k,a in baseline['assets'].items():
        if any(not route.startswith('item/')for route in a['routes']):
            if a['sha256']!=data['assets'][k]['sha256']:raise RuntimeError('wear package changed')
    for n in ('arms.csv','profiles.json','bandit_elbows.json','junctions.json','summary.json','fittings.json'):
        shutil.copy2(review/fit/n,out/n)
    checks=read(out/'validation.json')
    if checks['failures']:raise RuntimeError(str(checks['failures'][:4]))
    bouts=read(out/'junctions.json')
    seams=[r for sex in bouts.values()for g in sex.values()for lod in g.values()for r in lod.values()]
    if len(seams)!=702 or sum(r['missed']for r in seams):raise RuntimeError('Joint gaps')
    inputs=read(out/'metrics.json')
    pieces={p for row in data['sets']for p in row['pieces']}|set(data['tack'])
    groups={row['id']for row in data['sets']}
    actual=[k for k,v in data['assets'].items()if any(p.split('/')[1]in pieces|groups for p in v['routes'])]
    remain=[k for k in inputs if k not in actual and any(r['degenerate']or r['invalid_normals']for r in inputs[k]['lods'])]
    numbers={}
    for label,assets in [('set_inputs',actual),('updated',[k for k,v in inputs.items()if 'Wardrobe20261226/' in v['ref']]),('shared_retained',remain)]:
        entries=[z for k in assets for z in inputs[k]['lods']]
        numbers[label]=dict(packages=len(assets),levels=len(entries),
            **{q:sum(z[q]for z in entries)for q in ['invalid_normals','degenerate','unbound','invalid_bones']})
    levels=[]
    for level,folder in enumerate(['Arms','ArmsLOD1','ArmsLOD2']):
        for g in data['sets']:
            for r in data['rigs']:
                before,after=[read(review/v/folder/g['id']/(r+'.json'))for v in ['Before',fit]]
                if after['samples']!=before['samples']or not after['frames']:raise RuntimeError(r)
                if after['cuff_missing'] or after['wrist_missing'] or (g['id']!='bandit_marksman'and after['arm_missing']):raise RuntimeError((g['id'],r,level))
                levels.append([g['name'],g['id'],r,level,after['samples']]+[z[q] for z in (before,after)for q in ['wrist_missing','arm_missing','cuff_missing']])
    with (out/'all_levels.csv').open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f);w.writerow(['套装','ID','骨架','LOD','单侧样本','前腕口','前前臂','前上臂','后腕口','后前臂','后上臂']);w.writerows(levels)
    # Only auxiliary display meshes differ between R6 and R7, and M16/Body fingerless variants were not used by any R5 studio view.
    if not (out/'Studio/matched_inputs.json').exists():
        sys.argv.append('final')
        equivalent.main()
    matched=read(out/'Studio/matched_inputs.json')
    if matched['changed']or len(matched['same'])!=441:raise ValueError('unmatched views')
    for k,h in matched['same'].items():
        if sha(out/'Studio'/(k+'.png'))!=h:raise ValueError('changed view '+k)
    catalogue.main(final)
    proof=dict(wear_checks=fit,images=views,reloaded=final,groups=len(data['sets']),parts=len(pieces),shots=len(matched['same']),
        arm_rows=len(levels),sample_sides=sum(x[4]for x in levels),reference_sections=len(seams),rays=sum(x['rays']for x in seams),missed=sum(x['missed']for x in seams),
        numbers=numbers,untouched_accessories=[inputs[k]['ref']for k in remain])
    save(out/'report.json',proof)
    print(numbers,proof['arm_rows'],proof['sample_sides'],proof['shots'])
if __name__=='__main__':main()
