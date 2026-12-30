"""One queue ticket for virgin roar packages. Only authoring inputs, no editor or world play."""
import hashlib,json,os,sys
from pathlib import Path
sys.dont_write_bytecode=True
here=Path(__file__).resolve().parent
tools=here.parents[2]
sys.path[:0]=[str(tools/'Build'),str(here),str(tools/'AudioPipeline')]
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as ue
from import_audio_ue import run_import
from install_shriek import DATA, ME, LIB, material, node, vector, custom, bind
batch='ResonantRoarR1_20261229'
source=DATA/'ArtProduction/SourceAssets/Monsters/BelltailSerpent'/batch
out=DATA/'ArtProduction/BelltailSerpent'/batch
dest='/Game/Monsters/BelltailSerpent/Shriek/RoarR1'
names=['M_BT_RoarImpact','SW_BT_ResonantRoar']
spec=source/'Audio/import_spec.json'
if any(LIB.does_asset_exist(dest+'/'+name) for name in names):
    raise RuntimeError('New packages only. No replacement of an existing version.')
item=json.loads(spec.read_bytes())['sounds']
if len(item)!=1 or item[0]['asset_name']!=names[-1] or item[0]['destination_path']!=dest:raise RuntimeError('Unexpected audio destination')
def response():
    m=material(names[0],dest)
    m.set_editor_property('material_domain',ue.MaterialDomain.MD_POST_PROCESS)
    m.set_editor_property('blendable_location',ue.BlendableLocation.BL_SCENE_COLOR_AFTER_TONEMAPPING)
    m.set_editor_property('blendable_priority',3)
    scene=node(m,ue.MaterialExpressionSceneTexture,-1230,-135,scene_texture_id=ue.SceneTextureId.PPI_POST_PROCESS_INPUT0,filtered=True)
    pulse=custom(m,'roar_impact.hlsl',ue.CustomMaterialOutputType.CMOT_FLOAT3,{
        'InputColor':(scene,'Color'),'Impact':(vector(m,'Impact'),'RGBA')})
    bind(pulse,ue.MaterialProperty.MP_EMISSIVE_COLOR)
    return m
mats=[response()]
for mat in mats:
    error=ME.recompile_material(mat)
    if error:raise RuntimeError(str(error))
receipt=dict(batch=batch,saved=[],rendered=False,tested=False,shader_recompile_requested=True,
            code={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),*here.glob('roar_*.hlsl')]})
for obj in mats:
    if not LIB.save_loaded_asset(obj,False):raise RuntimeError(obj.get_path_name())
    receipt['saved'].append(obj.get_path_name())
    (out/'install.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
os.environ['FPSGAME_AUDIO_IMPORT_SPEC']=str(spec)
os.environ['FPSGAME_AUDIO_IMPORT_RECEIPT']=str(out/'audio.json')
run_import()
receipt['saved'].append(dest+'/'+names[1])
(out/'install.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
ue.log('BELLTAIL_ROAR_SAVED '+json.dumps(receipt))
