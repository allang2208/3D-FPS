"""Write new family package names in a separate studio. Existing dependency packages are never saved."""
from pathlib import Path
import json,unreal as u,hashlib,os
here=Path(__file__).resolve().parent
proj=here.parents[1];job=proj/'Work'/here.name
src=job/'Export'
target='/Game/Weapons/PitViper2011/SlideRear20261218'
E=u.EditorAssetLibrary;L=u.MaterialEditingLibrary
A=u.AssetToolsHelpers.get_asset_tools()
receipt=job/'ue_import.json'
state=json.loads(receipt.read_text(encoding='utf8')) if receipt.exists() else dict(saved={},bindings={},complete=False)
def record():
    receipt.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf8')
def load(path):
    a=u.load_asset(path)
    if not a:raise RuntimeError('Missing '+str(path))
    return a
def save(obj,marker='1'):
    if not u.EditorLoadingAndSavingUtils.save_packages([obj.get_outermost()],False):raise RuntimeError(obj.get_path_name())
    state['saved'][obj.get_path_name().split('.')[0]]=marker
    record()
def existing(path,version='1'):
    return state['saved'].get(path)==version and E.does_asset_exist(path)
def import_file(path,folder,name,options=None):
    task=u.AssetImportTask();task.filename=str(path);task.destination_path=folder;task.destination_name=name
    task.automated=True;task.replace_existing=True;task.replace_existing_settings=True;task.save=False
    if options:task.options=options;task.factory=u.FbxFactory()
    A.import_asset_tasks([task])
    obj=load(folder+'/'+name)
    return obj
def fbx_options(skeletal):
    o=u.FbxImportUI();o.automated_import_should_detect_type=False
    o.mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH if skeletal else u.FBXImportType.FBXIT_ANIMATION
    o.import_as_skeletal=True;o.import_mesh=skeletal;o.import_animations=not skeletal
    o.import_materials=False;o.import_textures=False;o.create_physics_asset=False
    return o

import re
md=target+'/Materials';td=target+'/Textures'

frozen=json.loads((job/'inputs.json').read_text())
def texture(g,k):
    name='T_PV2_'+g+'_'+k;label=td+'/'+name
    if existing(label):return load(label)
    t=import_file(src/'Maps'/(name+'.png'),td,name)
    C=u.TextureCompressionSettings
    t.set_editor_property('compression_settings',dict(BaseColor=C.TC_BC7,NormalDX=C.TC_NORMALMAP,ORM=C.TC_MASKS,WS1=C.TC_MASKS)[k])
    t.set_editor_property('srgb',k=='BaseColor')
    t.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_WEAPON)
    if k=='NormalDX':t.set_editor_property('flip_green_channel',False)
    if k=='WS1':t.set_editor_property('compression_no_alpha',False)
    E.set_metadata_tag(t,'PitViperSurface','PV2 4096 / '+g+' / '+k)
    save(t);return t

def instance(g,base,textures):
    name='MI_PV2_'+g;path=md+'/'+name
    if existing(path):return load(path)
    mi=load(path) if E.does_asset_exist(path) else A.create_asset(name,md,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    L.set_material_instance_parent(mi,base)
    for key,k in dict(SourceBaseColor='BaseColor',SurfaceNormal='NormalDX',SurfaceMask='WS1',PV2_ORM='ORM').items():
        L.set_material_instance_texture_parameter_value(mi,key,textures[k])
    values=dict(SourceColorWeight=1,SourceRoughnessWeight=1,SourceRoughnessPivot=.5,Roughness=.5,
        MaskUVChannel=1,AOStrength=1,EdgeWear=.035,EdgeContrast=5,EdgeBreakup=.15,EdgeHighlight=.015,
        ScratchAmount=0,HandlingPolish=.009,GrainRoughness=.002,MottleColor=0,MottleRoughness=0,
        CavityDarken=.04,CavityRoughness=.01,Stipple=0,WeaponWetness=0)
    for k,v in values.items():L.set_material_instance_scalar_parameter_value(mi,k,float(v))
    L.update_material_instance(mi);save(mi);return mi

def replace(s,inputs,upper):
    path=inputs['target']
    if existing(path):return
    folder,name=path.rsplit('/',1)
    opts=fbx_options(True);opts.skeleton=load(inputs['sk'])
    imp=opts.skeletal_mesh_import_data
    imp.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    imp.set_editor_property('use_t0_as_ref_pose',False)
    imp.set_editor_property('import_meshes_in_bone_hierarchy',True)
    imp.set_editor_property('import_morph_targets',s=='single')
    model=import_file(src/'Rigs'/s/(name+'.fbx'),folder,name,opts)
    binding={k.casefold():v for k,v in inputs['materials'].items()}
    slots=list(model.materials);saved={}
    for i,section in enumerate(slots):
        label=str(section.material_slot_name)
        ref=binding[re.sub(r'[._][0-9]{3}$','',label.casefold()).replace('_h_190','_h-190')]
        material=upper if '/MI_PV2_Upper.' in ref else load(ref)
        section.material_interface=material
        slots[i]=section;saved[label]=material.get_path_name()
    model.set_editor_property('materials',slots)
    model.set_editor_property('physics_asset',None)
    ed=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.get_default_object(u.SkeletalMeshEditorSubsystem)
    if hasattr(ed,'get_lod_build_settings'):
        settings=ed.get_lod_build_settings(model,0)
        settings.set_editor_property('use_full_precision_u_vs',True)
        settings.set_editor_property('use_high_precision_tangent_basis',True)
        settings.set_editor_property('recompute_normals',False)
        ed.set_lod_build_settings(model,0,settings)
    state['bindings'][path]=saved;save(model)
    print('FIT_STAGE saved',s,path,flush=True)
flag='Interchange.FeatureFlags.Import.FBX'
previous=u.SystemLibrary.get_console_variable_int_value(flag)
try:
    u.SystemLibrary.execute_console_command(None,flag+' 0')
    images={key:texture('Upper',key) for key in ['BaseColor','NormalDX','ORM','WS1']}
    mat=instance('Upper',load('/Game/Weapons/PitViper2011/V2_20261218/Materials/M_PV2_Surface'),images)
    for s,data in frozen['rigs'].items():replace(s,data,mat)
    state['complete']=True;record()
    print('FIT_STAGE packages',len(state['saved']),flush=True)
finally:u.SystemLibrary.execute_console_command(None,flag+' '+str(previous))
