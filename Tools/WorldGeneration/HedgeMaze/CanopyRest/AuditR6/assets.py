"""Read only the shipping source packages for the six courts and their active R5 roles."""
from pathlib import Path
import unreal as u,os,json,hashlib,re
out=Path(os.environ['T8_OUTPUT'])
folder=Path(os.environ['T8_CODES'])
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
content=project/'Content'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
scope={}
ref={}
catalog=read(content/'ColdSteelData/hedgemaze_catalog.json')
for k,v in catalog['meshes'].items():
    if k=='raven7_plinth' and {'raven7_bedding','raven7_paving'}<=catalog['meshes'].keys():continue
    ref.setdefault(v.split('.')[0],[]).append(k)
for name in ('HedgeThornBell','HedgeWhisperStele'):
    for path in re.findall(r'/Game/Dungeons/HedgeMaze/[a-zA-Z0-9/_]+',(project/('Source/FPSGAME/Dungeons/'+name+'.cpp')).read_text(encoding='utf-8-sig')):
        ref.setdefault(path,[]).append(name)
rooms={'T2':'BriarCloisterR1 BriarDamaskR2 BriarFontR3','T4':'ThornBellR1 ThornBellCourtR2','T5':'WhisperGardenR1 WhisperGardenR3 WhisperGardenR4 WhisperGardenR5 WhisperSocketV32','T7':'BrokenWingCourtR1 BrokenWingCourtR2 CourtCloseoutR1','HubConv':'ConfluenceObeliskR2','T8':'CanopyRestR2 CanopyBenchR3'}
for room,dirs in rooms.items():
    for d in dirs.split():
        for path in (content/'Dungeons/HedgeMaze'/d).glob('**/*.uasset'):
            key='/Game/'+path.relative_to(content).with_suffix('').as_posix()
            scope[key]=dict(room=room,refs=ref.get(key,[]),bytes=path.stat().st_size)
            if room=='T8':scope[key]['hash']=hashlib.sha256(path.read_bytes()).hexdigest()
old=(folder.parents[1]/'Closeout20261220/read_assets.py').read_text(encoding='utf-8-sig')
exec(old[old.index('sub=u.get_editor_subsystem'):old.index("(root/(os.environ['COURT_PASS']")])
for k,v in report['mesh'].items():
    if not v['refs']:continue
    a=u.load_asset(k)
    v['collisionLOD']=get(a,'lod_for_collision')
    v['uvLevel']=[sub.get_num_uv_channels(a,i) for i in range(v['lods'])]
    v['sections']=[[attempt(lambda:sub.get_lod_material_slot(a,i,j)) for j in range(a.get_num_sections(i))] for i in range(v['lods'])]
report['rest']={}
d=read(content/'ColdSteelData/player_body.json')
cfg=read(content/'ColdSteelData/hedgemaze_furniture_rest.json')
for who,c in [('Jason',d),('Kaitlin',d['body_variants']['kaitlin'])]:
    mesh=u.load_asset(c['body_mesh'])
    for name,t in cfg['clips'].items():
        path=c['clips'][name]
        a=u.load_asset(path)
        if not a:report['missing'].append(path);continue
        cam=c['furniture_camera_tracks'][name]
        report['rest'][who+'.'+name]=dict(path=path,seconds=a.get_play_length(),skeleton_ok=get(a,'skeleton')==mesh.skeleton,rate=str(get(a,'platform_target_frame_rate').get_editor_property('default')),tracks=len(u.AnimationLibrary.get_animation_track_names(a)),cam=len(cam['eyes']),same=cam['animation']==path and abs(cam['duration']-a.get_play_length())<.0001 and abs(t['duration']-a.get_play_length())<.0001)
(out/'assets.json').write_text(json.dumps(report,indent=1,default=str))
print('T8 ASSETS',[(k,len(v)) for k,v in report.items()],flush=True)
