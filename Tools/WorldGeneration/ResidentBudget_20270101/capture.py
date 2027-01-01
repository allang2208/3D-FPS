from pathlib import Path
import sys,json,hashlib
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
W=ROOT/'Work/ResidentBudget_20270101'
W.mkdir(exist_ok=True,parents=True)
sys.path.insert(0,str(ROOT/'Tools/Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__,writes=False)
import unreal as u
u.load_module('StaticMeshEditor')
S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
base='/Game/ForestPathStudy/VillageRegion/SulfurMine/Meshes/SM_SM_'
def prop(o,k,d=None):
    try:return o.get_editor_property(k)
    except Exception:return d
def describe(o):
    body=prop(o,'body_setup')
    b=prop(prop(body,'agg_geom'),'box_elems',[])
    rows=[]
    for r in b:
        c=prop(r,'center');rot=prop(r,'rotation')
        rows.append([c.x,c.y,c.z,*[prop(r,k) for k in 'xyz'],rot.pitch,rot.yaw,rot.roll])
    m=[]
    for s in o.static_materials:
        mat=s.material_interface; parent=mat
        while prop(parent,'parent'):parent=parent.parent
        m.append([str(s.material_slot_name),mat.get_name() if mat else '', parent.get_name() if parent else '',str(prop(parent,'blend_mode'))])
    n=S.get_lod_count(o)
    return dict(boxes=rows,mats=m,collision=str(prop(body,'collision_trace_flag')),collision_lod=prop(o,'lod_for_collision'),
        verts=[S.get_number_verts(o,i) for i in range(n)],faces=[o.get_num_triangles(i) for i in range(n)],
        sections=[o.get_num_sections(i) for i in range(n)],screens=list(S.get_lod_screen_sizes(o)),bounds=str(o.get_bounds()))
def write(n,v):(W/n).write_text(json.dumps(v,indent=1,ensure_ascii=False),encoding='utf8')

data={}
for k in ('WorkGround_Terrain','WorkerShelter_V3','MinerDiningSpread_V3','ForemanAssaySet_V4'):
    obj=u.load_asset(base+k)
    data[k]=describe(obj)
    write('source.json',data)
