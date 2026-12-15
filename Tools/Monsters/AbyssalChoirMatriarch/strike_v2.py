"""Targeted 60 Hz revision. Run on RigV1 Blender master, never re-skin or rebuild other clips."""
import bpy, os, sys, math, json
from pathlib import Path
from math import radians, sin, pi, sqrt
from mathutils import Matrix as M, Vector as V
sys.path.insert(0,str(Path(__file__).parent))
import measure_strikes as audit
scene,rig,mesh = audit.scene,audit.rig,audit.mesh
src=Path(os.environ['CHOIR_SOURCE'])
batch=Path(os.environ['CHOIR_BATCH'])
timing={'Bite':dict(total=69,contact=27,launch=17),'Rake':dict(total=84,contact=36,launch=22)}
rest={b.name:b.matrix_local.copy() for b in rig.data.bones}
pt={k:v.translation.copy() for k,v in rest.items()}
T=M.Translation
def R(p=0,r=0,y=0):
    return M.Rotation(radians(y),4,'Z') @ M.Rotation(radians(r),4,'Y') @ M.Rotation(radians(p),4,'X')
def at(k,q):return T(pt[k])@q@T(-pt[k])
def clamp(u):return min(1.,max(0.,u))
def s(f,a,b):
    u=clamp((f-a)/(b-a))
    return u*u*u*(10.-15.*u+6.*u*u)
def rush(f,a,b,k):
    # Peak acceleration is late. The speed goes to zero only after contact.
    u=clamp((f-a)/(b-a))
    return (u**k)*(1.+k*(1.-u))
def hold(f,a,b,c,d):return s(f,a,b)*(1-s(f,c,d))
def P(f,a,b,k,c,d):return rush(f,a,b,k)*(1-s(f,c,d))
def two(D,names,base,goal,pole):
    a,b,c=[pt[i] for i in names]
    start=base@a
    delta=goal@c-start
    l1,l2=(b-a).length,(c-b).length
    axis=delta.normalized()
    span=max(abs(l1-l2)+.2,min(delta.length,l1+l2-.2))
    h=(l1*l1-l2*l2+span*span)/(2*span)
    v=base@b-start+V(pole)
    n=(v-axis*axis.dot(v)).normalized()
    joint=start+axis*h+n*sqrt(max(0,l1*l1-h*h))
    end=start+axis*span
    D[names[0]]=T(start)@(b-a).rotation_difference(joint-start).to_matrix().to_4x4()@T(-a)
    D[names[1]]=T(joint)@(c-b).rotation_difference(end-joint).to_matrix().to_4x4()@T(-b)
    D[names[2]]=T(end-c)@at(names[2],goal.to_3x3().to_4x4())

