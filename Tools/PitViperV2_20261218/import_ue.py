"""Write new family package names in a separate studio. Existing dependency packages are never saved."""
from pathlib import Path
import json,unreal as u,hashlib,os
here=Path(__file__).resolve().parent
proj=here.parents[1];job=proj/'Work'/here.name
src=job/'Export'
target='/Game/Weapons/PitViper2011/V2_20261218'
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
data=json.loads((src/'manifest.json').read_text())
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

def master(orm):
    name='M_PV2_Surface';path=md+'/'+name
    if existing(path):return load(path)
    m=load(path) if E.does_asset_exist(path) else A.duplicate_asset(name,md,load('/Game/Weapons/WeaponSurface/Master/M_WeaponSurface'))
    nodes=list(L.get_material_expressions(m))
    custom={str(n.get_editor_property('description')):n for n in nodes if isinstance(n,u.MaterialExpressionCustom)}
    tex=next((n for n in nodes if isinstance(n,u.MaterialExpressionTextureSampleParameter2D) and str(n.get_editor_property('parameter_name'))=='PV2_ORM'),None)
    if not tex:tex=L.create_material_expression(m,u.MaterialExpressionTextureSampleParameter2D,-2000,-1000)
    for key,value in dict(parameter_name='PV2_ORM',texture=orm,sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS,group='Source').items():tex.set_editor_property(key,value)
    for channel,key,pin in [('G','WS_ColorRough','SrcR'),('B','WS_MetalAO','Metal')]:
        if not L.connect_material_expressions(tex,channel,custom[key],pin):raise RuntimeError(key+' / '+pin)
    # B of the 4-channel surface mask carries the same AO as ORM.r. Retain dynamic rain.
    L.set_material_usage(m,u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    E.set_metadata_tag(m,'WeaponSurfaceVersion','WS1 / Viper II / ORM + Dynamic Wet')
    L.recompile_material(m);save(m);return m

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
def model(path,bindings,instances):
    if existing(path):return
    folder,name=path.rsplit('/',1)
    sk=name.startswith('SK_')
    if sk:
        opt=fbx_options(True);opt.skeleton=load(path+'_Skeleton')
        imp=opt.skeletal_mesh_import_data
        imp.set_editor_property('use_t0_as_ref_pose',False)
        imp.set_editor_property('import_meshes_in_bone_hierarchy',True)
    else:
        opt=u.FbxImportUI();opt.automated_import_should_detect_type=False
        opt.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
        opt.import_as_skeletal=False;opt.import_mesh=True;opt.import_animations=False
        opt.import_materials=False;opt.import_textures=False
        imp=opt.static_mesh_import_data;imp.combine_meshes=True;imp.auto_generate_collision=False
    imp.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    mesh=import_file(src/('Rigs' if sk else 'Grips')/(name+'.fbx'),folder,name,opt)
    key='materials' if sk else 'static_materials'
    slots=list(mesh.get_editor_property(key));applied={}
    for i,s in enumerate(slots):
        slot=re.sub(r'[._][0-9]{3}$','',str(s.material_slot_name))
        if slot=='M_PitViper2011_h_190':slot='M_PitViper2011_h-190'
        slot={k.casefold():k for k in list(data['slots'])+list(bindings)}.get(slot.casefold(),slot)
        if sk and slot in data['slots'] and not slot.endswith('tritium'):
            mat=instances[data['slots'][slot]]
        else:mat=load(bindings[slot])
        s.material_interface=mat;slots[i]=s;applied[slot]=mat.get_path_name()
    mesh.set_editor_property(key,slots)
    if sk:mesh.set_editor_property('physics_asset',None)
    sub=u.SkeletalMeshEditorSubsystem if sk else u.StaticMeshEditorSubsystem
    ed=u.get_editor_subsystem(sub) or u.get_default_object(sub)
    if hasattr(ed,'get_lod_build_settings'):
        sett=ed.get_lod_build_settings(mesh,0)
        sett.set_editor_property('use_full_precision_u_vs',True)
        sett.set_editor_property('use_high_precision_tangent_basis',True)
        sett.set_editor_property('recompute_normals',False)
        ed.set_lod_build_settings(mesh,0,sett)
    state['bindings'][path]=applied
    save(mesh);print('PV2_SAVED',name,flush=True)
flag='Interchange.FeatureFlags.Import.FBX'
old=u.SystemLibrary.get_console_variable_int_value(flag)
try:
    u.SystemLibrary.execute_console_command(None,flag+' 0')
    textures={g:{k:texture(g,k) for k in ['BaseColor','ORM','NormalDX','WS1']} for g in data['groups']}
    base=master(textures['Upper']['ORM'])
    instances={g:instance(g,base,t) for g,t in textures.items()}
    for path,bindings in frozen['bindings'].items():model(path,bindings,instances)
    state['complete']=True;record();print('PV2_SAVED',len(state['saved']),flush=True)
finally:u.SystemLibrary.execute_console_command(None,flag+' '+str(old))
