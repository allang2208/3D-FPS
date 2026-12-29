"""Add only the two approved R9 clips to the active PKM skeleton under a queue ticket."""
from pathlib import Path
import sys,json,hashlib,math
from array import array
base=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(base/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=base.resolve():
    raise RuntimeError('Expected FPSGAME')
work=base/'Work/PKM_ReloadGame_R9_20261229'
meta=json.loads((work/'tracks.json').read_text(encoding='utf8'))
names=meta['bones']
lib='/Game/Weapons/PKM_MW19_R2'
E=u.EditorAssetLibrary
api=u.WeaponAnimationAuthoring
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def file(key):return base/'Content'/(key[6:]+'.uasset')
def get(pkg):
    v=u.load_asset(pkg)
    if not v:raise RuntimeError(pkg)
    return v
mesh=get('/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular')
idle=get(lib+'/Animations/A_PKM_MW19_idle')
skeleton=idle.get_skeleton()
bc=get('/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel')
saved={}
receipt=work/'import.json'
# Fetch actual installed reference poses for the action-layer grip calibration.
for family in ('idle','angled','vertical','canted','prism'):
    clip=idle if family=='idle' else get(lib+'/Grips/A_PKM_MW19_grip_'+family)
    floats=array('f')
    for x in u.AnimationLibrary.get_bone_poses_for_time(clip,names,0.,False,mesh):
        t,q,s=x.translation,x.rotation,x.scale3d
        floats.extend((t.x,t.y,t.z,q.x,q.y,q.z,q.w,s.x,s.y,s.z))
    (work/('grip_'+family+'.bin')).write_bytes(floats.tobytes())
if digest(work/'grip_idle.bin')!=meta['idle_hash']:
    raise RuntimeError('Live idle has changed; rebase the two short seams before creating assets')
jobs=[]
for role,row in meta['roles'].items():
    if role not in ('reload','reload_empty'):raise RuntimeError(role)
    key=lib+'/ReloadR9/Animations/A_PKM_MW19_'+role
    if E.does_asset_exist(key) or file(key).exists():raise FileExistsError(key)
    source=work/(role+'.bin')
    if digest(source)!=row['motion'] or row['frames']!=583 or source.stat().st_size!=583*len(names)*40:
        raise ValueError('Incomplete motion input')
    jobs.append((role,key,row,source))
for role,key,row,source in jobs:
    fac=u.AnimSequenceFactory()
    fac.set_editor_property('target_skeleton',skeleton)
    seq=u.AssetToolsHelpers.get_asset_tools().create_asset(key.rsplit('/',1)[1],key.rsplit('/',1)[0],u.AnimSequence,fac)
    if not seq:raise RuntimeError(key)
    seq.set_editor_property('bone_compression_settings',bc)
    seq.set_editor_property('interpolation',u.AnimInterpolationType.LINEAR)
    seq.set_editor_property('enable_root_motion',False)
    seq.set_preview_skeletal_mesh(mesh)
    ctrl=seq.get_editor_property('controller')
    rate=u.FrameRate(60,1)
    ctrl.open_bracket('Prime PKM R9',False)
    try:
        ctrl.set_frame_rate(rate,False)
        ctrl.set_number_of_frames(u.FrameNumber(2),False)
        if names[0] not in [str(k) for k in seq.get_editor_property('data_model_interface').get_bone_track_names()]:
            ctrl.add_bone_curve(names[0],False)
        ctrl.set_bone_track_keys(names[0],[u.Vector(0.,0.,0.)]*3,[u.Quat(0.,0.,0.,1.)]*3,[u.Vector(1.,1.,1.)]*3,False)
    finally:ctrl.close_bracket(False)
    if not api.finalize_authored_animation(seq):raise RuntimeError('Could not prime '+key)
    existing={str(k) for k in seq.get_editor_property('data_model_interface').get_bone_track_names()}
    buffer=array('f');buffer.frombytes(source.read_bytes())
    n=row['frames'];stride=len(names)*10
    ctrl.open_bracket('PKM R9 native reload',False)
    try:
        ctrl.set_frame_rate(rate,False)
        ctrl.set_number_of_frames(u.FrameNumber(n-1),False)
        for i,bone in enumerate(names):
            if bone not in existing:ctrl.add_bone_curve(bone,False)
            offsets=range(10*i,len(buffer),stride)
            loc=[u.Vector(*buffer[o:o+3]) for o in offsets]
            rot=[u.Quat(*buffer[o+3:o+7]) for o in offsets]
            scl=[u.Vector(*buffer[o+7:o+10]) for o in offsets]
            if not ctrl.set_bone_track_keys(bone,loc,rot,scl,False):raise RuntimeError(bone)
    finally:ctrl.close_bracket(False)
    if not api.finalize_authored_animation(seq):raise RuntimeError('Could not finalize '+key)
    E.set_metadata_tag(seq,'PKM_R9_Source',row['sha256'])
    if not u.EditorLoadingAndSavingUtils.save_packages([seq.get_outermost()],False):raise RuntimeError('Save failed '+key)
    saved[key]=dict(package=digest(file(key)),input=row['motion'],keys=int(seq.get_editor_property('data_model_interface').get_number_of_keys()),duration=seq.get_play_length(),tracks=len(names))
    receipt.write_text(json.dumps(saved,indent=2))
    u.log('PKM_R9_SAVED '+key)
