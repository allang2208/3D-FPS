"""Read saved R2–R15 meshes, including the real R3 armor subset and the closed notebook."""
from pathlib import Path
import json,unreal as u
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
out=Path("F:/FPSGAMEData/ArtProduction/Afternoon/Hub/Closeout20261228")
out.mkdir(exist_ok=True,parents=True)
def get(o,key,default=None):
    try:return o.get_editor_property(key)
    except Exception:return default
def path(x):return x.get_path_name().split('.')[0] if x else None
def call(fn):
    try:return fn()
    except Exception as e:return str(e)[:180]
def screen(o):
    v=get(o,'screen_size')
    raw=get(v,'default',v)
    return round(float(raw),6) if raw is not None else None
def sub(c):return u.get_editor_subsystem(c) or u.new_object(c)
S=sub(u.SkeletalMeshEditorSubsystem)
Static=sub(u.StaticMeshEditorSubsystem)
G=u.GeometryScript_AssetUtils
report=dict(meshes=[],missing=[],runtime_tested=False,textures={},animation={},materials={})
def save():
    (out/'models.json').write_text(json.dumps(report,indent=2,default=str),encoding='utf8')
def load(p):
    x=u.load_asset(p)
    if not x:report['missing'].append(p)
    return x
roots=['Characters/Afternoon','Items/AfternoonNotebook']
pkgs=sorted('/Game/'+f.relative_to(root/'Content').with_suffix('').as_posix() for base in roots for f in (root/'Content'/base).rglob('*.uasset'))
for p in pkgs:
    key=p.split('/')[-1]
    if not key.startswith(('SK_','SM_','A_')):continue
    m=load(p)
    if not m:continue
    if isinstance(m,u.AnimSequence):
        report['animation'][p]=dict(skeleton=path(get(m,'skeleton')),length=call(lambda:m.get_play_length()),root_motion=get(m,'enable_root_motion'))
        continue
    ns=get(m,'nanite_settings')
    row=dict(path=p,type=m.get_class().get_name(),nanite=get(ns,'enabled'),ray_tracing=get(m,'support_ray_tracing'),lods=[])
    if isinstance(m,u.SkeletalMesh):
        settings=get(m,'lod_settings')
        groups=get(settings,'lod_groups',[]) or []
        lods=get(m,'lod_info',[]) or []
        row.update(skeleton=path(get(m,'skeleton')),policy=path(settings),physics=path(get(m,'physics_asset')),
                   materials=[path(get(slot,'material_interface')) for slot in get(m,'materials',[])],
                   nanite_api=[k for k in dir(m) if 'nanite' in k] if ns is None else [])
        for l in range(S.get_lod_count(m)):
            dm,r=G.copy_mesh_from_skeletal_mesh(m,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False,request_tangents=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=l))
            row['lods'].append(dict(level=l,triangles=dm.get_triangle_count(),verts=call(lambda:S.get_num_verts(m,l)),
                read_ok=r==u.GeometryScriptOutcomePins.SUCCESS,slots=[S.get_lod_material_slot(m,l,j) for j in range(S.get_num_sections(m,l))],
                screen=call(lambda:screen(lods[l])) if l<len(lods) else None,group_screen=call(lambda:screen(groups[l])) if l<len(groups) else None))
            dm.reset()
    elif isinstance(m,u.StaticMesh):
        sizes=list(Static.get_lod_screen_sizes(m))
        row.update(materials=[path(get(slot,'material_interface')) for slot in get(m,'static_materials',[])],
                   collisions=call(lambda:Static.get_simple_collision_count(m)),convex=call(lambda:Static.get_convex_collision_count(m)),
                   trace=str(get(get(m,'body_setup'),'collision_trace_flag')),df=get(m,'generate_mesh_distance_field'))
        for l in range(Static.get_lod_count(m)):
            row['lods'].append(dict(level=l,triangles=call(lambda:m.get_num_triangles(l)),verts=call(lambda:Static.get_number_verts(m,l)),screen=sizes[l]))
    report['meshes'].append(row)
    print('AFT_LOD',key,row['nanite'],[x['triangles'] for x in row['lods']],flush=True)
    save()
for p in pkgs:
    key=p.split('/')[-1]
    if key.startswith('M_Tide_'):
        m=load(p)
        if m:report['materials'][p]=dict(blend=str(get(m,'blend_mode')),skeletal=get(m,'used_with_skeletal_mesh'),params=call(lambda:[str(n) for n in u.MaterialEditingLibrary.get_scalar_parameter_names(m)]))
    if key.startswith('T_') and any(k in p for k in ['/R11/','/R14/','/R6/','/R2/','Notebook/']):
        tex=load(p)
        if tex:report['textures'][p]=dict(max_size=get(tex,'max_texture_size'),width=call(lambda:tex.blueprint_get_size_x()),height=call(lambda:tex.blueprint_get_size_y()),never_stream=get(tex,'never_stream'),mip=str(get(tex,'mip_gen_settings')))
for p in ['/Game/NiagaraExamples/FX_Weapons/Trails/NS_SimpleRibbonTrail','/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_abf5f26d70_J_MM_Idle']:
    if not u.EditorAssetLibrary.does_asset_exist(p):report['missing'].append(p)
save()
print('AFT_READ_COMPLETE',len(report['meshes']),flush=True)
