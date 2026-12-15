"""Bake selected Colab take A against the live Jason skeleton and carry reference."""
import json
import math
import os
import sys
from pathlib import Path
import unreal as ue

HERE=Path(__file__).resolve().parent
ROOT=Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
sys.path[:0]=[str(HERE.parent),str(ROOT/'Tools/WorldGeneration/VillageMagicShop/Characters')]
from retarget_pavel_colab_punches_ue5 import JasonColabRetargeterV3, q_scale
from author_natural_staff_cast import (v_add,v_sub,v_scale,v_dot,v_len,v_lerp,v_norm,q_between,
    q_norm,q_rot,q_axis_angle,q_mul,q_inv,q_slerp,q_swing_twist,ease5)

ANIM='/Game/Monsters/ScorchedFireMage/Animations/A_Pavel_NovaSlam_A2'
PLANT=(-39.,54.,-.45)
CONTACT=300
END=354
UP=(0.,0.,1.)


def ramp(t,a,b):
    return ease5((t-a)/(b-a))


def projected_elbow(previous,shoulder,source,elbow,target):
    # Transport the original hinge plane with the hand direction. In almost
    # straight poses the raw pole becomes ill-conditioned, so retain continuity.
    src=v_norm(source)
    dst=v_norm(v_sub(target,shoulder))
    ortho=v_sub(elbow,v_scale(src,v_dot(elbow,src)))
    hint=q_rot(q_between(src,dst),v_norm(ortho))
    prev_dir,prev_bend=previous
    transported=q_rot(q_between(prev_dir,dst),prev_bend)
    blend=.14+.71*ramp(v_len(ortho),1.,7.)
    blend*=ramp(v_dot(hint,transported),-.94,-.37)
    pole=v_norm(v_lerp(transported,hint,blend))
    return (dst,pole),v_add(shoulder,v_scale(pole,30.))


def left_gesture(arm,previous,origin,reach,bend,chest,rise,counter):
    # Preserve A's changing elbow angle, especially its sharp recoil. Soften the
    # nearly straight parts of the reach without holding the arm at an IK limit.
    forearm=v_sub(reach,bend)
    angle=math.degrees(math.acos(max(-1.,min(1.,v_dot(v_norm(bend),v_norm(forearm))))))
    softness=rise*(1.-ramp(angle,48.,83.))
    flex=math.sqrt(angle*angle+softness*(42.+7.*counter)**2)
    l1,l2=arm['l1'],arm['l2']
    span=math.sqrt(l1*l1+l2*l2+2.*l1*l2*math.cos(math.radians(flex)))
    # Let the wrist lead a relaxed, lower elbow as the palm turns forward.
    direction=v_norm(v_add(reach,q_rot(chest,(0.,2.6*softness,3.4*softness))))
    tip=v_add(origin,v_scale(direction,span))
    state,_=projected_elbow(previous,origin,reach,bend,tip)
    down=q_rot(chest,(0.,-.18,-1.))
    down=v_sub(down,v_scale(direction,v_dot(direction,down)))
    weight=rise*(.46-.12*counter)*ramp(v_len(down),.35,.85)
    pole=v_norm(v_lerp(state[1],down,weight))
    # Keep the unmodified transported hinge as next frame's history.
    return state,tip,v_add(origin,v_scale(pole,30.))


