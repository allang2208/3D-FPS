"""Save only selected rigid caster packages, in the private host."""
from pathlib import Path
import os,json
import unreal as u
host=Path(os.environ['FACILITY_R15_HOST']).resolve()
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=host:raise RuntimeError('Private project required')
assets=u.EditorAssetLibrary
jobs=json.loads((host/'recipe.json').read_bytes())
result={}
def binding(mat):
    if not mat:return {}
    parent=mat.get_base_material()
    return dict(material=mat.get_path_name(),parent=parent.get_path_name(),
        opaque=parent.get_editor_property('blend_mode')==u.BlendMode.BLEND_OPAQUE,
        nanite=bool(parent.get_editor_property('used_with_nanite')))
for key,row in jobs.items():
    path=host/'Content'/(key[6:]+'.uasset')
    if not path.resolve().is_relative_to(host) or not path.exists():raise RuntimeError(str(path))
    mesh=u.load_asset(key)
    if not isinstance(mesh,u.StaticMesh):raise RuntimeError(key)
    body=mesh.get_editor_property('body_setup')
    slots=list(mesh.get_editor_property('static_materials'))
    authored=[binding(s.material_interface) for s in slots]
    runtime=[binding(u.load_asset(row['materials'][i])) if i<len(row['materials']) and row['materials'][i] else authored[i] for i in range(len(slots))]
    info=result[key]=dict(room=row['room'],materials=runtime,original=authored,
        slots=[str(s.material_slot_name) for s in slots],
        collision=str(body.get_editor_property('collision_trace_flag')) if body else None,source_triangles=mesh.get_num_triangles(0))
    settings=mesh.get_editor_property('nanite_settings').copy()
    if len(slots)<len(row['materials']) or not all(m and m['opaque'] and m['nanite'] for m in runtime+authored):
        info['kept']='material'
    else:
        settings.enabled=True
        settings.keep_percent_triangles=1.
        settings.trim_relative_error=0.
        settings.explicit_tangents=True
        # A common quantization grid for adjacent slab edges and thin metal
        # nosings, independent of each object's very different extent.
        settings.position_precision=7
        info['position_step_cm']=2.**(-settings.position_precision)
        settings.generate_fallback=u.NaniteGenerateFallback.ENABLED
        settings.fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES
        settings.fallback_percent_triangles=1.
        settings.fallback_relative_error=0.
        mesh.set_editor_property('nanite_settings',settings)
        # The enabled flag alone does not create the cluster hierarchy.
        if not u.PlazaInstanceTools.build_nanite_data(mesh):raise RuntimeError('No built Nanite resource: '+key)
        info['nanite_triangles']=mesh.get_num_nanite_triangles()
        info['fallback_triangles']=mesh.get_num_triangles(0)
        info['source_vertices']=mesh.get_static_mesh_description(0).get_vertex_count()
        if not info['nanite_triangles'] or not info['fallback_triangles']:raise RuntimeError('Empty geometry: '+key)
        if not assets.save_loaded_asset(mesh,False):raise RuntimeError('Save failed: '+key)
        info['saved']=True
    print('FACILITY_R15',key,info.get('kept','saved'),flush=True)
    (host/'author.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')
