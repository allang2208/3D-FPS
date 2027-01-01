"""Queued, read-only export of the two released static meshes, current PRX-7H sprint corrections
and M16 sprint entries. Only transient profiles are authored, no UPackage is saved."""
from pathlib import Path
import sys,hashlib,json,struct
import unreal as u
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0,str(project/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
batch='Retirement-20261231-1902'
work=project/'Work'/batch
out=work/('SealCapture' if Path(__file__).name=='read_seals_ue.py' else 'Capture')
out.mkdir(parents=True,exist_ok=False)
def store(name,doc):
    with (out/name).open('x',encoding='utf8')as f:json.dump(doc,f,ensure_ascii=False,sort_keys=True)
def get(path):
    obj=u.load_asset(path)
    if not obj:raise RuntimeError(path)
    return obj
def archive_hash(path):
    with (project/'Content'/(path[6:]+'.uasset')).open('rb')as f:return hashlib.sha256(f.read()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def reference(asset):
    return asset.get_path_name().split('.')[0]
def simple(v):return [float(v.x),float(v.y),float(v.z)]
def fbx(sm,dest):
    task=u.AssetExportTask()
    for k,v in [('object',sm),('filename',str(dest)),('automated',True),('prompt',False),('replace_identical',False)]:task.set_editor_property(k,v)
    opts=u.FbxExportOption()
    for k,v in [('ascii',False),('collision',False),('level_of_detail',False),('vertex_color',False),('force_front_x_axis',False)]:opts.set_editor_property(k,v)
    task.set_editor_property('options',opts)
    if not u.Exporter.run_asset_export_task(task)or not dest.is_file():raise RuntimeError(str(dest))
def geometry():
    result={}
    for state,rev in [('Exterior','R6'),('OpticClear','R19')]:
        path='/Game/Weapons/AKMIronSturgeon/'+rev+'/SM_AKM_RedRidge_'+state
        sm=get(path);file=out/(state+'.fbx')
        fbx(sm,file)
        sockets={}
        for name in ('RR_VisualMuzzleSeat','RR_VisualOpticSeat','RR_VisualLowerRail','RR_VisualCoreRotor'):
            socket=sm.find_socket(name)
            if not socket:raise RuntimeError((name,path))
            sockets[name]=simple(socket.get_editor_property('relative_location'))
        mats=[str(m.material_slot_name)for m in sm.static_materials]
        source_data=sm.get_editor_property('asset_import_data')
        result[state]=dict(path=path,hash=archive_hash(path),sockets=sockets,slots=mats,tris=[int(sm.get_num_triangles(i))for i in range(sm.get_num_lods())],
             refs=list(source_data.extract_filenames())if source_data else [])
    store('seals.json',result)
def tracks():
    assets=read(Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M16A2_MW19_20261218/Game_R1/catalog.json'))
    routes={}
    for k,r in assets.items():
        for a in r['clips']:
            if 'sprint_'not in a['key']:continue
            path=a['path'];seq=get(path);dmi=seq.get_editor_property('data_model_interface')
            fr=dmi.get_frame_rate();n=int(dmi.get_number_of_keys())
            info=routes[k+'/'+a['key']]=dict(path=path,hash=archive_hash(path),frames=n,fps=float(fr.numerator)/fr.denominator)
            if not k.endswith('_prism'):continue
            names=r['bones'];sk=get(r['mesh'])
            dest=out/(k+'__'+a['key']+'.raw')
            with dest.open('xb')as f:
                for frame in range(n):
                    poses=u.AnimationLibrary.get_bone_poses_for_time(seq,names,float(seq.get_play_length())*frame/(n-1),False,sk)
                    if len(poses)!=len(names):raise RuntimeError(path)
                    for xf in poses:
                        q=xf.rotation
                        f.write(struct.pack('<10f',*simple(xf.translation),*simple(q),q.w,*simple(xf.scale3d)))
            info['keys_file']=dest.name
    store('mw19.json',routes)
def dump_clip(clip):
    return dict(duration=float(clip.get_editor_property('duration')),base=reference(clip.get_editor_property('base')),
      tracks={str(t.get_editor_property('bone')):[list(t.get_editor_property('times')),list(t.get_editor_property('values'))] for t in clip.get_editor_property('tracks')})
def profiles():
    probe=read(project/'SourceAssets/M16SprintDoorWrist20261002/Sprint/import-receipt.json')
    result={}
    for grip,meta in probe['profiles'].items():
        path=meta['asset'].split('.')[0]
        asset=get(path);known=asset.get_editor_property('clips')
        tmp=u.new_object(u.WeaponGripProfile)
        if not tmp.get_path_name().startswith('/Engine/Transient'):raise RuntimeError('nontransient profile')
        for row in meta['refreshed']:
            base,other=get(row['base']),get(row['authored'])
            if not tmp.bake_clip(base,other):raise RuntimeError(row)
        for row in meta['refreshed']:
            def take(clips):
                return dump_clip(next(c for c in clips if c.get_editor_property('base') and reference(c.get_editor_property('base'))==row['base']))
            existing=take(known);fresh=take(tmp.get_editor_property('clips'))
            result[grip+'/'+row['role']]=dict(profile=path,asset_hash=archive_hash(path),authored=row['authored'],current=existing,replayed=fresh)
    store('profiles.json',result)
for fn in ((geometry,) if Path(__file__).name=='read_seals_ue.py' else (geometry,tracks,profiles)):
    try:fn()
    except Exception as e:
        import traceback
        store(fn.__name__+'-failure.json',dict(error=str(e),trace=traceback.format_exc()))
        u.log_error('SOURCE_LEDGER_CAPTURE_'+fn.__name__+' '+str(e))
        raise
u.log('SOURCE_LEDGER_CAPTURE_COMPLETE')
