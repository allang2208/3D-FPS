"""Add distance LODs only to the unchanged single-LOD meshes from the cold inventory."""
from pathlib import Path
import sys, os, json, hashlib, shutil
root=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(root/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if project!=root: raise RuntimeError(str(project))
work=root/'Work/AutumnPheasant_20261227/Closeout_R1'
archive=Path(os.getenv('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/'AutumnPheasant_20261227/Closeout_R1'
original=json.loads((work/'before.json').read_text('utf8'))['mesh']
jobs={p:(1.,.12,.046) for p,v in original.items() if '/OverUnder725/Assembly/' in p and v['tri'][0]>1000}
jobs['/Game/Weapons/KVScope20261019/SM_KVScope_Common']=(1.,.072,.032)
if len(jobs)!=5: raise RuntimeError('unexpected job count')
editor=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
def sha(file): return hashlib.sha256(file.read_bytes()).hexdigest()
def inspect(m):
    component=u.new_object(u.StaticMeshComponent)
    component.set_static_mesh(m)
    sockets={}
    for key in component.get_all_socket_names():
        socket=m.find_socket(key)
        sockets[str(key)]=[str(socket.get_editor_property('relative_'+prop)) for prop in ('location','rotation','scale')]
    component.set_static_mesh(None)
    return dict(tri=[m.get_num_triangles(i) for i in range(editor.get_lod_count(m))],
        screen=[round(x,5) for x in editor.get_lod_screen_sizes(m)],
        slots=[(str(s.material_slot_name),s.material_interface.get_path_name()) for s in m.static_materials],
        simple=editor.get_simple_collision_count(m),convex=editor.get_convex_collision_count(m),
        sockets=sockets,
        nanite=m.get_editor_property('nanite_settings').enabled,verts=editor.get_number_verts(m,0))
rows={}
pending=[]
for p,sizes in jobs.items():
    m=u.load_asset(p)
    before=inspect(m)
    rel=Path(p[6:]+'.uasset')
    file=root/'Content'/rel
    backup=archive/'BeforeLOD'/rel
    if len(before['tri'])>=3: continue
    if before['tri']!=original[p]['tri'] or len(before['tri'])!=1 or before['nanite'] or before['simple'] or before['convex']:
        raise RuntimeError('source changed '+p)
    backup.parent.mkdir(exist_ok=True,parents=True)
    if not backup.exists(): shutil.copy2(file,backup)
    if sha(backup)!=sha(file): raise RuntimeError('backup conflict '+p)
    rows[p]=dict(before=before,backup=str(backup),source_sha=sha(file),source_bytes=file.stat().st_size)
    pending.append((m,file,p,sizes))
for m,file,p,sizes in pending:
    row=rows[p]
    options=u.StaticMeshReductionOptions()
    options.auto_compute_lod_screen_size=False
    options.reduction_settings=[u.StaticMeshReductionSettings(screen_size=s,percent_triangles=r) for s,r in zip(sizes,[1.,.45,.18])]
    editor.set_lods(m,options)
    editor.set_lod_screen_sizes(m,list(sizes))
    after=row['after']=inspect(m)
    if any(after[k]!=v for k,v in row['before'].items() if k not in ('screen','tri')) or after['screen']!=list(sizes) or len(after['tri'])!=3 or not row['before']['tri'][0]==after['tri'][0]>after['tri'][1]>after['tri'][2]>0:
        raise RuntimeError('geometry, materials or sockets changed '+p+' '+str(row))
for m,file,p,sizes in pending:
    if sha(file)!=rows[p]['source_sha']: raise RuntimeError('concurrent change '+p)
    if not u.EditorAssetLibrary.save_loaded_asset(m,False): raise RuntimeError('save failed '+p)
    rows[p].update(saved_sha=sha(file),saved_bytes=file.stat().st_size)
    payload=json.dumps(rows,indent=2)
    (work/'changes.json').write_text(payload,encoding='utf8')
    (archive/'changes.json').write_text(payload,encoding='utf8')
    u.log('725_LOD_SAVED '+p)
