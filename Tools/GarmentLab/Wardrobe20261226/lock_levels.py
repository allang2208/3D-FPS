"""Retain near field skin and normal work while restoring reference-proven distance bodies."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from author import *
from drape import cloth
def main():
    jobs=[]
    for q in read(batch/'InsetR4/saved.json').values():
        if 'observatory_scholar' in q['path']:
            jobs.append((q,True))
    for q in read(batch/'NormalsR3/saved.json').values():
        if 'ue_leather_pants' in q['original'] and 'Kaitlin' in q['original']:
            jobs.append((q,False))
    if len(jobs)!=8:raise RuntimeError(('distance roster',len(jobs)))
    for q,robe in jobs:
        prior=q['path']; donor=q['source'];stamp=q['sha256']
        if sha(disk(prior))!=stamp:raise ValueError('changed '+prior)
        folder=dest+'/Wear';name='SK_Final_'+('Wool_'if robe else 'Ranger_')+key(prior)[:14]
        if completed(folder+'/'+name,stamp):continue
        basis=load(donor)
        model=basis if robe else load(prior)
        orig=cloth(model)
        obj=A.duplicate_asset(name,folder,model)
        if not obj:raise RuntimeError(name)
        count=u.GuardPoseLibrary.copy_authored_levels(obj,basis)
        if count<1:raise RuntimeError((name,'copy_levels',count))
        if robe:
            n=u.GuardPoseLibrary.reinforce_sleeve(obj,'OS_IndigoWool',True,True)
            if n!=1920:raise RuntimeError(('cuff',n))
        if orig!=cloth(obj)or model.skeleton!=obj.skeleton:raise RuntimeError((name,orig,cloth(obj)))
        persist(obj,stamp,source=prior,original=q['original'],reason=['fixed_distance']+q['reason'],change='world',
            cloth=orig,donor=donor,level=0,previous_frame=q.get('source'))
        del obj,basis,model
        gc.collect();u.GuardPoseLibrary.free_batch()
    save(root/'complete.json',dict(saved=len(saved)))
main()
