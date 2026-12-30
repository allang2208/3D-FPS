"""Render-LOD0 geometry for cost analysis, plus saved static mesh Nanite data."""
from pathlib import Path
import os,sys,json,array
sys.dont_write_bytecode=True
tools=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(tools/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u
out=Path(os.getenv('FPSGAME_DATA',(tools.parent/'Content').resolve().parent))/'ArtProduction/BelltailSerpent/HedgeCombatCloseout_20261230'
geo=out/'geometry'
geo.mkdir(exist_ok=True)
rows=json.loads((out/'assets.json').read_bytes())['meshes']
sk=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
report=dict(meshes={},errors={})
def get(obj,key):
    try:return obj.get_editor_property(key)
    except Exception:return None
def read(key,row):
    a=u.load_asset(key)
    tags=u.EditorAssetLibrary.get_tag_values(key)
    result=report['meshes'][key]=dict(tags={str(k):str(tags.get(k)) for k in tags if any(x in str(k) for x in ['Triang','Vert','Nanite'])})
    if isinstance(a,u.StaticMesh):
        count=sm.get_lod_count(a)
        if not count or a.get_num_triangles(0)<=0:return
        if row.get('nanite'):
            result['nanite_triangles']=a.get_num_nanite_triangles()
        result.update(collision=str(get(get(a,'body_setup'),'collision_trace_flag')),
            fallback=str(get(get(a,'nanite_settings'),'generate_fallback')))
    else:
        count=sk.get_lod_count(a)
        if not count or sk.get_num_verts(a,0)<=0 or sk.get_num_sections(a,0)<=0:
            raise RuntimeError('LOD0 render resources unavailable')
        opts=u.AssetRegistryDependencyOptions()
        opts.set_editor_property('include_hard_package_references',True)
        opts.set_editor_property('include_soft_package_references',False)
        result['corpse']=[str(x) for x in u.AssetRegistryHelpers.get_asset_registry().get_dependencies(key,opts) if 'Corpse' in str(x)]
    if key.split('/')[-1] not in ['SK_SteleCantor','SK_BelltailSerpent','SK_CrimsonAntlerMoth','SK_CandleHusk',
        'SK_LanternHusk','SK_PG_Guard_Halberd','SM_CandleHusk_Candelabra']:return
    opt=u.GeometryScriptMeshReadLOD()
    opt.set_editor_property('lod_type',u.GeometryScriptLODType.RENDER_DATA)
    opt.set_editor_property('lod_index',0)
    g=u.GeometryScript_AssetUtils
    copy=g.copy_mesh_from_skeletal_mesh if isinstance(a,u.SkeletalMesh) else g.copy_mesh_from_static_mesh
    dm,ok=copy(a,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),opt)
    if ok!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('no LOD0')
    q=u.GeometryScript_MeshQueries
    _,pts,_=q.get_all_vertex_positions(dm,False)
    _,idx,_=q.get_all_triangle_indices(dm,False)
    p=u.GeometryScript_List.convert_vector_list_to_array(pts)
    t=u.GeometryScript_List.convert_triangle_list_to_array(idx)
    name=key.split('/')[-1]
    for fmt,vals in [('f',p),('i',t)]:
        with (geo/(name+'.'+fmt)).open('wb') as f:
            array.array(fmt,(v for xyz in vals for v in (xyz.x,xyz.y,xyz.z))).tofile(f)
    if len(row['materials'])>1:
        with (geo/(name+'.slot')).open('wb') as f:
            array.array('i',(u.GeometryScript_Materials.get_triangle_material_id(dm,j)[0] for j in range(len(t)))).tofile(f)
    result['triangles']=len(t)
    dm.reset()
for k,v in sorted(rows.items(),key=lambda item:item[1]['kind']!='StaticMesh'):
    try:read(k,v)
    except Exception as e:report['errors'][k]=str(e)
    (out/'render_ready.json').write_text(json.dumps(report,indent=1,ensure_ascii=False),encoding='utf8')
print('HEDGE_RENDER_DATA',report['errors'])
