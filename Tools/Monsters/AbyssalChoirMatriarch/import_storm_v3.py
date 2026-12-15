"""Author the V3 attack and a flight-only variant of the existing mineral graph."""
import os, json
from pathlib import Path
import unreal as u
src=Path(os.environ['CHOIR_SOURCE'])
batch=Path(os.environ['CHOIR_BATCH'])
base='/Game/Monsters/MineZombies/AbyssalChoirMatriarch'
dst=base+'/Animations'
ed=u.EditorAssetLibrary
al=u.AnimationLibrary
timing=json.loads((batch/'volley.json').read_text())

skel=u.load_asset(base+'/Meshes/SK_AbyssalChoirMatriarch').get_editor_property('skeleton')

def load_or_import(n):
    if ed.does_asset_exist(dst+'/'+n):return u.load_asset(dst+'/'+n)
    a=u.FbxImportUI()
    a.automated_import_should_detect_type=False
    a.mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION
    a.import_as_skeletal=False
    a.import_mesh=False
    a.import_materials=False
    a.import_textures=False
    a.import_animations=True
    a.create_physics_asset=False
    a.skeleton=skel
    d=a.anim_sequence_import_data
    d.set_editor_property('animation_length',u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    d.set_editor_property('import_meshes_in_bone_hierarchy',False)
    d.set_editor_property('use_default_sample_rate',False)
    d.set_editor_property('custom_sample_rate',60)
    d.convert_scene=True
    d.convert_scene_unit=False
    d.import_uniform_scale=1.
    task=u.AssetImportTask()
    task.filename=str(src/'FBX'/(n+'.fbx'))
    task.destination_path=dst
    task.destination_name=n
    task.automated=True
    task.replace_existing=False
    task.save=False
    task.options=a
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    return u.load_asset(dst+'/'+n)

name=timing['asset']
seq=load_or_import(name)
if not isinstance(seq,u.AnimSequence) or seq.get_editor_property('skeleton')!=skel:
    raise RuntimeError('Unable to import '+name)
seq.set_editor_property('enable_root_motion',False)
seq.set_editor_property('force_root_lock',True)
al.remove_all_animation_sync_markers(seq)
try:al.add_animation_notify_track(seq,'CombatTiming')
except Exception:pass
for label,key in [('AimLock','lock'),('WingRelease','contact')]:
    al.add_animation_sync_marker(seq,label,timing[key]/timing['fps'],'CombatTiming')
ed.set_metadata_tag(seq,'AuthoringScript','Tools/Monsters/AbyssalChoirMatriarch/wing_storm_v3.py')
if not ed.save_loaded_asset(seq,False):raise RuntimeError('Unable to save '+name)
receipt=dict(asset=seq.get_path_name(),skeleton=skel.get_path_name(),seconds=seq.get_play_length(),timing=timing,runtime_tested=False)
(batch/'import_volley.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
print('CHOIR_WING_IMPORTED',receipt['asset'],receipt['seconds'],flush=True)
import re
lib=u.MaterialEditingLibrary
folder=base+'/Volley'
source='/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials'
def save(a):
    if not ed.save_loaded_asset(a,False):raise RuntimeError('Save failed '+a.get_path_name())
    print('CHOIR_STORM_SAVED',a.get_path_name(),flush=True)
def clone(path,name):
    dest=folder+'/'+name
    obj=u.load_asset(dest) if ed.does_asset_exist(dest) else ed.duplicate_asset(path,dest)
    if not obj:raise RuntimeError('Cannot create '+dest)
    return obj
def connect(a,output,b,pin):
    names=[str(v) for v in lib.get_material_expression_input_names(b)]
    if isinstance(pin,int):pin=names[pin]
    pin=next((v for v in names if v.replace(' ','').lower()==pin.lower()),pin)
    if not lib.connect_material_expressions(a,output,b,pin):raise RuntimeError('Link failed '+pin)

parent=clone(source+'/M_BlueCrystalSpider_Crystal','M_Choir_ShardFlight')
parent.set_editor_property('two_sided',True)
lib.set_base_material_usage(parent,u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES,True)
nodes=lib.get_material_expressions(parent)
custom=next(n for n in nodes if isinstance(n,u.MaterialExpressionCustom) and 'OutEmissive' in n.get_editor_property('code'))
attr=next(n for n in nodes if isinstance(n,u.MaterialExpressionMakeMaterialAttributes))
shader=custom.get_editor_property('code')
if 'float choirFace' not in shader:
    added=Path(__file__).with_name('storm_emission.hlsl').read_text(encoding='utf8')
    shader,changes=re.subn(r'OutEmissive\s*=\s*outEmissive\s*;',lambda _:added,shader)
    if changes!=1:raise RuntimeError('Missing crystal emissive output')
    custom.set_editor_property('code',shader)
def expression(cls,x,y):
    node=lib.create_material_expression(parent,cls,x,y)
    node.set_editor_property('desc','ChoirFlight')
    return node
for n in nodes:
    if isinstance(n,(u.MaterialExpressionScalarParameter,u.MaterialExpressionEyeAdaptationInverse,u.MaterialExpressionMultiply)) and n.get_editor_property('desc')=='ChoirFlight':
        lib.delete_material_expression(parent,n)
# In UE 5.8 editing the code on a duplicated Custom node can clear the
# expression links stored in its inputs. Restore all V7 inputs explicitly.
sources={}
for n in lib.get_material_expressions(parent):
    if isinstance(n,u.MaterialExpressionTextureCoordinate):
        sources['UV'+str(n.get_editor_property('coordinate_index'))]=n
    elif isinstance(n,u.MaterialExpressionWorldPosition):sources['P']=n
    elif isinstance(n,u.MaterialExpressionCameraPositionWS):sources['Cam']=n
    elif isinstance(n,u.MaterialExpressionVertexNormalWS):sources['N_ws']=n
    elif isinstance(n,u.MaterialExpressionAppendVector):sources['VC']=n
    elif isinstance(n,u.MaterialExpressionTime):sources['TimeVal']=n
    elif isinstance(n,(u.MaterialExpressionScalarParameter,u.MaterialExpressionVectorParameter,u.MaterialExpressionTextureObjectParameter)):
        sources[str(n.get_editor_property('parameter_name'))]=n
    elif isinstance(n,u.MaterialExpressionTextureObject):
        texture=n.get_editor_property('texture')
        key={'T_OreSpider_Crystal_N':'CryNrm','T_OreSpider_Crystal_Fracture':'CryFrac',
             'T_OreSpider_Crystal_Wear':'CryWear','T_cavern_dark_cliff_B':'CliffBC',
             'T_cavern_dark_cliff_N':'CliffNrm'}.get(texture.get_name())
        if key:sources[key]=n
sources={k.lower():v for k,v in sources.items()}
for pin in lib.get_material_expression_input_names(custom):
    k=str(pin)
    connect(sources[k.lower()],'',custom,k)
connect(custom,'',attr,'BaseColor')
for pin,target in [('OutSpecular','Specular'),('OutRough','Roughness'),('OutNormalWS','Normal'),
                   ('OutAO','AmbientOcclusion'),('OutClearCoat','ClearCoat'),('OutClearCoatR','ClearCoatRoughness')]:
    connect(custom,pin,attr,target)
param=expression(u.MaterialExpressionScalarParameter,-640,1590)
param.set_editor_property('parameter_name','FlightGain')
param.set_editor_property('default_value',1.)
mult=expression(u.MaterialExpressionMultiply,-339,1400)
inverse=expression(u.MaterialExpressionEyeAdaptationInverse,-100,1400)
connect(custom,'OutEmissive',mult,0)
connect(param,'',mult,1)
connect(mult,'',inverse,'LightValueInput')
connect(inverse,'',attr,'EmissiveColor')
errors=lib.recompile_material(parent)
if errors:raise RuntimeError('Crystal shader failed '+str(list(errors)))
save(parent)
# Preserve the prop UV-specific normal, cavity and mineral maps.
inst=clone(source+'/MI_BlueCrystalSpider_CrystalShard','MI_Choir_ShardFlight')
lib.set_material_instance_parent(inst,parent)
values={'RootFrostAmt':0.,'EmissiveStrength':.37,'BaseRoughness':.27,'FlightGain':1.}
for k,v in values.items():
    lib.set_material_instance_scalar_parameter_value(inst,k,v)
for k,suffix in [('SculptN','SculptN'),('BakeMask','BakeMask'),('WorldAO','WorldAO')]:
    texture=u.load_asset('/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_PropShard_'+suffix)
    if not texture:raise RuntimeError('Missing texture '+suffix)
    lib.set_material_instance_texture_parameter_value(inst,k,texture)
lib.update_material_instance(inst)
save(inst)
shard=clone(folder+'/SM_Choir_Shard','SM_Choir_ShardFlight')
for i in range(len(shard.get_editor_property('static_materials'))):shard.set_material(i,inst)
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import closeout_lods
closeout_lods.effect_lods(shard)
save(shard)
receipt.update(shader=parent.get_path_name(),material=inst.get_path_name(),mesh=shard.get_path_name(),params=values)
(batch/'storm_v3.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
print('CHOIR_STORM_DONE',flush=True)
