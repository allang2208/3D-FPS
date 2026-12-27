"""Build only the two dedicated fatal animations and verify the existing weapon dependency."""
import gzip, json, hashlib, os
from pathlib import Path
import unreal as u
prod=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
source=prod/'SourceAssets/Characters/PriestessGuardSet20261222/DeathR1/Anim60'
batch=prod/'PriestessGuardSet20261222/Stage5Lord/DeathR1_20261227'
base='/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard'
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
mesh=u.load_asset(base+'/Mesh/SK_PG_Guard_Halberd')
prop=u.load_asset(base+'/Weapon/SM_PG_Halberd')
if not prop or not mesh:raise RuntimeError('Guard dependency missing')
slots=[str(x.material_slot_name) for x in mesh.get_editor_property('materials')]
if 'PG_Halberd' not in slots:raise RuntimeError(str(slots))
def log(s):u.log('PG_DROP '+str(s))
log((slots,str(prop.get_material(0)),prop.get_bounding_box()))
receipt=batch/'installed.json'
report={'body':mesh.get_path_name(),'prop':prop.get_path_name(),'slot':slots.index('PG_Halberd'),'clips':{}}
for tag in ['Death','DeathDown']:
    file=source/(tag+'.json.gz')
    data=json.loads(gzip.decompress(file.read_bytes()))
    factory=u.AnimSequenceFactory()
    factory.set_editor_property('target_skeleton',mesh.skeleton)
    factory.set_editor_property('preview_skeletal_mesh',mesh)
    name='A_PG_'+tag
    dest=base+'/Animations'
    path=dest+'/'+name
    exists=E.does_asset_exist(path)
    seq=u.load_asset(path) if exists else A.create_asset(name,dest,u.AnimSequence,factory)
    if exists and E.get_metadata_tag(seq,'PG_FatalVersion')!='DeathR1':
        raise RuntimeError('Preserving unrelated sequence: '+path)
    seq.get_editor_property('platform_target_frame_rate').set_editor_property('default',u.FrameRate(60,1))
    ctrl=seq.get_editor_property('controller')
    ctrl.open_bracket('PG death 60 Hz',False)
    try:
        ctrl.set_frame_rate(u.FrameRate(60,1),False)
        ctrl.set_number_of_frames(u.FrameNumber(data['frames']),False)
        for b,keys in data['tracks'].items():
            if not exists:ctrl.add_bone_curve(b,False)
            if not ctrl.set_bone_track_keys(b,[u.Vector(*row[:3]) for row in keys],
                [u.Quat(*row[3:7]) for row in keys],[u.Vector(1.,1.,1.)]*len(keys),False):raise RuntimeError('Track '+b)
    finally:ctrl.close_bracket(False)
    seq.set_preview_skeletal_mesh(mesh)
    seq.set_retarget_source_asset(mesh)
    seq.update_retarget_source_asset_data()
    seq.set_editor_property('enable_root_motion',False)
    seq.set_editor_property('force_root_lock',True)
    if not exists:
        u.AnimationLibrary.add_animation_notify_track(seq,'PGContacts')
        for k,t in data['events'].items():u.AnimationLibrary.add_animation_sync_marker(seq,k,t,'PGContacts')
    E.set_metadata_tag(seq,'PG_FatalVersion','DeathR1')
    E.set_metadata_tag(seq,'SourceSHA',hashlib.sha256(file.read_bytes()).hexdigest())
    if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):raise RuntimeError(tag)
    if not E.save_loaded_asset(seq,False):raise RuntimeError('Save failed '+tag)
    report['clips'][tag]=dict(asset=seq.get_path_name(),frames=u.AnimationLibrary.get_num_frames(seq),
        length=seq.get_play_length(),source_sha256=hashlib.sha256(file.read_bytes()).hexdigest(),release=data['events']['Release'])
    log(report['clips'][tag])
    receipt.write_text(json.dumps(report,indent=2))
log('SAVED')