def pose(tag,f):
    D={}
    bite=tag=='Bite'
    sweep=M.Identity(4)
    clawPole=(5,2,0)
    clawFlex=0.
    if bite:
        # Load the hindquarters, brace both wrists, then drive hips, chest,
        # neck and mandible in sequence. The teeth close before the head rebounds.
        push=P(f,12,28,3,33,66)
        dive=P(f,15,29,3.4,32,61)
        snap=P(f,17,29,4.1,31,53)
        load=hold(f,0,15,17,28)
        recoil=hold(f,29,36,37,48)
        pull=hold(f,32,41,42,59)
        reset=hold(f,44,55,55,68)
        forward=-31*load+68*push+18*snap-24*pull-6*recoil-4*reset
        drift=-7*load+6*push-8*pull
        height=-29*load-43*push-6*dive+12*recoil+3*reset
        pitch=-6*load+13*dive-4*recoil+3*pull
        yaw=-6*load+3*push-7*pull
        roll=3*load-4*dive+5*pull
        look=4*load-4*dive+6*pull
        tilt=-3*load+18*snap-9*recoil+4*pull
        clamp_jaw=hold(f,23,28,30,39)
        jaw=-12+27*hold(f,3,18,23,28)-24*clamp_jaw+3*recoil-5*pull
    else:
        # Spiral from the hips over the planted right arm. The raised left
        # wing follows a broad curved path, reaching across the sagittal plane.
        load=hold(f,0,21,22,37)
        base=P(f,13,38,2.3,45,77)
        wind=P(f,17,40,2.8,45,76)
        whip=P(f,20,42,2.75,45,70)
        follow=hold(f,36,44,45,60)
        plant=hold(f,57,68,68,80)
        forward=-14*load+40*base+7*whip-6*plant
        drift=-21*load-18*base-12*follow+3*plant
        height=-20*load-42*base-9*follow-6*plant
        pitch=-4*load+6*wind+4*follow+1.6*plant
        yaw=26*load-32*wind-6*follow
        roll=-9*load+13*whip+6*follow
        look=-16*load+17*wind+5*follow
        tilt=4*load+8*wind+3*follow
        jaw=-12+16*hold(f,6,23,32,39)-4*follow
        ready=hold(f,4,22,47,70)
        carry=hold(f,2,23,44,70)
        strike=P(f,21,42,3,45,68)
        reach=sin(pi*rush(f,21,42,3))**1.5
        z=151*carry-91*strike-17*follow+20*hold(f,46,56,56,66)
        dx=41*ready-304*strike+24*reach+27*hold(f,48,58,58,69)
        dy=49*ready-135*strike-96*reach-14*follow-22*hold(f,42,51,52,62)
        sweep=T((dx,dy,z))@at('Wrist_L',R(-26*ready+30*strike,-17*ready+30*strike,17*ready-51*strike))
        clawPole=(22*carry+5,34*carry,43*carry)
        clawFlex=14*ready-24*whip+10*follow
    D['Pelvis']=T((drift,-forward,height))@at('Pelvis',R(.16*pitch,.16*roll,.18*yaw))
    for child,par,w in [('Spine01','Pelvis',.22),('Spine02','Spine01',.32),('Chest','Spine02',.46)]:
        D[child]=D[par]@at(child,R(w*pitch,w*roll,.82*w*yaw))
    for child,par,w in [('Neck01','Chest',.30),('Neck02','Neck01',.36),('Head','Neck02',.34)]:
        D[child]=D[par]@at(child,R(w*tilt,-.66*w*roll,w*look))
    # The source shares jaw influence with the nose. Counter the mandible
    # locally at contact to keep the upper muzzle travelling toward its target.
    if bite:D['Head']=D['Head']@at('Jaw',R(5.*clamp_jaw))
    D['Jaw']=D['Head']@T((0,0,9.*clamp_jaw if bite else 0.))@at('Jaw',R(jaw))
    for side,sign in [('L',1),('R',-1)]:
        reaching=not bite and sign==1
        fore=['Shoulder_'+side,'Elbow_'+side,'Wrist_'+side]
        two(D,fore,D['Chest'],sweep if reaching else M.Identity(4),clawPole if reaching else (sign*5,2,0))
        D['Forewing_'+side]=D[fore[1]]
        two(D,['Hip_'+side,'Knee_'+side,'Hock_'+side],D['Pelvis'],M.Identity(4),(0,-4,0))
        D['Foot_'+side]=D['Hock_'+side]
    for i in range(1,5):
        key='WingClaw%d_1_L'%i
        D[key]=D['Wrist_L']@at(key,R(clawFlex*.55,clawFlex*.22,clawFlex*(i-2.5)*.21))
    return D,V((pitch+tilt,roll,yaw+look))

def author(tag,spec,profile=pose,revision='V2',ear_response=None):
    name='A_Choir_'+tag+'_'+revision
    n=spec['total']
    action=bpy.data.actions.new(name)
    action.use_fake_user=True
    rig.animation_data.action=action
    scene.frame_start=0
    scene.frame_end=n
    pos=V((0,0,0))
    vel=V((0,0,0))
    prev={}
    for f in range(n+1):
        D,target=profile(tag,f)
        vel+=((target-pos)*385.-vel*28.)/60.
        pos+=vel/60.
        lag=(pos-target)*(1.-s(f,n-14,n))
        for side,sign in [('L',1),('R',-1)]:
            par='Head'
            for j in range(1,4):
                key='Ear%d_'%j+side
                pitch=min(12.,max(-12.,-lag.x*.49))
                roll=min(8.,max(-8.,lag.z*.32+lag.y*.16))
                if ear_response:
                    dp,dr=ear_response(f,sign,j)
                    pitch+=dp
                    roll+=dr
                D[key]=D[par]@at(key,R(pitch,roll,.18*lag.z))
                par=key
        for key,m in D.items():
            b=rig.pose.bones[key]
            basis=rest[key]
            local=basis.inverted()@D.get(b.parent.name,M.Identity(4)).inverted()@m@basis
            q=local.to_quaternion().normalized()
            if key in prev and prev[key].dot(q)<0:q.negate()
            prev[key]=q.copy()
            b.rotation_mode='QUATERNION'
            b.rotation_quaternion=q
            b.location=local.translation
            for path in ('location','rotation_quaternion'):b.keyframe_insert(data_path=path,frame=f,group=key)
    scene.frame_set(0)
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.export_scene.fbx(filepath=str(src/'FBX'/(name+'.fbx')),use_selection=True,object_types={'ARMATURE'},
        global_scale=1.,apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',axis_forward='-Y',axis_up='Z',
        add_leaf_bones=False,armature_nodetype='NULL',bake_anim=True,bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,bake_anim_force_startend_keying=True,
        bake_anim_step=1.,bake_anim_simplify_factor=0.)
    spec['asset']=name
    return name,spec['contact']
def bake_pair(specs,profile,revision):
    clips={k:author(k,v,profile,revision) for k,v in specs.items()}
    audit.trace('revised',clips)
    scene.frame_set(0)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(src/'Blender'/('Choir_Strikes_'+revision+'.blend')))
    (batch/'timing.json').write_text(json.dumps(dict(fps=60,clips=specs),indent=2),encoding='utf8')
    print('CHOIR_STRIKES_SAVED',revision)

if __name__=='__main__':
    bake_pair(timing,pose,'V2')
