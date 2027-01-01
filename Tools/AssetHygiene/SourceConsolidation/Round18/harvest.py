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
skels={n:'/Game/Weapons/'+p for n,p in RIGS[k].items()}
def models():
    output={}
    sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
    for name,path in skels.items():
        obj=get(path);p=folder/(name+'.fbx')
        export(obj,p)
        comp=u.new_object(u.SkeletalMeshComponent)
        comp.set_skeletal_mesh_asset(obj)
        bones=[str(comp.get_bone_name(i))for i in range(comp.get_num_bones())]
        root=obj.get_editor_property('skeleton').get_path_name()
        output[name]=dict(type='rig',file=p.name,asset=path,package_sha=sha(disk(path)),sha=sha(p),bones=bones,
            skeleton=root,morphs=[str(x)for x in obj.get_all_morph_target_names()],lods=int(sub.get_lod_count(obj)),
            slots=[str(x.material_slot_name)for x in obj.materials],
            materials=[x.material_interface.get_path_name()if x.material_interface else None for x in obj.materials])
    put('models.json',output)
    return output
def sounds():
    result={}
    for q in sound_files(k,rootdir):
        path='/Game/Weapons/'+q.relative_to(rootdir).with_suffix('').as_posix()
        obj=get(path)
        if not isinstance(obj,u.SoundWave):raise ValueError(path)
        p=folder/(q.stem+'.wav')
        export(obj,p,True)
        result[q.stem]=dict(file=p.name,asset=path,package_sha=sha(q),sha=sha(p))
    put('sounds.json',result)
def motion(ref):
    results={}
    rows=animation_files(k,rootdir)
    if len(rows)!=COUNTS[k]:raise ValueError(len(rows))
    rigs={n:get(v)for n,v in skels.items()}
    for num,q in enumerate(rows):
        if q.stem in results:raise ValueError(q.stem)
        body='factory'if k in ('AR03','AR04','AR05')else q.relative_to(rootdir/BANKS[k]).parts[0].split('_')[0]
        rig=rigs[body];names=ref[body]['bones']
        path='/Game/Weapons/'+q.relative_to(rootdir).with_suffix('').as_posix()
        obj=get(path);d=obj.get_editor_property('data_model_interface')
        n=int(d.get_number_of_keys());fr=d.get_frame_rate();t=obj.get_play_length()
        skeleton=obj.get_editor_property('skeleton').get_path_name()
        if skeleton!=ref[body]['skeleton']or n<1:raise ValueError((q.name,skeleton,ref[body]['skeleton']))
        file=folder/(q.stem+'.raw')
        pack=struct.Struct('<10f').pack
        with file.open('xb')as f:
            for i in range(n):
                poses=u.AnimationLibrary.get_bone_poses_for_time(obj,names,t*i/max(1,n-1),False,rig)
                if len(poses)!=len(names):raise ValueError(q.name)
                for xf in poses:
                    a=xf.rotation;b=xf.translation;c=xf.scale3d
                    f.write(pack(b.x,b.y,b.z,a.x,a.y,a.z,a.w,c.x,c.y,c.z))
        results[q.stem]=dict(file=file.name,asset=path,package_sha=sha(q),keys=n,bones=len(names),duration=t,body=body,rate=float(fr.numerator)/fr.denominator,sha=sha(file),skeleton=skeleton)
        if num%30==0:u.log('RIFLE_READ '+str(num)+' of '+str(len(rows)))
    put('motion.json',results)
ref=models()
sounds()
motion(ref)
u.log('RIFLE_CURRENT_CAPTURED '+k)
