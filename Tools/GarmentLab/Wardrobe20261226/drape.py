"""Correct skirt fallback and neck fit without removing Chaos, changing section layouts or invoking a live editor."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from author import *
def cloth(obj):
    return dict(assets=len(obj.get_editor_property('mesh_clothing_assets')),bound=u.GuardPoseLibrary.cloth_sections(obj),
                slots=[str(q.material_slot_name) for q in obj.materials],levels=S.get_lod_count(obj))
def adapt(ref,role,sex,gid,patch=None):
    k=key(ref)
    stamp=before['assets'][k]['sha256']
    if sha(disk(ref))!=stamp:raise RuntimeError('Input changed '+ref)
    name='SK_Wear_'+gid+'_'+sex+'_'+role+'_'+k[:7]
    folder=dest+'/Garments'
    if completed(folder+'/'+name,stamp):return
    donor=load(ref); orig=cloth(donor)
    obj=A.duplicate_asset(name,folder,donor)
    if not obj:raise RuntimeError(ref)
    if patch is not None:
        moved=u.GuardPoseLibrary.clean_surface(obj,0,str(patch),None)
        tag='collar'
    else:
        moved=u.GuardPoseLibrary.tailor_robe(obj,gid=='blue_mage',sex=='Kaitlin')
        tag='hem_follow' if gid=='blue_mage'else 'neck_ease'
    if moved<=0:raise RuntimeError((ref,moved))
    updated=cloth(obj)
    if orig!=updated or obj.skeleton!=donor.skeleton:raise RuntimeError(('Unexpected cloth binding change',ref,orig,updated))
    persist(obj,stamp,change='world',source=ref,reason=[tag],touched=moved,cloth=updated)
def main():
    done=read(batch/'WorldR1/saved.json')
    used={s['source']for s in done.values()if s.get('change')=='world'}
    for sex in ('Jason','Kaitlin'):
        for gid in ('blue_mage','archmage'):
            for role in ('shirt','owner'):
                if gid=='archmage' and role=='owner':continue  # owner cut ends below 116 cm
                ref=before['wear'][sex][gid][role]
                if ref in used:raise ValueError('Overlapping edits '+ref)
                adapt(ref,role,sex,gid)
                gc.collect();u.GuardPoseLibrary.free_batch()
    folder=source/'WorldR1/Collars'
    for k,fit in read(folder/'secondary.json').items():
        if fit['style']!='cape':continue
        ref=fit['shirt']
        if ref in used or k in read(batch/'WorldR1/jobs.json'):continue
        f=folder/(k+'.fit')
        if sha(f)!=fit['patch']:raise ValueError(f)
        adapt(ref,'cape',fit['sex'],'field',f)
    save(root/'complete.json',dict(saved=len(saved),version=version))
if __name__=='__main__':main()
