from pathlib import Path
import os,json,gc,traceback
import unreal as u
B=Path(os.environ['TACTICAL_AUDIT'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(B/'Stage').resolve():raise RuntimeError('Use isolated copy')
SS=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
KS=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
def prop(o,k,d=None):
    try:return o.get_editor_property(k)
    except Exception:return d
def path(o):return o.get_path_name().split('.')[0] if o else None
def safe(fn,*args):
    try:return fn(*args)
    except Exception:return None
def item(o):
    if not o:raise RuntimeError('missing')
    c=o.get_class().get_name();r=dict(kind=c)
    if isinstance(o,(u.SkeletalMesh,u.StaticMesh)):
        static=isinstance(o,u.StaticMesh);sub=SS if static else KS
        n=sub.get_lod_count(o)
        r.update(nanite=prop(prop(o,'nanite_settings'),'enabled'),lods=n,tri=[],vert=[],ray=prop(o,'support_ray_tracing'),df=prop(o,'generate_mesh_distance_field'),cpu=prop(o,'allow_cpu_access'),min_lod=str(prop(o,'min_lod')),mats=[path(m.material_interface) for m in (o.static_materials if static else o.materials)])
        if static:
            cfg=SS.get_lod_build_settings(o,0)
            r.update(simple=safe(SS.get_simple_collision_count,o),complex=str(prop(prop(o,'body_setup'),'collision_trace_flag')),df_scale=prop(cfg,'distance_field_resolution_scale'),sockets={})
            for nm in ('Emitter','AimGuide'):
                s=o.find_socket(nm)
                if s:
                    v=prop(s,'relative_location');r['sockets'][nm]=[v.x,v.y,v.z]
            for i in range(n):
                r['tri'].append(int(o.get_num_triangles(i)))
                r['vert'].append(safe(o.get_num_vertices,i) if hasattr(o,'get_num_vertices') else None)
        else:
            r.update(skeleton=path(o.skeleton),morphs=len(prop(o,'morph_targets',[])),phys=path(prop(o,'physics_asset')))
            for i in range(n):
                dm,status=u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(o,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=i))
                if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Skinned render LOD '+str(i))
                r['tri'].append(dm.get_triangle_count());r['vert'].append(dm.get_vertex_count());del dm
    if isinstance(o,u.Texture2D):
        r.update(size=[o.blueprint_get_size_x(),o.blueprint_get_size_y()],srgb=prop(o,'srgb'),compression=str(prop(o,'compression_settings')),mips=str(prop(o,'mip_gen_settings')),never=prop(o,'never_stream'),virtual=prop(o,'virtual_texture_streaming'),group=str(prop(o,'lod_group')),max=prop(o,'max_texture_size'))
        if hasattr(o,'get_imported_size'):
            xy=safe(o.get_imported_size)
            if xy:r['imported']=[xy.x,xy.y]
    if isinstance(o,u.MaterialInterface):
        mat=o.get_base_material() if hasattr(o,'get_base_material') else o
        r.update(blend=str(prop(mat,'blend_mode')),two_sided=prop(mat,'two_sided'),nanite_usage=prop(mat,'used_with_nanite'),skeletal=prop(mat,'used_with_skeletal_mesh'))
    return r
index=json.loads((B/'catalog.json').read_text())
source=Path(os.environ.get('TACTICAL_READ_LIST',B/'catalog.json'))
out=B/(os.environ.get('TACTICAL_RESULT','readback')+'.jsonl')
prev={json.loads(x)['rel'] for x in out.read_text(encoding='utf8').splitlines() if x.strip() and 'error' not in json.loads(x)} if out.exists() else set()
def rank(r):
    tag=index[r]
    return (tag=='Retired',not r.split('/')[-1].startswith('SK_'),tag in ('BL','RL','FL'),r)
with out.open('a',encoding='utf8') as stream:
    for j,rel in enumerate(sorted(json.loads(source.read_text()),key=rank)):
        if rel in prev:continue
        try:
            o=u.load_asset('/Game/'+rel[:-7])
            row=item(o)
        except Exception as e:
            row={'error':str(e),'detail':traceback.format_exc()[-550:]};u.log_warning('TA_ERROR '+rel+' '+str(e))
        row.update(rel=rel,group=index[rel])
        stream.write(json.dumps(row,ensure_ascii=False,default=str)+'\n');stream.flush()
        if j%15==0:u.log('TA_PROGRESS '+str(j)+' '+rel);gc.collect()
u.log('TA_DONE')
