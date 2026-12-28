"""Frame samples from the actual compiled gunplay animation proxy on the three published meshes."""
import sys,unreal as u,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from env import *
# Use the existing transient commandlet world; all spawned actors are transient.
preview_world=u.EditorLevelLibrary.get_editor_world()
u.log("HX_CONTEXT "+str(preview_world))
if not preview_world:u.EditorLoadingAndSavingUtils.new_blank_map(False)
def packed(t):
    p,q,s=t.translation,t.rotation,t.scale3d
    return [p.x,p.y,p.z,q.w,q.x,q.y,q.z,s.x,s.y,s.z]
for hand in ('r','l','solo'):
    d=json.loads((out/('poses_'+hand+'.json')).read_text(encoding='utf8'))
    sk=u.load_asset(d['mesh']);original=u.load_asset(d['stock'])
    a=u.EditorLevelLibrary.spawn_actor_from_class(u.SkeletalMeshActor,u.Vector(0,0,0),u.Rotator(),True)
    c=a.skeletal_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_skeletal_mesh_asset(sk);c.set_forced_lod(1)
    c.set_update_animation_in_editor(True);c.set_editor_property('visibility_based_anim_tick_option',u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    c.set_anim_instance_class(u.load_class(None,'/Script/FPSGAME.FPSGunplayAnimInstance'))
    ins=c.get_anim_instance()
    idle=u.load_asset(d['clips']['idle']['path'])
    space=u.RelativeTransformSpace.RTS_COMPONENT
    ep=u.AnimPoseExtensions
    opts=u.AnimPoseEvaluationOptions()
    opts.optional_skeletal_mesh=sk
    rest=ep.get_anim_pose_at_time(idle,0.,opts)
    ref={str(n):packed(ep.get_ref_bone_pose(rest,n,u.AnimPoseSpaces.WORLD)) for n in ep.get_bone_names(rest)}
    assert set(ref)==set(d['stock_ref'])
    d['ref']=ref
    d['match']=sk.skeleton==original.skeleton
    d['morphs']=[str(m) for m in sk.get_all_morph_target_names()]
    names=list(ref)
    if hand=='solo':d['clips']['exchange_extended']=dict(d['clips']['reload'])
    for key,clip in d['clips'].items():
        if key=='exchange_extended':
            c.show_material_section(5,5,False,0)
            c.show_material_section(6,6,False,0)
            u.log('POSE_EXTENDED '+str(c.is_material_section_shown(5,0)) if hasattr(c,'is_material_section_shown') else 'POSE_EXTENDED')
        seq=u.load_asset(clip['path'])
        ins.configure_preview_pose(idle,None,0.,0.,False)
        ins.configure_preview_pose(idle,seq,0.,1.,False)
        rows=[]
        for j in range(len(clip['poses'])):
            ins.configure_preview_pose(idle,seq,min(j/60.,clip['length']),1.,False)
            rows.append({b:packed(c.get_socket_transform(b,space)) for b in names})
        clip['poses']=rows
        u.log('POSE_RUNTIME '+hand+' '+key+' '+str(len(rows))+' '+str(rows[0]['WPN_root'][:3]))
    (out/('evaluated_'+hand+'.json')).write_text(json.dumps(d,separators=(',',':')),encoding='utf-8')
