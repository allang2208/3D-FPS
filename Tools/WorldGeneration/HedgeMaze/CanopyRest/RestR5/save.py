"""Create new UE native AnimSequences only; no writes to the reference clips, skeletons, map or character config."""
import json,os,hashlib,unreal as u
from pathlib import Path
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
job=Path(os.environ['RF_JOB']);src=Path(os.environ['RF_SRC'])
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
pew=read(project/'SourceAssets/ChapelFurniture20261116/HangingHandsR3/authored.json')
eye={k:v['eye_offset'] for k,v in pew['variants'].items()};del pew
receipt=job/'assets_saved.json'
E=u.EditorAssetLibrary
catalog=read(project/'Content/ColdSteelData/player_body.json')
record=read(receipt) if receipt.exists() else dict(variants={},camera_tracks={},hashes={})
for who in ('default','kaitlin'):
    rig=read(job/who/'rig.json')
    config=catalog if who=='default' else catalog['body_variants'][who]
    if rig['mesh']!=config['body_mesh']:raise RuntimeError('Avatar changed during authoring')
    mesh=u.load_asset(rig['mesh'])
    opt=u.AnimPoseEvaluationOptions();opt.optional_skeletal_mesh=mesh
    opt.evaluation_type=u.AnimDataEvalType.COMPRESSED;opt.should_retarget=False
    paths=record['variants'].setdefault(who,{})
    camera=record['camera_tracks'].setdefault(who,{})
    folder=('/Game/Characters/JasonPlayer20261003/FurnitureRest20261022/' if who=='default' else '/Game/Characters/KaitlinPlayer20261023/')+'CanopyRestFitR5'
    if not E.does_directory_exist(folder):E.make_directory(folder)
    for kind in ('CanopySeat','CanopyBed'):
        for phase in ('Enter','Idle','Exit'):
            file=src/who/(kind+phase+'.json')
            digest=hashlib.sha256(file.read_bytes()).hexdigest()
            clipdata=read(file);role=clipdata['role'];donor=clipdata['asset']
            srcrole='Rest.'+('Ward' if kind=='CanopyBed' else 'ChapelPew')+'.'+phase
            if config['clips'][srcrole]!=donor:raise RuntimeError('Donor changed '+donor)
            key=who+'_'+role
            if role in paths and record['hashes'].get(key)==digest:continue
            name=('A_' if who=='default' else 'K_A_')+role.replace('.','_')
            path=folder+'/'+name
            if E.does_asset_exist(path):raise RuntimeError('Do not overwrite an existing sequence: '+path)
            obj=E.duplicate_asset(donor,path)
            if not obj:raise RuntimeError('Missing copied motion '+donor)
            frames=clipdata['frames'];rate=clipdata['rate']
            # A duplicated 30 Hz donor retains its platform resample target.
            # Set that target before the controller exposes a 60 Hz odd frame count.
            obj.get_editor_property('platform_target_frame_rate').set_editor_property('default',u.FrameRate(rate,1))
            ctl=obj.get_editor_property('controller')
            authored={str(n) for n in u.AnimationLibrary.get_animation_track_names(obj)}
            ctl.open_bracket('T8 native body contact pass',False)
            try:
                ctl.set_frame_rate(u.FrameRate(rate,1),False)
                ctl.set_number_of_frames(u.FrameNumber(len(frames)-1),False)
                for j,bone in enumerate(clipdata['names']):
                    # Resample every pre-existing track at its remapped time. Never synthesize unanimated facial bones.
                    if bone not in authored:
                        if not bone.startswith(('pelvis','spine_','neck_','head','thigh_','calf_','foot_','upperarm_','lowerarm_','hand_','thumb_','index_','middle_','ring_','pinky_')):continue
                        if all(f[j]==frames[0][j] for f in frames):continue
                        ctl.add_bone_curve(bone,False)
                    keys=[f[j] for f in frames]
                    if not ctl.set_bone_track_keys(bone,[u.Vector(*a[:3]) for a in keys],
                        [u.Quat(*a[3:7]) for a in keys],[u.Vector(*a[7:]) for a in keys],False):
                        raise RuntimeError(role+' cannot write '+bone)
            finally:ctl.close_bracket(False)
            if not u.WeaponAnimationAuthoring.finalize_authored_animation(obj) or not E.save_loaded_asset(obj,False):
                raise RuntimeError('UE save failed '+path)
            # Derive the game's dedicated first-person track from the same compressed native head transforms.
            duration=obj.get_play_length();eyes=[]
            for j in range(len(frames)):
                pose=u.AnimPoseExtensions.get_anim_pose_at_time(obj,min(duration,j/rate),opt)
                h=u.AnimPoseExtensions.get_bone_pose(pose,'head',u.AnimPoseSpaces.WORLD)
                pt=h.transform_location(u.Vector(*eye[who]))
                eyes.append([round(pt.x,4),round(pt.y,4),round(pt.z,4)])
            paths[role]=obj.get_path_name()
            record['hashes'][key]=digest
            camera[role]={'animation':paths[role],'duration':duration,'eyes':eyes}
            receipt.write_text(json.dumps(record,separators=(',',':')))
            print('T8CLIP SAVED',key,duration,flush=True)
            del frames,clipdata
record['complete']=True
receipt.write_text(json.dumps(record,separators=(',',':')))
print('T8CLIP ALL SAVED',flush=True)
