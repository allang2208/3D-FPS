"""Read-only asset inventory for the six encounters. No actor/world creation."""
from pathlib import Path
from collections import Counter
import json,sys,os
sys.dont_write_bytecode=True
tools=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(tools/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u
root=Path(os.getenv('FPSGAME_DATA',(tools.parent/'Content').resolve().parent))
out=root/'ArtProduction/BelltailSerpent/HedgeCombatCloseout_20261230'
out.mkdir(exist_ok=True,parents=True)
roots=["/Game/Monsters/CandleHusk","/Game/Monsters/LanternHusk","/Game/Monsters/SteleCantor","/Game/Monsters/CrimsonAntlerMoth","/Game/Monsters/BelltailSerpent","/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard","/Game/Dungeons/HedgeMaze/ThornBellR1"]
lib=u.EditorAssetLibrary
sk=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
report=dict(meshes={},audio={},textures={},materials={},other={},errors={})
def persist():
    (out/'assets.json').write_text(json.dumps(report,indent=1,ensure_ascii=False,default=str),encoding='utf8')
def prop(obj,name,default=None):
    try:return obj.get_editor_property(name)
    except Exception:return default
def path(obj):
    return obj.get_path_name().split('.')[0] if obj else None
def tags(obj,fields):
    info=u.AssetRegistryHelpers.create_asset_data(obj)
    return {name:u.AssetRegistryHelpers.get_tag_value(info,name) for name in fields.split()}

def mat(obj):
    if obj is None:return None
    key=path(obj)
    if key not in report['materials']:
        base=obj
        for i in range(10):
            parent=prop(base,'parent')
            if not parent:break
            base=parent
        report['materials'][key]=dict(base=path(base),blend=str(prop(base,'blend_mode')),two_sided=prop(base,'two_sided'),
            nano=prop(base,'used_with_nanite'),instanced=prop(base,'used_with_instanced_static_meshes'))
    return key
def mesh(key,obj):
    skin=isinstance(obj,u.SkeletalMesh)
    lods=[]
    info=report['meshes'][key]=dict(kind=obj.get_class().get_name(),lods=lods,
        stats=tags(obj,'Triangles Vertices LODs NaniteEnabled NaniteTriangles NaniteVertices Bones MorphTargets MaxBoneInfluences Collision DistanceFieldSize'),
        nanite=prop(prop(obj,'nanite_settings'),'enabled'),ray=prop(obj,'support_ray_tracing'))
    if skin:
        info.update(skeleton=path(prop(obj,'skeleton')),physics=path(prop(obj,'physics_asset')),
                    materials=[mat(prop(x,'material_interface')) for x in prop(obj,'materials',[])])
        src=prop(obj,'source_models',[])
        for i in range(sk.get_lod_count(obj)):
            lod=dict(index=i,verts=sk.get_num_verts(obj,i),sections=sk.get_num_sections(obj,i))
            lods.append(lod)
            if i<len(src):lod['size']=prop(prop(src[i],'screen_size'),'default')
            opts=u.GeometryScriptMeshReadLOD()
            opts.set_editor_property('lod_type',u.GeometryScriptLODType.RENDER_DATA)
            opts.set_editor_property('lod_index',i)
            dm,ok=u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(obj,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),opts)
            if ok!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Cannot read render data '+str(i))
            lod['tri']=dm.get_triangle_count()
            if not i and lod['tri']>=80000:
                try:lod['slot_tri']=dict(Counter(u.GeometryScript_Materials.get_triangle_material_id(dm,j)[0] for j in range(lod['tri'])))
                except Exception as ex:lod['slot_error']=str(ex)
            dm.reset()
        info['asset_user_data']=[x.get_class().get_name() for x in prop(obj,'asset_user_data',[]) if x]
    else:
        n=prop(obj,'nanite_settings')
        info.update(tangents=prop(n,'explicit_tangents'),fallback=str(prop(n,'fallback_target')),
            fallback_fraction=prop(n,'fallback_percent_triangles'),simple=sm.get_simple_collision_count(obj),
            convex=sm.get_convex_collision_count(obj),materials=[mat(prop(x,'material_interface')) for x in prop(obj,'static_materials',[])])
        for i in range(sm.get_lod_count(obj)):
            lods.append(dict(index=i,tri=obj.get_num_triangles(i),verts=sm.get_number_verts(obj,i),
                distance_field=prop(sm.get_lod_build_settings(obj,i),'distance_field_resolution_scale')))
        info['screen_sizes']=list(sm.get_lod_screen_sizes(obj))
def read(key):
    obj=u.load_asset(key)
    if not obj:raise RuntimeError('Missing asset')
    if isinstance(obj,(u.StaticMesh,u.SkeletalMesh)):mesh(key,obj)
    elif isinstance(obj,u.SoundWave):
        report['audio'][key]=dict(duration=prop(obj,'duration'),loop=prop(obj,'looping'),channels=prop(obj,'num_channels'),
            compression=str(prop(obj,'sound_asset_compression_type')),load=str(prop(obj,'loading_behavior')))
    elif isinstance(obj,u.Texture2D):
        report['textures'][key]=dict(w=obj.blueprint_get_size_x(),h=obj.blueprint_get_size_y(),
            never_stream=prop(obj,'never_stream'),mips=str(prop(obj,'mip_gen_settings')),group=str(prop(obj,'lod_group')))
    elif isinstance(obj,u.MaterialInterface):mat(obj)
    elif obj.get_class().get_name()=='M14SoftBodyData':
        report['other'][key]=dict(kind='soft',corpse=path(prop(obj,'corpse_mesh')))
    else:report['other'][key]=obj.get_class().get_name()
for folder in roots:
    for name in sorted(lib.list_assets(folder,True,False)):
        key=name.split('.')[0]
        short=key.split('/')[-1]
        if not (short.startswith(('SK_','SM_','SW_','T_','DA_','M_','MI_')) or '/Audio/' in key):continue
        try:read(key)
        except Exception as ex:report['errors'][key]=str(ex)
    persist()
print('HEDGE_COMBAT_ASSETS', {k:len(v) for k,v in report.items()})
