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
pkg='/Game/Weapons/G18/Pulse18_20261229/'
content=project/'Content'
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
sk=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
def get(o,k,d=None):
    try:return o.get_editor_property(k)
    except Exception:return d
def path(o):return o.get_path_name().split('.')[0] if o else None
data={k:{} for k in ['meshes','textures','materials','sounds','errors','files','classes']}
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
    data['classes'][p]=m.get_class().get_name()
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
        row.update(labels=[str(x.material_slot_name)for x in (m.materials if rig else m.static_materials)],rt=get(m,'support_ray_tracing'),cpu=get(m,'allow_cpu_access'))
        if rig:
            row['screens']=[get(q,'screen_size') for q in get(m,'lod_info',[])]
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
            if i==0 and p.endswith('SM_P18_MarkerLauncher'):
                zero=seen=0
                apiq=u.GeometryScript_MeshQueries
                for idx in range(dm.get_triangle_count()):
                    pts=[v for v in apiq.get_triangle_positions(dm,idx) if isinstance(v,u.Vector)]
                    if len(pts)!=3:continue
                    seen+=1
                    a,b,c=pts
                    d,e,f=b.x-a.x,b.y-a.y,b.z-a.z
                    g,h,j=c.x-a.x,c.y-a.y,c.z-a.z
                    if (e*j-f*h)**2+(f*g-d*j)**2+(d*h-e*g)**2==0.:zero+=1
                row['exact_area_check']={'count':seen,'zero':zero}
            del dm
        u.log('PULSE_MESH '+m.get_name()+' '+str(row['nanite'])+' '+str([x['tri']for x in row['lods']]))

jobs=['/Game/'+x.relative_to(content).with_suffix('').as_posix()for x in (content/pkg[6:]).rglob('*.uasset')]
for p in sorted(set(jobs)):
    try:inspect(p)
    except Exception:data['errors'][p]=traceback.format_exc()
import re
bank=(project/'Source/FPSGAME/Weapons/G18X13Bank.inl').read_text('utf-8-sig')
for ref in re.findall(r'FWave (?:GearSmall|Press01|Reload02|Reload03|Release01|SupADS01) = [^\n]+?TEXT\("(/Game/[^"]+)"\)',bank):
    try:
        wave=u.load_asset(ref)
        if not wave:raise RuntimeError('Missing mechanical sound')
        data['sounds'][path(wave)]=dict(channels=get(wave,'num_channels'),duration=get(wave,'duration'),attenuation=path(get(wave,'attenuation_settings')),loading=str(get(wave,'loading_behavior')))
    except Exception:data['errors'][ref]=traceback.format_exc()
reg=u.AssetRegistryHelpers.get_asset_registry()
reg.wait_for_completion()
data['incoming']={p:sorted(str(r) for r in reg.get_referencers(p,u.AssetRegistryDependencyOptions(include_soft_package_references=True,include_hard_package_references=True))) for p in jobs}
data['ticket']=os.environ['FPSGAME_QUEUE_BATCH']
out.mkdir(parents=True,exist_ok=True)
dest=out/('mesh-'+data['ticket']+'.json')
dest.write_text(json.dumps(data,indent=1,ensure_ascii=False,default=str),encoding='utf8')
u.log('PULSE_REPORT '+str(dest))
