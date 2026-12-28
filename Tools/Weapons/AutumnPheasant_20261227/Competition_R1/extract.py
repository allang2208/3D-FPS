from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from comp import *
sys.path.insert(0,str(ROOT/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
import unreal as u
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
rows={}
def prop(obj,key,fallback=None):
    try:return obj.get_editor_property(key)
    except Exception:return fallback
def filename(obj):
    try:return obj.get_editor_property('asset_import_data').get_first_filename()
    except Exception:return ''
for k,p in all_meshes.items():
    m=u.load_asset(p)
    if not m:raise RuntimeError(p)
    row=rows[k]=dict(path=p,hash=sha(package(p)),slots=[(str(v.material_slot_name),str(prop(v,'imported_material_slot_name',v.material_slot_name)),v.material_interface.get_path_name() if v.material_interface else None) for v in m.static_materials],
        tri=[m.get_num_triangles(i) for i in range(sub.get_lod_count(m))],screen=list(sub.get_lod_screen_sizes(m)),uv=sub.get_num_uv_channels(m,0),
        simple=sub.get_simple_collision_count(m),convex=sub.get_convex_collision_count(m),source=filename(m))
    row['box']=str(m.get_bounding_box()) if hasattr(m,'get_bounding_box') else ''
    c=u.new_object(u.StaticMeshComponent);c.set_static_mesh(m)
    row['sockets']=[str(x) for x in c.get_all_socket_names()];c.set_static_mesh(None)
    write(ORIG/'models.json',rows)
    if k not in qr:continue
    dest=ORIG/(k+'.fbx')
    task=u.AssetExportTask();task.object=m;task.filename=str(dest);task.automated=True;task.prompt=False;task.replace_identical=True
    opt=u.FbxExportOption();opt.vertex_color=True;opt.level_of_detail=False;opt.collision=False
    task.options=opt;task.exporter=u.StaticMeshExporterFBX()
    if not u.Exporter.run_asset_export_task(task) or not dest.is_file():print('Missing export',k,flush=True)
    print('QR_SOURCE',k,row['tri'],flush=True)
