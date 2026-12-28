"""Create only /Game/Weapons/OverUnder725/Fittings, with no edits to shared optics."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
import unreal as u
E=u.EditorAssetLibrary;tools=u.AssetToolsHelpers.get_asset_tools();sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
def save(x):
    if not E.save_loaded_asset(x,False):raise RuntimeError(x.get_path_name())
    return x
def load(path):
    obj=u.load_asset(path)
    if not obj:raise RuntimeError('Missing '+path)
    return obj
def new(filename,folder,fbx=False):
    asset=ROOT+'/'+folder+'/'+filename.stem
    if E.does_asset_exist(asset) and (not fbx or filename.stem not in {'SM_725_BL01','SM_725_RL01','SM_725_FL01'}):return load(asset)
    t=u.AssetImportTask();t.automated=True;t.save=False;t.filename=str(filename)
    t.destination_path=ROOT+'/'+folder;t.destination_name=filename.stem
    if fbx:
        t.replace_existing=True;t.replace_existing_settings=True
        opt=u.FbxImportUI();opt.automated_import_should_detect_type=False;opt.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
        opt.import_as_skeletal=False;opt.import_mesh=True;opt.import_animations=False
        opt.import_materials=False;opt.import_textures=False;opt.override_full_name=True
        data=opt.static_mesh_import_data
        data.combine_meshes=True;data.auto_generate_collision=False;data.remove_degenerates=True
        data.generate_lightmap_u_vs=False;data.build_nanite=False
        data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        t.factory=u.FbxFactory();t.options=opt
    tools.import_asset_tasks([t])
    return load(asset)
def make_material():
    folder=ROOT+'/Materials';name='M_725_InlaidSteel'
    m=load(folder+'/'+name) if E.does_asset_exist(folder+'/'+name) else tools.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    lib=u.MaterialEditingLibrary
    lib.delete_all_material_expressions(m);m.set_editor_property('used_with_static_lighting',True)
    for y,(ch,sampler,compress,links) in enumerate([
        ('BaseColor','COLOR','BC7',[('RGB','BASE_COLOR')]),('NormalDX','NORMAL','NORMALMAP',[('RGB','NORMAL')]),
        ('ORM','MASKS','MASKS',[('R','AMBIENT_OCCLUSION'),('G','ROUGHNESS'),('B','METALLIC')])]):
        t=new(SOURCE/('T_725_Seat_'+ch+'.png'),'Textures')
        t.set_editor_property('srgb',ch=='BaseColor')
        t.set_editor_property('compression_settings',getattr(u.TextureCompressionSettings,'TC_'+compress))
        t.set_editor_property('max_texture_size',4096);t.set_editor_property('never_stream',False);save(t)
        tex=lib.create_material_expression(m,u.MaterialExpressionTextureSample,-500,y*320)
        tex.set_editor_property('texture',t)
        tex.set_editor_property('sampler_type',getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+sampler))
        for socket,prop in links:
            if not lib.connect_material_property(tex,socket,getattr(u.MaterialProperty,'MP_'+prop)):raise RuntimeError(prop)
    lib.recompile_material(m);return save(m)
def xyz(v):return [v.x,v.y,v.z]
def describe(s):
    bb=s.get_bounding_box()
    return {'path':s.get_path_name(),'min':xyz(bb.min),'max':xyz(bb.max),'sockets':{key:xyz(s.find_socket(key).get_editor_property("relative_location")) for key in ("SightRear","SightFront","SightUp","AimCenter","ZoomPivot","ZoomRing","Emitter","AimGuide") if s.find_socket(key)},'lods':sm.get_lod_count(s)}
def run():
    shared={'RD01':'PanoramicRedDot_20261220/Meshes/SM_RD01_Picatinny','HX10':'Holographic_20261223/Meshes/SM_HX10_Picatinny',
          'PX20':'PrismScope2X_20261223/Meshes/SM_PX20_Picatinny','EOTH':'EOTech552_20261223/Meshes/SM_EOTH_Picatinny',
          'KV':'KVScope20261019/SM_KVScope_Common','VX16':'LPVO1to6X_20261223/Meshes/SM_VX16_Picatinny','TX800':'ThermalScope_20261223/Meshes/SM_TX800R_Picatinny'}
    info={key:describe(load('/Game/Weapons/'+p)) for key,p in shared.items()}
    write(SOURCE/'optics_ue.json',info)
    existing=ROOT+'/Materials/M_725_InlaidSteel'
    surf={'AP7_InlaidSteel':load(existing) if E.does_asset_exist(existing) else make_material()}
    for name in ['FL01_Housing','FL01_Optics','FL01_Lens_AR','BL01_Graphite','RL01_Graphite']:
        family=name[:4]+('_R4' if name.startswith('RL01') else '_R3')
        surf['M_'+name+('' if name.endswith('AR') else '_4K')]=load('/Game/Weapons/TacticalDevices20260913/'+family+'/Materials/M_'+name)
    saved={}
    art=SOURCE/'Refined'
    for k,v in read(art/'assemblies.json').items():
        name=ROOT+'/Meshes/'+v['asset']
        if k not in ('BL01','RL01','FL01') and E.does_asset_exist(name):
            saved[k]=describe(load(name))
            continue
        obj=new(art/(v['asset']+'.fbx'),'Meshes',True)
        for i,slot in enumerate(obj.static_materials):obj.set_material(i,surf[str(slot.material_slot_name)])
        for name,loc in v['sockets'].items():
            so=obj.find_socket(name)
            if not so:
                so=u.StaticMeshSocket(outer=obj);so.set_editor_property('socket_name',name);obj.add_socket(so)
            so.set_editor_property('relative_location',u.Vector(*loc))
            so.set_editor_property('relative_rotation',u.Rotator(0.,0.,0.))
        red=u.StaticMeshReductionOptions();red.auto_compute_lod_screen_size=False
        red.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=frac,screen_size=size) for frac,size in [(1.,1.),(.45,.073),(.15,.022)]]
        sm.set_lods(obj,red);sm.remove_collisions(obj)
        for i in range(sm.get_lod_count(obj)):
            bs=sm.get_lod_build_settings(obj,i);bs.set_editor_property('use_full_precision_u_vs',True)
            if i==0:bs.set_editor_property('recompute_tangents',False)
            sm.set_lod_build_settings(obj,i,bs)
        obj.modify();save(obj)
        saved[k]=describe(obj)
        print('AP725_SAVED',k,flush=True)
    folder='/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms'
    for f in (SOURCE/'FramedFirearms').glob('ue_725_*_false.png'):
        package=folder+'/'+f.stem
        if not E.does_asset_exist(package):
            icon=u.AssetImportTask();icon.automated=True;icon.save=False
            icon.filename=str(f);icon.destination_path=folder;icon.destination_name=f.stem
            tools.import_asset_tasks([icon])
        tex=load(package)
        tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON)
        tex.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI);tex.set_editor_property('srgb',True)
        save(tex)
    write(SOURCE/'saved_ue.json',saved)
run()
