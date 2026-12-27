"""Distance cap fans and tiny imported liner seams found on R4 readback."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from author import *
from drape import cloth
def main():
    info=read(review/'ReviewR4/metrics.json')
    prior={}
    for group in ('WorldR1','DrapeR2','FacingR1','WorldR2','NormalsR3','InsetR4'):
        prior.update(read(batch/group/'saved.json'))
    count=0
    for k,t in info.items():
        old=t['ref']
        if old not in prior:continue
        small=sum(x['degenerate']for x in t['lods'][1:])
        zero=t['lods'][0]['invalid_normals']
        if not (small or zero):continue
        q=prior[old];count+=1
        name='SK_Wear_Finish_'+k
        folder=dest+('/Blue' if zero else '/Edge')
        if completed(folder+'/'+name,t['sha256']):continue
        if sha(disk(old))!=t['sha256']:raise RuntimeError(old)
        d=load(old)
        original=cloth(d)
        obj=A.duplicate_asset(name,folder,d)
        amount=u.GuardPoseLibrary.normal_frame(obj,0) if zero else u.GuardPoseLibrary.repair_distance_fans(obj,d)
        if amount<0 or original!=cloth(obj)or obj.skeleton!=d.skeleton:raise RuntimeError((name,amount,original,cloth(obj)))
        persist(obj,t['sha256'],change='world',source=q['path'],original=q.get('original',q['source']),reason=['frame_finish' if zero else 'far_cap'],cloth=original,affected=amount)
        del d,obj
        gc.collect();u.GuardPoseLibrary.free_batch()
    if count!=12:raise RuntimeError(count)
    save(root/'complete.json',dict(count=count))
main()
