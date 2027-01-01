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
from assets19 import *
k=Path(__file__).stem[-4:]
assert k in GUN
folder=project/'Work'/BATCH/'Harvest'/k
folder.mkdir(parents=True,exist_ok=False)
rootdir=project/'Content/Weapons'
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
def xyz(v):return [float(v.x),float(v.y),float(v.z)]
read=allpaths(k,rootdir)
issue={}
def isolate_error(path):
    import traceback
    issue[path]=traceback.format_exc()
    u.log_warning('PISTOL EXTRACT '+path+' '+issue[path][-240:])
def pop(path):
    return '/Game/Weapons/'+path
def models():
    out={};sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
    for kind in ('rig','static'):
        for entry in read[kind]:
            path=pop(entry);name=key(entry)
            try:
                obj=get(path);p=folder/(name+'.fbx')
                if kind=='rig':
                    c=u.new_object(u.SkeletalMeshComponent);c.set_skeletal_mesh_asset(obj)
                    bones=[str(c.get_bone_name(i)) for i in range(c.get_num_bones())]
                    fields=dict(type='rig',skeleton=obj.skeleton.get_path_name(),bones=bones,lods=sub.get_lod_count(obj),
                        morphs=[str(x)for x in obj.get_all_morph_target_names()],slots=[str(t.material_slot_name)for t in obj.materials],
                        materials=[t.material_interface.get_path_name()if t.material_interface else None for t in obj.materials])
                else:
                    fields=dict(type='mesh',triangles=obj.get_num_triangles(0),lods=obj.get_num_lods(),slots=[str(x.material_slot_name)for x in obj.static_materials],
                        materials=[x.material_interface.get_path_name()if x.material_interface else None for x in obj.static_materials])
                export(obj,p)
                out[name]=dict(asset=path,package_sha=sha(disk(path)),file=p.name,sha=sha(p),**fields)
            except Exception:isolate_error(path)
    put('models.json',out);return out
def sounds():
    out={}
    for entry in read['sound']:
        path=pop(entry);name=key(entry)
        try:
            obj=get(path);p=folder/(name+'.wav')
            if not isinstance(obj,u.SoundWave):raise ValueError('not a wave')
            export(obj,p,True)
            out[name]=dict(asset=path,package_sha=sha(disk(path)),file=p.name,sha=sha(p))
        except Exception:isolate_error(path)
    put('sounds.json',out)
def motion(ref):
    out={};rigs={name:get(x['asset'])for name,x in ref.items()if x['type']=='rig'}
    pack=struct.Struct('<10f').pack
    for num,entry in enumerate(read['animation']):
        path=pop(entry);name=key(entry)
        try:
            obj=get(path);d=obj.get_editor_property('data_model_interface')
            n=int(d.get_number_of_keys());fr=d.get_frame_rate();t=obj.get_play_length()
            skeleton=obj.get_editor_property('skeleton').get_path_name()
            compatible=[m for m in rigs if ref[m]['skeleton']==skeleton]
            exact=[m for m in compatible if ref[m]['asset'].rsplit('/',1)[0] in path]
            body=(exact or compatible or [''])[0]
            rig=rigs.get(body)
            names=ref[body]['bones'] if body else [str(z)for z in d.get_bone_track_names()]
            if not names or n<1:raise ValueError((entry,n))
            file=folder/(name+'.raw')
            with file.open('xb')as f:
                for i in range(n):
                    poses=u.AnimationLibrary.get_bone_poses_for_time(obj,names,t*i/max(1,n-1),False,rig)
                    if len(poses)!=len(names):raise ValueError(path)
                    for xf in poses:
                        a=xf.rotation;b=xf.translation;c=xf.scale3d
                        f.write(pack(b.x,b.y,b.z,a.x,a.y,a.z,a.w,c.x,c.y,c.z))
            out[name]=dict(file=file.name,asset=path,package_sha=sha(disk(path)),keys=n,bones=len(names),duration=t,body=body,
                track_names=[]if body else names,rate=float(fr.numerator)/fr.denominator,sha=sha(file),skeleton=skeleton)
            if num%40==0:u.log('PISTOL READ '+str(num)+' of '+str(len(read['animation'])))
        except Exception:isolate_error(path)
    put('motion.json',out)
put('inventory.json',read)
ref=models()
sounds()
put('asset-issues.json',issue)
motion(ref)
put('issues.json',issue)
u.log('PISTOL READ END '+k+' warnings '+str(len(issue)))
