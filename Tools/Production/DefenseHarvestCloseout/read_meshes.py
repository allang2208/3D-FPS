import unreal as u, json,os
from pathlib import Path
root=Path(os.environ['FPS_CLOSEOUT']).resolve()
assert Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()==root/'Host'
ed=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
manifest=json.loads((root/'manifest.json').read_text(encoding='utf8'))
rows=[]
def prop(obj,k,d=None):
    try:return obj.get_editor_property(k)
    except Exception:return d
def blend(mat):
    current=mat
    while current:
        override=prop(current,'base_property_overrides')
        if override and prop(override,'override_blend_mode'):return str(prop(override,'blend_mode'))
        if prop(current,'blend_mode') is not None:return str(prop(current,'blend_mode'))
        current=prop(current,'parent')
    return 'unresolved'
for name,group in manifest['items'].items():
    mesh=u.load_asset(name)
    if not isinstance(mesh,u.StaticMesh):raise RuntimeError(name)
    body=prop(mesh,'body_setup')
    nan=prop(mesh,'nanite_settings')
    box=mesh.get_bounding_box()
    n=ed.get_lod_count(mesh)
    mats=[]
    for slot in mesh.static_materials:
        m=slot.material_interface
        mats.append(dict(material=m.get_path_name() if m else None,blend=blend(m)))
    try:simple=ed.get_simple_collision_count(mesh)
    except Exception:simple=-1
    try:convex=ed.get_convex_collision_count(mesh)
    except Exception:convex=-1
    val=dict(group=group,name=mesh.get_name(),asset=name,nanite=bool(nan.enabled),lods=n,
        triangles=[mesh.get_num_triangles(i) for i in range(n)],verts=[ed.get_number_verts(mesh,i) for i in range(n)],
        keep=prop(nan,'keep_percent_triangles'),fallback=prop(nan,'fallback_percent_triangles'),
        explicit_tangents=prop(nan,'explicit_tangents'),simple=simple,convex=convex,
        complexity=str(prop(body,'collision_trace_flag')),size_cm=[round(z,2) for z in (box.max-box.min).to_tuple()],
        min_z=round(box.min.z,3),rt=prop(mesh,'support_ray_tracing'),df=prop(mesh,'generate_mesh_distance_field'),
        cpu=prop(mesh,'allow_cpu_access'),materials=mats,bytes=manifest['files'][name]['bytes'])
    rows.append(val)
    if len(rows)%10==0: u.log('CLOSEOUT progress '+str(len(rows)))
(root/(os.environ.get('FPS_REPORT','meshes')+'.json')).write_text(json.dumps(rows,indent=2,ensure_ascii=False),encoding='utf8')
u.log('CLOSEOUT complete '+str(len(rows)))
