"""R7 grizzly combat copy, surface hit rig, continuous corpse and spatial SFX."""
from pathlib import Path
import json,os,sys,subprocess
import unreal as u

project=Path(__file__).resolve().parents[4]
sys.path[:0]=[str(project/'Tools/Build'),str(project/'Tools/MonsterSoftCorpse')]
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)
import corpse_materials
src=Path(os.environ['FPS_BEAR_R7'])
root='/Game/Monsters/Wildlife/GrizzlyBear/R7'
body='/Game/Monsters/Wildlife/GrizzlyBear/R2/SK_WL_GrizzlyBear'
motion='/Game/Monsters/Wildlife/GrizzlyBear/R6/Claws/DA_WL_GrizzlyBear_AnimationSet'
soft=root+'/SoftBody'
E=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
receipt={'batch':os.environ['FPSGAME_QUEUE_BATCH'],'saved':[],'source':body,'motion':motion,
         'gameplay_class':'/Script/FPSGAME.GrizzlyBearMonster','complete':False,'runtime_tested':False}

def record():
    (src/'ue_saved.json').write_text(json.dumps(receipt,indent=2,ensure_ascii=False),encoding='utf8')

def save(obj):
    if not obj or not E.save_loaded_asset(obj,False):
        raise RuntimeError('Unable to save '+str(obj))
    receipt['saved'].append(obj.get_path_name())
    record()

def finish():
    u.SystemLibrary.execute_console_command(None,'Editor.AsyncAssetCompilationFinishAll')

def make_surface():
    source=u.load_asset(body)
    live=E.duplicate_asset(body,root+'/SK_GrizzlyCombat')
    if not live or not u.GrizzlyBearMonster.prepare_grizzly_physics(live):
        raise RuntimeError('Unable to create the R7 grizzly hit rig')
    save(live.get_editor_property('physics_asset'))
    corpse=E.duplicate_asset(body,soft+'/SK_GrizzlyCorpse')
    rig=E.duplicate_asset(source.get_editor_property('skeleton').get_path_name(),soft+'/SKEL_GrizzlyCorpse')
    work=src/'SoftBody'
    surface=work/'surface.bin'
    finish()
    if not u.M14SoftBodyData.export_surface(corpse,str(surface),[]):
        raise RuntimeError('Unable to export the bear surface')
    cage=project/'Tools/Monsters/ForestWolf/step4b_author_soft_cage.py'
    proc=subprocess.run([os.environ['FPS_BEAR_PYTHON'],str(cage),str(surface),str(work),live.get_path_name()],
                         capture_output=True,text=True,encoding='utf-8',errors='replace')
    if proc.returncode:raise RuntimeError(proc.stderr)
    receipt['cage']=json.loads((work/'authoring.json').read_text(encoding='utf8'))
    count=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem).get_lod_count(corpse)
    if count>1 and not u.SkeletalMeshEditorSubsystem.remove_lods(corpse,list(range(1,count))):
        raise RuntimeError('Unable to isolate the corpse LOD')
    factory=u.DataAssetFactory()
    factory.set_editor_property('data_asset_class',u.M14SoftBodyData)
    data=tools.create_asset('DA_GrizzlyCorpse',soft,u.M14SoftBodyData,factory)
    if not u.M14SoftBodyData.build_corpse(corpse,rig,data,str(work/'cage.json'),str(work/'embedding.bin')):
        raise RuntimeError('Unable to bind the bear tetrahedral surface')
    data.set_editor_property('collapse_in_place',True)
    data.set_editor_property('require_grounded_sleep',True)
    data.set_editor_property('unsupported_nodes',[])
    corpse_materials.DEST=soft+'/Materials'
    slots=list(source.get_editor_property('materials'))
    saved=set()
    for slot in slots:
        slot.set_editor_property('material_interface',corpse_materials.make(slot.get_editor_property('material_interface'),saved))
    corpse.set_editor_property('materials',slots)
    receipt['saved'].extend(sorted(saved))
    finish()
    save(rig);save(corpse);save(data)
    u.M14SoftBodyData.bind_to_living_mesh(live,data)
    save(live)

def sounds(rows):
    for name,row in rows.items():
        wav=src/'Masters'/row['file']
        job=u.AssetImportTask()
        job.filename=str(wav)
        job.destination_path=root+'/Audio'
        job.destination_name='S_Grizzly_'+name
        job.automated=True
        job.replace_existing=False
        job.save=False
        tools.import_asset_tasks([job])
        if not job.imported_object_paths:raise RuntimeError('Audio import failed '+str(wav))
        cue=u.load_asset(job.imported_object_paths[0])
        cue.set_editor_property('looping',False)
        cue.set_editor_property('compression_quality',88)
        cue.set_editor_property('volume',1.)
        save(cue)

if src.name!='R7' or src.parent.name!='GrizzlyBear':raise RuntimeError('Production source mismatch')
if E.does_directory_exist(root) and E.list_assets(root,True,False):raise RuntimeError('R7 must start empty')
if not u.load_asset(motion) or not u.load_asset(body):raise RuntimeError('Missing R2 or R6 base')
rows=json.loads((src/'audio_sources.json').read_text(encoding='utf8'))['cues']
for directory in (root,root+'/Audio',soft,soft+'/Materials'):
    E.make_directory(directory)
sounds(rows)
make_surface()
receipt.update(complete=True)
record()
u.log('GRIZZLY_R7_SAVED '+str(len(receipt['saved'])))
