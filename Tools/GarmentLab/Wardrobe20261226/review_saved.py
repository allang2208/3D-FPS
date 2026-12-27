"""Fresh UE process on a staged configuration after authoring: read packages from disk and match the previous studio cameras."""
from pathlib import Path
import unreal as u, gc,os,sys
p=Path(__file__).resolve().parent
sys.path.insert(0,str(p))
from base import batch,review,read
from stage import stage
version=os.environ['PG_REVIEW_PASS']
prior=review/'Before'/'Studio'/'cameras.json'
if len(read(prior))!=441:
    old_actors=set(u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors())
    os.environ['PG_REVIEW_PASS']='Before'
    os.environ['WARD_FILTER']='blue_mage,observatory_scholar,archmage,ranger_field,bandit_marksman,workwear,horse'
    f=p/'studio_views.py'
    env={'__name__':'__main__','__file__':str(f)}
    exec(compile(f.read_text(encoding='utf-8-sig'),str(f),'exec'),env)
    # Remove only the temporary studio in the private Entry world. Reusing the same dynamic lights would change exposure.
    if len(read(prior))!=441:raise RuntimeError('Missing baseline shots')
    os.environ['WARD_FILTER']='all'
    os.environ['PG_REVIEW_PASS']=version
    for actor in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        if actor not in old_actors and isinstance(actor,(u.SkyLight,u.DirectionalLight,u.SceneCapture2D,u.StaticMeshActor)):u.get_editor_subsystem(u.EditorActorSubsystem).destroy_actor(actor)
    del env
    gc.collect()
    u.GuardPoseLibrary.free_batch()
if not (batch/version/'inventory.json').exists():
    jobs=read(batch/'WorldR1/jobs.json')
    done=read(batch/'WorldR1/outcomes.json')
    left=[k for k in jobs if done.get(k,{}).get('state') not in ['saved','simulation','morph']]
    if left:raise RuntimeError('Unfinished world assets: '+str(len(left))+' '+str(left[:3]))
    if not (batch/'DrapeR2/complete.json').exists():raise RuntimeError('Drape not complete')
    stages=['SleeveR1','WorldR1','DrapeR2','FacingR1']
    if version!='ReviewR1':
        if not (batch/'WorldR2/complete.json').exists():raise RuntimeError('Distance meshes incomplete')
        stages.append('WorldR2')
    if version in ('ReviewR3','ReviewR4','ReviewR5'):
        if not (batch/'NormalsR3/complete.json').exists():raise RuntimeError('Normals not complete')
        stages.append('NormalsR3')
    if version in ('ReviewR4','ReviewR5'):
        if not (batch/'InsetR4/complete.json').exists():raise RuntimeError('Interior cuff not complete')
        stages.append('InsetR4')
    if version=='ReviewR5':
        if not (batch/'LevelsR5/complete.json').exists():raise RuntimeError('Final levels not complete')
        if not (batch/'FinishR5/complete.json').exists():raise RuntimeError('Finishing incomplete')
        stages.extend(['LevelsR5','FinishR5'])
    stage(version,'Routed',stages)
for task in ['capture']:
    f=p/(task+'.py')
    env={'__name__':'__main__','__file__':str(f)}
    exec(compile(f.read_text(encoding='utf-8-sig'),str(f),'exec'),env)
    del env
    gc.collect()
    u.GuardPoseLibrary.free_batch()
