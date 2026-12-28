"""Read the resident render buffers and the authored mesh/material settings. No writes to Content."""
import unreal as u,os,json,sys,traceback,collections,hashlib
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[2]/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
root=Path(os.getenv('FPS_ART_DATA','F:/FPSGAMEData'))/'ArtProduction/SourceAssets/Weapons'
out=root/here.parent.name/here.name
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
pkg='/Game/Weapons/DesertEagle/FerroMKIV_20261228/'
content=project/'Content'
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
sk=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
def get(o,k,d=None):
    try:return o.get_editor_property(k)
    except Exception:return d
def path(o):return o.get_path_name().split('.')[0] if o else None
data={k:{} for k in ['meshes','textures','materials','sounds','errors','files']}
def material(m):
    key=path(m)
    if not key or key in data['materials']:return key
    parent=get(m,'parent')
    if parent:material(parent)
    b=m
    while get(b,'parent'):b=get(b,'parent')
    data['materials'][key]=dict(base=path(b),parent=path(parent),blend=str(get(b,'blend_mode')),nanite=get(b,'used_with_nanite'),skinned=get(b,'used_with_skeletal_mesh'),morph=get(b,'used_with_morph_targets'),two_sided=get(b,'two_sided'),texture_params=[path(get(v,'parameter_value'))for v in get(m,'texture_parameter_values',[])])
    return key
def collision(b):
    g=get(b,'agg_geom')
    if not g:return None
    return [len(get(g,k,[]))for k in ('box_elems','sphere_elems','sphyl_elems','convex_elems')]
def inspect(p):
    m=u.load_asset(p)
    if not m:raise RuntimeError('Asset missing')
    f=content/(p[6:]+'.uasset')
    if f.exists():data['files'][p]=[f.stat().st_size,hashlib.sha256(f.read_bytes()).hexdigest()]
    if isinstance(m,u.Texture2D):
        data['textures'][p]=dict(size=[m.blueprint_get_size_x(),m.blueprint_get_size_y()],compression=str(get(m,'compression_settings')),srgb=get(m,'srgb'),never=get(m,'never_stream'),mips=str(get(m,'mip_gen_settings')),bias=get(m,'lod_bias'),group=str(get(m,'lod_group')),virtual=get(m,'virtual_texture_streaming'),max_size=get(m,'max_texture_size'))
    elif isinstance(m,u.SoundWave):
        data['sounds'][p]=dict(duration=get(m,'duration'),channels=get(m,'num_channels'),load=str(get(m,'loading_behavior')),loop=get(m,'looping'),volume=get(m,'volume'),attenuation=path(get(m,'attenuation_settings')),sound_class=path(get(m,'sound_class_object')))
    elif isinstance(m,u.MaterialInterface):material(m)
    elif isinstance(m,(u.SkeletalMesh,u.StaticMesh)):
        rig=isinstance(m,u.SkeletalMesh)
        api=sk if rig else sub
        count=api.get_lod_count(m)
        nan=get(m,'nanite_settings')
        row=data['meshes'][p]=dict(rig=rig,nanite=get(nan,'enabled'),fallback=get(nan,'fallback_percent_triangles'),lods=[],slots=[material(x.material_interface)for x in (m.materials if rig else m.static_materials)])
        if rig:
            phy=get(m,'physics_asset')
            row.update(skeleton=path(m.skeleton),physics=path(phy),bodies=[collision(b)for b in get(phy,'skeletal_body_setups',[])],morphs=sorted(str(x)for x in m.get_all_morph_target_names()),policy=path(get(m,'lod_settings')))
        else:
            row.update(collision=collision(get(m,'body_setup')),screens=list(sub.get_lod_screen_sizes(m)),df_scale=get(sub.get_lod_build_settings(m,0),'distance_field_resolution_scale'),sockets=[str(x) for x in sub.get_socket_names(m)] if hasattr(sub,'get_socket_names') else [x for x in ['AimGuide','MagazineExit','Emitter'] if m.find_socket(x)])
        for i in range(count):
            fn=u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh if rig else u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh
            dm,status=fn(m,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False,request_tangents=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=i))
            if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('No render LOD '+str(i))
            _,ids,_=u.GeometryScript_Materials.get_all_triangle_material_i_ds(dm)
            groups=collections.Counter(u.GeometryScript_List.convert_index_list_to_array(ids))
            row['lods'].append(dict(tri=dm.get_triangle_count(),verts=sk.get_num_verts(m,i) if rig else sub.get_number_verts(m,i),uv=u.GeometryScript_MeshQueries.get_num_uv_sets(dm),by_slot=dict(sorted(groups.items()))))
            del dm
        u.log('FERRO_MESH '+m.get_name()+' '+str(row['nanite'])+' '+str([x['tri']for x in row['lods']]))
jobs=['/Game/'+x.relative_to(content).with_suffix('').as_posix()for x in (content/pkg[6:]).rglob('*.uasset')]
parts=json.loads((root/'DesertEagleGunsmith_20261227/Model_R1/fitted_manifest.json').read_text(encoding='utf-8-sig'))['parts']
jobs+=[x['ue_path'].split('.')[0] for x in parts.values()]
jobs+=['/Game/Weapons/DesertEagle/'+k for k in ['R13/Single/SK_DE50_Manny','SovereignPyre_20261227/SK_DE50_SovereignPyre_Manny','R12/Assembly/SM_DE50_WorldMag','R12/Audio/S_DE50_Fire']]
for p in sorted(set(jobs)):
    try:inspect(p)
    except Exception:data['errors'][p]=traceback.format_exc()
dest=out/(os.getenv('FERRO_AUDIT_PHASE','assets')+'.json')
dest.write_text(json.dumps(data,indent=1,ensure_ascii=False,default=str),encoding='utf8')
u.log('FERRO_REPORT '+str({k:len(v)for k,v in data.items()}))
