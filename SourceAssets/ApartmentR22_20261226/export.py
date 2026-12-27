"""Extract the true UE source models rather than assuming previous FBX paths are final."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import *
from scope import room,key
import unreal as u
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(base/'Extraction').resolve():raise RuntimeError('Extraction host only')
folder=base/'Input'
folder.mkdir(exist_ok=True)
level='/Game/GameMaps/L_CyberpunkApartment'
g=read(base.parents[1]/'AssetHygiene/ue5_native_graph.json')
paths=[p for p in g['edges_all'][level] if room(p) and g['packages'][p]['class'].endswith('.StaticMesh')]
if (project/'Work'/r.name/'extra.json').exists():paths+=read(project/'Work'/r.name/'extra.json')
def asset(x):return x.get_path_name().split('.')[0] if x else None
opts=u.FbxExportOption()
for k,v in [('collision',False),('level_of_detail',False),('ascii',False),('export_source_mesh',True)]:
    try:opts.set_editor_property(k,v)
    except Exception:pass
manifest=read(base/'extract.json') if (base/'extract.json').exists() else {}
for p in sorted(set(paths)):
    if key(p) in manifest and (folder/(key(p)+'.fbx')).exists():continue
    m=u.load_asset(p)
    if not m:raise RuntimeError(p)
    name=key(p);f=folder/(name+'.fbx')
    box=m.get_bounding_box()
    slots=m.get_editor_property('static_materials')
    bs=m.get_editor_property('body_setup')
    t=u.AssetExportTask()
    t.object=m;t.filename=str(f);t.options=opts;t.automated=True;t.prompt=False;t.replace_identical=True;t.exporter=u.StaticMeshExporterFBX()
    if not f.exists() and not u.Exporter.run_asset_export_task(t):raise RuntimeError(p)
    manifest[name]=dict(path=p,verts=m.get_num_vertices(0) if hasattr(m,'get_num_vertices') else 0,triangles=m.get_num_triangles(0),materials=[asset(s.material_interface) for s in slots],slots=[str(s.material_slot_name) for s in slots],bounds=[list(v.to_tuple()) for v in [box.min,box.max]],collision=str(bs.get_editor_property('collision_trace_flag')) if bs else None)
    if len(manifest)%30==0:write(base/'extract.json',manifest)
write(base/'extract.json',manifest)
print('AP22 extracted',len(manifest))
# Two orphaned native editor links predate the cleanup. Create local, unshared
# compatibility packages at the historical addresses, from the exact donor family.
resolved={}
for source,target in [('/Game/CitySampleBuildings/Material/M_Bldg_Prop','/Game/CitySampleBuildings/Building/Material/M_Bldg_Prop'),
('/Game/SoulCity/Environment/Meshes/Foliage/SM_Aspen_Tree_01','/Game/Environment/Meshes/Foliage/SM_Aspen_Tree_01')]:
    dst=base/'Extraction/Content'/(target[6:]+'.uasset')
    dst.resolve().relative_to((base/'Extraction/Content').resolve())
    if not dst.exists():
        copy=u.EditorAssetLibrary.duplicate_asset(source,target)
        if not copy or not u.EditorAssetLibrary.save_loaded_asset(copy,False):raise RuntimeError(target)
    resolved[target]=dict(donor=source,sha256=sha(dst))
write(base/'aliases.json',resolved)
