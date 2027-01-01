"""Read only. No UE package, asset property, source file or existing work product is ever written."""
from pathlib import Path
import math,sys,struct,json,hashlib
import unreal as u
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0,str(project/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
from paths18 import *
from seats18 import SEATS
folder=project/'Work'/BATCH/'Harvest/Seats'
folder.mkdir(parents=True,exist_ok=False)
def put(name,row):
    with (folder/name).open('x',encoding='utf8')as f:json.dump(row,f,ensure_ascii=False,sort_keys=True)
def disk(path):return project/'Content'/(path.removeprefix('/Game/')+'.uasset')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def get(path):
    obj=u.load_asset(path)
    if not obj or obj.get_path_name().split('.')[0]!=path:raise RuntimeError(path)
    return obj
def export(obj,p,wav=False):
    if p.exists():raise RuntimeError(p)
    t=u.AssetExportTask()
    t.automated=True;t.prompt=False;t.replace_identical=False;t.object=obj;t.filename=str(p)
    if wav:t.exporter=u.SoundExporterWAV()
    else:
        t.exporter=u.SkeletalMeshExporterFBX() if isinstance(obj,u.SkeletalMesh)else u.StaticMeshExporterFBX()
        opts=u.FbxExportOption()
        for k,v in [('ascii',False),('collision',False),('level_of_detail',False),('vertex_color',True),('export_morph_targets',True),('force_front_x_axis',False)]:opts.set_editor_property(k,v)
        t.options=opts
    if not u.Exporter.run_asset_export_task(t)or not p.is_file()or p.stat().st_size<100:raise RuntimeError(p.name)

records={}
for k,paths in SEATS.items():
    out=records[k]={}
    for n in paths:
        name=n.split('/')[-1];path='/Game/Weapons/'+n
        obj=get(path);p=folder/(name+'.fbx');export(obj,p)
        out[name]=dict(asset=path,type='mesh',file=p.name,sha=sha(p),package_sha=sha(disk(path)),triangles=int(obj.get_num_triangles(0)),
            lods=int(obj.get_num_lods()),slots=[str(x.material_slot_name)for x in obj.static_materials],
            materials=[x.material_interface.get_path_name()if x.material_interface else None for x in obj.static_materials])
put('seats.json',records)
u.log('RIFLE_MAGAZINE_READ')
