"""Repair the remaining set-scoped drop, icon and fingerless companions, isolated from non-set accessories."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import author as aw
from author import *
def run():
    if version!='FinishR5':raise ValueError('Expected edge toolkit')
    target=batch/'PiecesR6'
    aw.manifest=target/'saved.json'
    aw.saved=read(aw.manifest)if aw.manifest.exists()else {}
    inventory=read(batch/'ReviewR5/inventory.json')
    metrics=read(review/'ReviewR5/metrics.json')
    sets={x for g in inventory['sets']for x in g['pieces']}
    ids={g['id'] for g in inventory['sets']}
    static=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)or u.new_object(u.StaticMeshEditorSubsystem)
    for k,a in metrics.items():
        routes=inventory['assets'][k]['routes']
        if not any(rt.split('/')[1] in sets|ids for rt in routes):continue
        if not any(l['degenerate']or l['invalid_normals']for l in a['lods']):continue
        ref=a['ref'];sig=a['sha256']
        if sha(disk(ref))!=sig:raise RuntimeError(ref)
        is_static=a['type']=='StaticMesh'
        category='display' if is_static else 'world'
        name=('SM_'if is_static else 'SK_')+'WearPart_'+k[:12]
        folder=dest+'/Edge/Companions'
        if completed(folder+'/'+name,sig):continue
        donor=load(ref)
        obj=A.duplicate_asset(name,folder,donor)
        if not obj:raise RuntimeError(ref)
        hi=a['lods'][0]
        if hi['degenerate']or hi['invalid_normals']:
            n=u.GuardPoseLibrary.clean_surface(obj,0,'',None)
            if n<0:raise RuntimeError((ref,n))
        else:
            n=u.GuardPoseLibrary.repair_distance_fans(obj,donor)
            if n<=0:raise RuntimeError((ref,n))
        if is_static:
            levels=u.StaticMeshReductionOptions();levels.auto_compute_lod_screen_size=False
            coeff=(1.,.26,.09) if hi['render']>90000 else (1.,.38,.155)
            levels.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=x,screen_size=y)for x,y in zip(coeff,(1.,.32,.115))]
            if static.set_lods(obj,levels)!=3:raise RuntimeError('Display LOD '+ref)
        elif donor.skeleton!=obj.skeleton:raise ValueError(ref)
        persist(obj,sig,source=ref+'.'+ref.split('/')[-1],change=category,reason=['set_companion'],changed=n,routes=routes)
        gc.collect();u.GuardPoseLibrary.free_batch()
    if len(aw.saved)!=10:raise RuntimeError(('companions',len(aw.saved)))
    save(target/'complete.json',dict(packages=10))
run()
