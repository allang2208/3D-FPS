"""Explicit distance triangle groups for the fitted trouser and boot families. The actual glove method has already been read back."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from author import *
def make():
    count=0
    for ref,q in read(batch/'WorldR1/saved.json').items():
        if q.get('change')!='world':continue
        slots=[v['slot']for v in read(work/'Mesh'/(key(q['source'])+'.json'))['materials']]
        if len(slots)>4 and slots[4].endswith('FT_Thread'):kind=-1.
        elif len(slots)>7 and slots[7].endswith('RB_Thread'):kind=-2.
        else:continue
        count+=1
        name='SK_Wear_'+('Trouser'if kind==-1. else 'Boot')+'_'+key(ref)[:12]
        folder=dest+'/Inlays'
        if completed(folder+'/'+name,q['sha256']):continue
        if sha(disk(ref))!=q['sha256']:raise ValueError('Input changed '+ref)
        donor=load(ref)
        obj=A.duplicate_asset(name,folder,donor)
        removed=u.GuardPoseLibrary.tailor_distance(obj,True,0.,kind)
        if removed<100 or S.get_lod_count(obj)!=3 or obj.skeleton!=donor.skeleton:raise RuntimeError((ref,removed))
        persist(obj,q['sha256'],change='world',source=q['path'],original=q['source'],reason=['structural_lod'],removed=removed)
        if count%3==0:
            gc.collect();u.GuardPoseLibrary.free_batch()
    if count!=24:raise RuntimeError(count)
    from surface_revision import update_lining
    update_lining()
    save(root/'complete.json',dict(meshes=count))
make()
