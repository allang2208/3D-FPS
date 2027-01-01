"""Read the UE component slot resolution and active emitters for unresolved equipment only."""
import sys,json,math
from pathlib import Path
import unreal as u
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0,str(root/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
doc=root/'Docs/Production/PistolChecks-R2-20270101'
dst=doc/'contact.json'
if dst.exists():raise RuntimeError('contact observation already exists')
def read(p):return json.loads(p.read_bytes())
cases=read(doc/'fixture.json')['options']
prior=read(doc/'Interfaces.json')['errors']
arms=read(root/'Content/ColdSteelData/tactical-hatchet-modules.json')
out=dict(runes={},socketRecords={},errors={})
def get(p):
    asset=u.load_asset(p.split('.')[0])
    if not asset or asset.get_path_name().split('.')[0]!=p.split('.')[0]:raise ValueError(p)
    return asset
def probe(p):
    c=u.new_object(u.StaticMeshComponent)
    c.set_static_mesh(get(p))
    return c
for cid in prior:
    if not cid.startswith('AXE/blade_2/'):continue
    mat=cases[cid]['installation']['surface_materials']
    out['runes'][cid]={}
    for blade,entry in arms['slots']['blade_1'].items():
        c=probe(entry['mesh'])
        record={'actual':[str(n)for n in c.get_material_slot_names()],'declared':entry['material_slot_names'],'indices':{},'applied':[]}
        out['runes'][cid][blade]=record
        for key,asset in mat.items():
            index=c.get_material_index(key);record['indices'][key]=index
            if index<0:continue
            old=c.get_material(index)
            target=get(asset);c.set_material(index,target)
            applied=c.get_material(index)==target
            c.set_material(index,old)
            if applied and old==c.get_material(index):record['applied'].append(key)
for key,t in cases.items():
    for p in t['resources']:
        if not p.split('/')[-1].startswith('SM_')or p in out['socketRecords']:continue
        try:
            c=probe(p)
            sockets={}
            for n in c.get_all_socket_names():
                if not c.does_socket_exist(n):raise ValueError(str(n))
                tr=c.get_socket_transform(n,u.RelativeTransformSpace.RTS_COMPONENT)
                q=tr.rotation;v=tr.translation
                values=[v.x,v.y,v.z,q.x,q.y,q.z,q.w]
                if not all(math.isfinite(x)for x in values):raise ValueError(str(n))
                sockets[str(n)]=values
            out['socketRecords'][p]=sockets
        except Exception as ex:out['errors'][p]=str(ex)
dst.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