def bake(rig,master,sole):
    frames=[]
    history={}
    for side,arm in rig.arm.items():
        vector=v_norm(v_sub(arm['ha'],arm['sh']))
        bend=v_sub(arm['el'],arm['sh'])
        history[side]=vector,v_norm(v_sub(bend,v_scale(vector,v_dot(vector,bend))))
    for fi,J in enumerate(master['joints']):
        t=fi/60.
        pose=dict(rig.base_local)
        env=ramp(t,0,.275)*(1-ramp(t,5.34,5.90))
        if not env:
            frames.append(pose)
            continue
        pull=ramp(t,4.735,5.04)
        counter=ramp(t,3.63,4.64)*(1-pull)
        drive=pull*(1-ramp(t,5.19,5.87))
        rise=ramp(t,.06,1.07)*(1-pull)
        # Keep the feet fixed in the native combat stance. Height relative to
        # A's sustained hold retains its initial load, follow-through and settle.
        delta=v_sub(J[0],master['joints'][0][0])
        p,q,s=pose['pelvis']
        shift=(delta[0]*.68,delta[1]*.66,min(0.,(J[0][2]-92.4)*.94)-1.3*drive)
        pose['pelvis']=v_add(p,shift),q,s
        for side,ank,knee in [('l',7,4),('r',8,5)]:
            leg=rig.leg[side]
            rel=v_sub(J[knee],J[ank])
            pole=v_add(leg['foot'],v_add(v_scale(rel,.67),(0.,18.,0.)))
            rig.solve_limb_1dof(pose,'thigh_'+side,'calf_'+side,leg,leg['foot'],pole,.99985)
            rig._set_world_rot(pose,'foot_'+side,leg['r_ft'])

        # All five spine segments share the measured chest rotation. The neck
        # follows the second-order track from Blender rather than the arm IK.
        chest=tuple(master['thorax'][fi])
        follow=tuple(master['follow'][fi])
        for n,a in enumerate((.13,.32,.56,.78,1.),1):
            bn='spine_%02d'%n
            rig._set_world_rot(pose,bn,q_mul(q_scale(chest,a*.93),rig.base_world[bn][1]))
        for bn,k in [('neck_01',.73),('neck_02',.56),('head',.39)]:
            pitch=q_axis_angle((1,0,0),(1-k)*(12.*rise-17.*drive))
            rig._set_world_rot(pose,bn,q_mul(pitch,q_mul(q_scale(follow,k),rig.base_world[bn][1])))

        for side,sh,el,ha in [('l',16,18,20),('r',17,19,21)]:
            arm=rig.arm[side]
            reach=v_sub(J[ha],J[sh])
            bend=v_sub(J[el],J[sh])
            clav='clavicle_'+side
            current=rig.compute_fk(pose)[clav][1]
            if side=='r':
                elevate=24.*rise-5.5*drive
                protract=5.*rise-13.*drive
            else:
                elevate=-6.8*ramp(t,.03,1.0)+6.*drive
                protract=9.*counter-8.*drive
            adjust=q_mul(q_axis_angle(UP,protract),q_axis_angle((0.,1.,0.),elevate))
            rig._set_world_rot(pose,clav,q_mul(adjust,current))
            origin=rig.compute_fk(pose)['upperarm_'+side][0]
            if side=='l':
                history[side],tip,pole=left_gesture(arm,history[side],origin,reach,bend,chest,rise,counter)
                _,lower,_,_,angle,_=rig.solve_limb_1dof(pose,'upperarm_l','lowerarm_l',arm,tip,pole,.966)
                twist=-22.*rise-21.*counter+9.*drive
                curl=q_axis_angle(arm['l_ldir'],twist)
                local=q_mul(curl,arm['hd_local0'])
                # Relax the fingers on the reach, then gather them at the ribs.
                for bone,grip in rig.fist_local.items():
                    if bone in pose:
                        hp,hq,hs=pose[bone]
                        pose[bone]=hp,q_slerp(hq,grip,.04+.44*drive),hs
            else:
                # Preserve A's measured lift and drop. Author the bottom of the
                # actual 160 cm staff, including the equipped hand mount, onto
                # the same local point as the existing impact light and decal.
                high=ramp(t,0,.77)
                posed=(J[ha][0]-4.0,J[ha][1],J[ha][2]-1.8)
                guide=v_lerp(arm['ha'],posed,high)
                lock=ramp(t,4.79,5.0)*(1-ramp(t,5.22,5.66))
                guide=v_lerp(guide,arm['ha'],ramp(t,5.3,5.75))
                axis=v_norm(v_lerp(rig.carry_staff_axis,(.087,-.092,1.),high))
                axis=v_norm(v_lerp(axis,(.016,-.014,1.),ramp(t,4.65,4.98)))
                axis=v_norm(v_lerp(axis,rig.carry_staff_axis,ramp(t,5.23,5.85)))
                hand=arm['r_ha0']
                for _ in range(5 if lock else 1):
                    tip=v_lerp(guide,v_sub(PLANT,q_rot(hand,sole)),lock)
                    state,pole=projected_elbow(history[side],origin,reach,bend,tip)
                    _,lower,_,_,angle,_=rig.solve_limb_1dof(pose,'upperarm_r','lowerarm_r',arm,tip,pole,.974)
                    neutral=q_mul(lower,arm['hd_local0'])
                    natural=q_rot(q_mul(neutral,rig.staff_mount_q),UP)
                    hand=q_norm(q_mul(q_between(natural,axis),neutral))
                history[side]=state
                local=q_norm(q_mul(q_inv(lower),hand))
                _,_,twist=q_swing_twist(q_mul(local,q_inv(arm['hd_local0'])),arm['l_ldir'])
            bn='hand_'+side
            pose[bn]=pose[bn][0],local,pose[bn][2]
            rig.apply_arm_twist_and_elbow_correctives(pose,side,twist,angle)
        if env<1.:
            for bn,(p,r,s) in pose.items():
                bp,br,_=rig.base_local[bn]
                pose[bn]=v_lerp(bp,p,env),q_slerp(br,r,env),s
        frames.append(pose)
    return frames


def main():
    root=Path(os.environ['PAVEL_MASTER'])
    master=json.loads((root/'NovaA_Jason.json').read_text(encoding='utf8'))
    selection=json.loads((root/'selection.json').read_text(encoding='utf8'))
    data=json.loads((ROOT/'SourceAssets/ThirdPersonStaffCarryClearance20261010/authored.json').read_text(encoding='utf8'))
    mount=data['staff_mount']
    staff=ue.load_asset('/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_Body')
    end_z=staff.get_bounding_box().min.z
    sole=v_add(mount[:3],q_rot(mount[3:7],(0.,0.,end_z)))
    rig=JasonColabRetargeterV3(mount[3:7])
    frames=bake(rig,master,sole)
    path=rig.bake_clip(ANIM,frames,CONTACT/60.,'Pavel | A2 relaxed left arm | R15 v02 lift, R8 v04 strike, 60 Hz contact at 5 s')
    clip=ue.load_asset(ANIM)
    ue.EditorAssetLibrary.set_metadata_tag(clip,'AuthoringScript','Tools/Monsters/ScorchedFireMage/Nova/author_choice_a_ue.py')
    if not ue.EditorAssetLibrary.save_loaded_asset(clip,False):
        raise RuntimeError('Unable to save '+ANIM)
    out=Path(os.environ['PAVEL_AUTHOR_OUT'])
    out.mkdir(parents=True,exist_ok=True)
    receipt=dict(clip=path,master=str(root),selection=selection,fps=60,contact=CONTACT,intervals=END,
                 mount=mount,shaft_min=end_z,plant=PLANT,runtime_tested=False)
    (out/'animation.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
    print('PAVEL_A_ANIM_SAVED',path,flush=True)


if __name__=='__main__':
    main()
