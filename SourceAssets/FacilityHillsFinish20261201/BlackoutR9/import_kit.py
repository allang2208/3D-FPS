"""Build separate UE mesh packages with preserved section identities and collision."""
from pathlib import Path
import sys,re,gc
sys.path.insert(0,str(Path(__file__).resolve().parent))
from batch import *
import unreal as u
here(u)
sm_api=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.StaticMeshEditorSubsystem()
tools=u.AssetToolsHelpers.get_asset_tools()
assets=u.EditorAssetLibrary
kit=read(BATCH/'kit.json')
components=read(BATCH/'components.json') if (BATCH/'components.json').is_file() else {}
cat=read(BATCH/'live.json')
collision={p['mesh'].split('.')[0] for m in cat['modules'] for p in m['parts'] if p.get('collision')}
receipt=BATCH/'imports.json'
journal=read(receipt) if receipt.exists() else {}
def process(key,row,source=None):
    src=SRC/('TangentExchange' if source is not None else 'Meshes')/(key+'.fbx')
    if not src.exists() and source is not None:return
    digest=sha(src)
    if journal.get(key,{}).get('hash')==digest:return
    native=source is not None
    if native:source=u.load_asset(row['path'])
    solid=row['path'] in collision if native else row['solid']
    folder=GAME+'/Components/'+key[-6:] if native else GAME+'/Kit'
    name=source.get_name() if native else key
    slot_count=len(row['slots'])
    ui=u.FbxImportUI()
    ui.automated_import_should_detect_type=False
    ui.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    ui.import_as_skeletal=False
    ui.import_mesh=True
    ui.import_materials=False
    ui.import_textures=False
    ui.set_editor_property('reset_to_fbx_on_material_conflict',True)
    d=ui.static_mesh_import_data
    d.combine_meshes=True
    d.convert_scene=False
    d.convert_scene_unit=True
    d.force_front_x_axis=False
    d.transform_vertex_to_absolute=True
    d.bake_pivot_in_vertex=False
    d.generate_lightmap_u_vs=False
    d.auto_generate_collision=False
    d.remove_degenerates=True
    d.build_nanite=False
    d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS if native else u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    task=u.AssetImportTask()
    task.filename=str(src)
    task.destination_name=name
    task.destination_path=folder
    task.automated=True;task.save=False;task.replace_existing=True
    task.replace_existing_settings=True
    task.options=ui;task.factory=u.FbxFactory()
    tools.import_asset_tasks([task])
    sm,=task.get_objects()
    slots=[]
    for slot in sm.get_editor_property('static_materials'):
        label=str(slot.get_editor_property('imported_material_slot_name'))
        hit=re.search(r'R9_slot_(\d+)',label,re.I)
        if not hit:raise ValueError((key,label))
        slots.append(int(hit[1]))
    if not slots:raise ValueError(key)
    if native:
        assigned=list(sm.get_editor_property("static_materials"))
        for i,j in enumerate(slots):
            mat=source.get_material(j)
            if mat:assigned[i].set_editor_property("material_interface",mat)
        sm.set_editor_property("static_materials",assigned)
    body=sm.get_editor_property('body_setup')
    if native and solid:
        orig=source.get_editor_property('body_setup')
        for field in ['agg_geom','collision_trace_flag','double_sided_geometry']:
            body.set_editor_property(field,orig.get_editor_property(field))
    else:
        body.set_editor_property('collision_trace_flag',u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE if solid else u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        body.set_editor_property('double_sided_geometry',solid)
    if solid:
        for sec in range(sm.get_num_sections(0)):
            if not sm_api.is_section_collision_enabled(sm,0,sec):sm_api.enable_section_collision(sm,True,0,sec)
    triangles=sm.get_num_triangles(0)
    # Detail strips and blended surfaces use conventional meshes. Preserve
    # collision geometry for solid objects on the non-Nanite fallback path.
    nanite=solid and triangles>=12000 and not any(x in key.lower() for x in ('glass','decal','cloth','screen','water','light'))
    if native:nanite=nanite and source.get_editor_property('nanite_settings').enabled
    if nanite:
        n=sm.get_editor_property('nanite_settings')
        n.enabled=True;n.explicit_tangents=True
        n.generate_fallback=u.NaniteGenerateFallback.ENABLED
        n.fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES
        n.fallback_percent_triangles=1.;n.fallback_relative_error=0.
        sm.set_editor_property('nanite_settings',n)
    elif triangles>=400:
        opt=u.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size=False
        opt.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=r,screen_size=s) for r,s in ((1.,1.),(.62,.22),(.30,.065))]
        if sm_api.set_lods(sm,opt)<1:raise RuntimeError(key)
    if not assets.save_loaded_asset(sm,False):raise RuntimeError(key)
    journal[key]=dict(asset=sm.get_path_name().split('.')[0],slots=slots,source=row.get('path'),hash=digest,triangles=triangles,nanite=nanite)
    write(receipt,journal)
    if len(journal)%12==0:
        del sm,task,source,body
        gc.collect()
        u.SystemLibrary.collect_garbage()
try:
    for key,row in kit.items():process(key,row)
    for key,row in components.items():
        if isinstance(row,dict):process(key,row,True)
finally:
    write(receipt,journal)
print('Saved R9 packages',len(journal))
