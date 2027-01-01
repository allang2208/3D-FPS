"""Read only. No UE package, asset property, source file or existing work product is ever written."""
from pathlib import Path
import math,sys,struct,json,hashlib
import unreal as u
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0,str(project/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
g=Path(__file__).stem.rsplit('_',1)[1]
assert g in ('AKM','A762')
folder=project/'Work/RifleCloseout-20261231-2105'/g/'Capture'
folder.mkdir(parents=True,exist_ok=True)
if any(folder.iterdir()):raise FileExistsError(folder)
prod=(project/'Content').resolve().parent/'ArtProduction/SourceAssets/Weapons'
info=json.loads((prod/'AKM_MW19_20261218/Game_R1/Receipts/tracks_manifest.json').read_bytes())['weapons'][g]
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
skels={'factory':info['mesh'].split('.')[0]}
if g=='AKM':
    skels.update(firelance='/Game/Weapons/AKMIronSturgeon/R25/SK_AKM_FireLance_Base',aegis='/Game/Weapons/AKMBlackFalcon/R2/SK_AKM_BlackFalcon_FactoryIrons')
    static=['AKMBlackFalcon/R3/SM_AKM_BlackFalcon_Exterior','AKMBlackFalcon/R6/GunShield/SM_AKM_GunShield_1P','AKMBlackFalcon/R6/GunShield/SM_AKM_GunShield_Arc','ExtMagContinuity20260919/SM_ExtMag_AKM40_Continuous','AttachmentFinish20260913/AKM/Meshes/SM_AKM_drum','AKMIronSturgeon/R25/SM_AKM_FireLance_Rotor']
    static+=['AKMIronSturgeon/KineticV2/SM_AKM_FireLance_'+k for k in ('Breakthrough','JetPlume','MachCone','RefractSheath')]
else:
    skels.update(rail='/Game/Weapons/A762/V2_20261209/EMRail/SK_A762_EMRail_Manny',amethyst='/Game/Weapons/A762/V2_20261209/Amethyst/SK_A762_Amethyst_Manny')
    static=['A762/Accessories05/Meshes/SM_A762_drum','A762/Accessories05/Meshes/SM_A762_ext_mag','A762/V2_20261209/Amethyst/VFX/SM_A762Amethyst_MuzzleFlash']
static+=['DroppedMagazines_20261218/SM_DropMag_'+g.lower()]
bank=project/'Content/Weapons/AKM_MW19_R1'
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
    for s in static:
        path='/Game/Weapons/'+s;name=s.split('/')[-1]
        p=folder/(name+'.fbx');obj=get(path);export(obj,p)
        output[name]=dict(type='mesh',file=p.name,asset=path,package_sha=sha(disk(path)),sha=sha(p),
            triangles=int(obj.get_num_triangles(0)),lods=int(obj.get_num_lods()),slots=[str(m.material_slot_name)for m in obj.static_materials],
            materials=[m.material_interface.get_path_name()if m.material_interface else None for m in obj.static_materials])
    put('models.json',output)
def motions():
    output={}
    rig=get(skels['factory']);bones=info['bone_names']
    for q in sorted((bank/g).rglob('*.uasset')):
        path='/Game/Weapons/AKM_MW19_R1/'+q.relative_to(bank).with_suffix('').as_posix()
        obj=get(path);d=obj.get_editor_property('data_model_interface')
        n=int(d.get_number_of_keys());fr=d.get_frame_rate();rate=float(fr.numerator)/max(1.,fr.denominator)
        p=folder/(q.stem+'.raw')
        with p.open('xb')as f:
            for i in range(n):
                t=obj.get_play_length()*i/max(1,n-1)
                poses=u.AnimationLibrary.get_bone_poses_for_time(obj,bones,t,False,rig)
                if len(poses)!=len(bones):raise RuntimeError(path)
                for xf in poses:
                    a=xf.rotation;f.write(struct.pack('<10f',*xyz(xf.translation),*xyz(a),a.w,*xyz(xf.scale3d)))
        output[q.stem]=dict(asset=path,package_sha=sha(q),sha=sha(p),file=p.name,keys=n,rate=rate,bones=len(bones),duration=float(obj.get_play_length()),skeleton=obj.get_editor_property('skeleton').get_path_name())
    put('motion.json',output)
def sounds():
    paths=['AKM/VideoAudio20260921/S_AKM_Fire','AKM/Audio/S_AKM_DryClick','AKM/Audio/S_AKM_CriticalHit']
    if g=='AKM':
        paths+=['AKM/SuppressedAudio20260921/S_AKM_Suppressed','AKMIronSturgeon/KineticV2/Audio/SW_AKM_FireLance_Impact_1P','AKMIronSturgeon/KineticV2/Audio/SW_AKM_FireLance_Impact_3D']
        paths+=['AKM_MW19_R1/Audio/'+q.stem for q in sorted((bank/'Audio').glob('S_*.uasset'))]
    else:paths+=['RifleSuppressedAudio20261015/A762/S_A762_Suppressed_0'+str(i)for i in range(1,5)]+['A762/V2_20261209/Amethyst/Audio/S_A762Amethyst_ReloadChime']
    items={}
    for s in paths:
        path='/Game/Weapons/'+s;obj=get(path);p=folder/(s.split('/')[-1]+'.wav');export(obj,p,True)
        items[p.stem]=dict(asset=path,file=p.name,sha=sha(p),package_sha=sha(disk(path)))
    put('sounds.json',items)
def fallback():
    if g=='AKM':exec(compile(Path(__file__).with_name('read_fallback.py').read_bytes(),'read_fallback.py','exec'),{'__file__':__file__})
for fn in (motions,sounds,fallback,models):
    try:fn()
    except Exception as e:
        import traceback
        put(fn.__name__+'-error.json',dict(details=traceback.format_exc()))
        u.log_warning('RIFLE_EXPORT_INCOMPLETE '+str(e))
u.log('RIFLE_CAPTURE_END '+g)
