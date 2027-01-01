"""Only resolve protected-property gaps from Assets.json using public UMeshComponent socket enumeration."""
from pathlib import Path
import sys,json,math,traceback
import unreal as u
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0,str(project/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
folder=project/'Docs/Production/PistolChecks-20270101/native'
src=json.loads((folder/'Assets.json').read_bytes())
target=folder/'Sockets.json'
if target.exists():raise RuntimeError('prior receipt')
records={};errors={}
for path,why in src['errors'].items():
    if 'is protected and cannot be read' not in why or "Property 'Sockets'" not in why:continue
    try:
        mesh=u.load_asset(path)
        if not isinstance(mesh,u.StaticMesh) or mesh.get_path_name().split('.')[0]!=path:raise RuntimeError('wrong mesh')
        component=u.new_object(u.StaticMeshComponent)
        component.set_static_mesh(mesh)
        slots=[str(t)for t in component.get_material_slot_names()]
        points={}
        for n in component.get_all_socket_names():
            if not component.does_socket_exist(n):raise ValueError(str(n))
            transform=component.get_socket_transform(n,u.RelativeTransformSpace.RTS_COMPONENT)
            vec=transform.translation;quat=transform.rotation
            values=[vec.x,vec.y,vec.z,quat.x,quat.y,quat.z,quat.w]
            if not all(math.isfinite(z)for z in values):raise ValueError(str(n))
            points[str(n)]=values
        records[path]=dict(type='StaticMesh',sockets=points,materialSlots=slots,triangles=mesh.get_num_triangles(0))
    except Exception:errors[path]=traceback.format_exc()[-620:]
target.write_text(json.dumps(dict(assets=records,errors=errors),ensure_ascii=False),encoding='utf-8')
u.log('PI SOCKETS read=%d errors=%d'%(len(records),len(errors)))
