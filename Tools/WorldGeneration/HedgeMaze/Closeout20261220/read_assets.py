import unreal as u,os,json
from pathlib import Path
root=Path(os.environ['COURT_REPORT']);stage=root/'AssetHost'
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=stage.resolve():raise RuntimeError('wrong project')
scope=json.loads((root/'scope.json').read_text())
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.get_default_object(u.StaticMeshEditorSubsystem)
report=dict(mesh={},tex={},mat={},other={},missing=[])
def get(obj,key,default=None):
    try:return obj.get_editor_property(key)
    except Exception:return default
def attempt(fn):
    try:return fn()
    except Exception as exc:return str(exc)[:130]
def material(m):
    if not m:return None
    p=m.get_path_name().split('.')[0]
    base=m.get_base_material()
    report['mat'][p]=dict(base=base.get_path_name().split('.')[0],mode=str(get(base,'blend_mode')),nanite=get(base,'used_with_nanite'),ism=get(base,'used_with_instanced_static_meshes'),two=get(base,'two_sided'),wpo=bool(u.MaterialEditingLibrary.get_material_property_input_node(base,u.MaterialProperty.MP_WORLD_POSITION_OFFSET)))
    return p
for k in sorted(scope):
    a=u.load_asset(k)
    if not a:report['missing'].append(k);continue
    row=scope[k]
    if isinstance(a,u.StaticMesh):
        n=get(a,'nanite_settings')
        body=get(a,'body_setup');coll=get(body,'agg_geom')
        lods=int(sub.get_lod_count(a))
        row.update(nanite=get(n,'enabled'),explicit=get(n,'explicit_tangents'),fallback=get(n,'fallback_percent_triangles'),target=str(get(n,'fallback_target')),fallback_enabled=str(get(n,'generate_fallback')),lods=lods,
         tris=[attempt(lambda:a.get_num_triangles(i)) for i in range(lods)],verts=[attempt(lambda:sub.get_number_verts(a,i)) for i in range(lods)],
         sizes=attempt(lambda:list(sub.get_lod_screen_sizes(a))),slots=[material(a.get_material(i)) for i in range(len(get(a,'static_materials')))],
         collision=str(get(body,'collision_trace_flag')),simple=attempt(lambda:sub.get_simple_collision_count(a)),convex=attempt(lambda:sub.get_convex_collision_count(a)),
         boxes=len(get(coll,'box_elems',[])),uvs=attempt(lambda:sub.get_num_uv_channels(a,0)),
         tags=attempt(lambda:{str(t):str(u.EditorAssetLibrary.get_tag_values(k).get(t)) for t in u.EditorAssetLibrary.get_tag_values(k) if 'Triang' in str(t) or 'Vert' in str(t) or 'Nanite' in str(t)}))
        report['mesh'][k]=row
        u.log('court '+k+' '+str(row['tris']))
    elif isinstance(a,u.Texture2D):
        row.update(size=attempt(lambda:[a.blueprint_get_size_x(),a.blueprint_get_size_y()]),compression=str(get(a,'compression_settings')),srgb=get(a,'srgb'),never=get(a,'never_stream'),lod_bias=get(a,'lod_bias'),maxsize=get(a,'max_texture_size'),mips=str(get(a,'mip_gen_settings')),virtual=get(a,'virtual_texture_streaming'))
        report['tex'][k]=row
    elif isinstance(a,u.MaterialInterface):material(a)
    else:report['other'][k]=dict(type=a.get_class().get_name(),duration=get(a,'duration'))
(root/(os.environ['COURT_PASS']+'.json')).write_text(json.dumps(report,indent=1,default=str))
