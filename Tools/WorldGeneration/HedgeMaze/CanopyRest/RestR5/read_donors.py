"""Read native game sequences and two skeletal surfaces into the private authoring folder."""
import unreal as u, json,os
from pathlib import Path
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
base=Path(os.environ['RF_JOB'])
body=json.loads((project/'Content/ColdSteelData/player_body.json').read_text(encoding='utf-8-sig'))
support=(project/'Tools/FurnitureRest/read_chapel_pew_preview.py').read_text(encoding='utf-8-sig')
exec(support[support.index('G, B, Q, L ='):support.index('manifest =')])
for key,node in [('default',body),('kaitlin',body['body_variants']['kaitlin'])]:
    dest=base/key;dest.mkdir(parents=True,exist_ok=True)
    for label,path in [('body',node['body_mesh']),('head',node['heads'][node['default_head']]['mesh'])]:
        output=dest/(label+'.json')
        if not output.is_file():
            output.write_text(json.dumps(geometry(path,True),separators=(',',':')),encoding='utf8')
            print('T8READ surface',key,label,flush=True)
    mesh=u.load_asset(node['body_mesh'])
    ref=mesh.skeleton.get_reference_pose()
    names=[str(n) for n in u.AnimPoseExtensions.get_bone_names(ref)]
    comp=u.new_object(u.SkeletalMeshComponent)
    comp.set_skeletal_mesh_asset(mesh)
    idx={n:i for i,n in enumerate(names)}
    rig=dict(mesh=node['body_mesh'],names=names,parents=[idx.get(str(comp.get_parent_bone(n)),-1) for n in names],
             reference=[pack(u.AnimPoseExtensions.get_bone_pose(ref,n,u.AnimPoseSpaces.LOCAL)) for n in names])
    (dest/'rig.json').write_text(json.dumps(rig,separators=(',',':')))
    opt=u.AnimPoseEvaluationOptions();opt.optional_skeletal_mesh=mesh
    opt.evaluation_type=u.AnimDataEvalType.COMPRESSED;opt.should_retarget=False
    for kind in ['ChapelPew','Ward','Bench']:
        for phase in ('Enter','Idle','Exit'):
            if kind=='Bench' and phase!='Idle':continue
            role='Rest.'+kind+'.'+phase
            path=node['clips'][role];file=dest/(kind+phase+'.json')
            if file.exists():continue
            clip=u.load_asset(path)
            if not clip or clip.get_editor_property('skeleton')!=mesh.skeleton:raise ValueError(role)
            length=clip.get_play_length();keys=round(length*30)+1
            frames=[]
            for i in range(keys if kind!='Bench' else 1):
                pose=u.AnimPoseExtensions.get_anim_pose_at_time(clip,min(length,i/30),opt)
                frames.append([pack(u.AnimPoseExtensions.get_bone_pose(pose,n,u.AnimPoseSpaces.LOCAL)) for n in names])
            file.write_text(json.dumps(dict(asset=path,duration=length,rate=30,frames=frames),separators=(',',':')))
            print('T8READ donor',key,role,len(frames),flush=True)
