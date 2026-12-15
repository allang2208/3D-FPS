"""Install this species' living query rig and M14 V19 soft-corpse binding."""
import os,sys,json
from pathlib import Path
import unreal as u
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'MonsterSoftCorpse'))
import corpse_materials
ed=u.EditorAssetLibrary
source=Path(os.environ['CHOIR_SOURCE'])/'Corpse'
batch=Path(os.environ['CHOIR_BATCH'])
base='/Game/Monsters/MineZombies/AbyssalChoirMatriarch'
folder=base+'/CorpseV2'
corpse_materials.DEST=folder
saved=[]
def save(a):
    if not a or not ed.save_loaded_asset(a,False):raise RuntimeError('Could not save '+str(a))
    saved.append(a.get_path_name())
    print('CHOIR_SAVED',saved[-1],flush=True)
def existing(path):
    return u.load_asset(path) if ed.does_asset_exist(path) else None
body=existing(base+'/Meshes/SK_Choir_V2')
if not body.get_editor_property('physics_asset'):raise RuntimeError('V2 not assigned the production PhysicsAsset')
corpse=existing(folder+'/SK_Choir_Grounded')
skel_path=folder+'/SKEL_Choir_Grounded'
skel=existing(skel_path) or ed.duplicate_asset(body.get_editor_property('skeleton').get_path_name(),skel_path)
data=existing(folder+'/DA_Choir_Grounded')
if not data:
    factory=u.DataAssetFactory()
    factory.set_editor_property('data_asset_class',u.M14SoftBodyData)
    data=u.AssetToolsHelpers.get_asset_tools().create_asset('DA_Choir_Grounded',folder,u.M14SoftBodyData,factory)
if data.get_editor_property('corpse_mesh')!=corpse:
    count=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem).get_lod_count(corpse)
    if count>1 and not u.SkeletalMeshEditorSubsystem.remove_lods(corpse,list(range(1,count))):raise RuntimeError('corpse LOD removal')
    if not u.M14SoftBodyData.build_corpse(corpse,skel,data,str(source/'cage.json'),str(source/'embedding.bin')):raise RuntimeError('corpse binding')
data.set_editor_property('require_grounded_sleep',True)
if not data.get_editor_property('collapse_in_place') or not len(data.get_editor_property('unsupported_nodes')):
    raise RuntimeError('Missing release stations')
print('CHOIR_RELEASE_NODES',len(data.get_editor_property('unsupported_nodes')),flush=True)
slots=list(body.get_editor_property('materials'))
materials=set()
for slot in slots:
    slot.set_editor_property('material_interface',corpse_materials.make(slot.get_editor_property('material_interface'),materials))
corpse.set_editor_property('materials',slots)
saved.extend(sorted(materials))
sys.path.insert(0,str(Path(__file__).resolve().parent))
import closeout_lods
closeout_lods.grounded_lods(corpse)
saved.append(closeout_lods.policy)
save(corpse)
save(skel)
save(data)
u.M14SoftBodyData.bind_to_living_mesh(body,data)
save(body)
(batch/'physics.json').write_text(json.dumps(dict(saved=saved,released_nodes=len(data.get_editor_property('unsupported_nodes')),soft=json.loads((source/'authoring.json').read_text()),runtime_tested=False),indent=2),encoding='utf8')
print('CHOIR_PHYSICS_DONE',flush=True)
