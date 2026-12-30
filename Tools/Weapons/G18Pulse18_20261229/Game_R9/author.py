"""P18 front feed. Carry the tracker in the support fingers and dock it before closing.
Author in Blender gun space, bake the independent mirrored rig and export
the synchronous prop sampler for all native viewmodel graphs."""
from pathlib import Path
import os,math,bpy,json
from mathutils import Vector as V,Matrix as M,Quaternion as Q,Euler
from math import pi,radians as rd
root=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'
dest=root/Path(__file__).parent.parent.name/'Game_R9'
master=root/'PistolFixes_20261225/Masters'
out=dest/'Motion';out.mkdir(parents=True,exist_ok=True)
def open_source(side):
    bpy.ops.wm.open_mainfile(filepath=str(master/('G18_Game_R3_'+side+'.blend')),load_ui=False)
    bpy.context.preferences.filepaths.save_version=0
    a=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
    bpy.context.scene.frame_set(0)
    return a
def pose(rig):return {b.name:b.matrix.copy() for b in rig.pose.bones}
def fac(a,b,t):
    x=min(1.,max(0.,(t-a)/(b-a)))
    return x*x*x*(10+x*(-15+6*x))
def tr(x,y,z):return M.Translation(V((x,y,z))*.01)
def r(x=0,y=0,z=0):return Euler((rd(x),rd(y),rd(z)),'XYZ').to_matrix().to_4x4()
def around(p,rot):return M.Translation(p)@rot@M.Translation(-p)
def path(t,keys):
    # Nonuniform cubic Hermite with monotonic slopes at extrema.
    if t<=keys[0][0]:return keys[0][1:]
    if t>=keys[-1][0]:return keys[-1][1:]
    k=next(i for i in range(len(keys)-1) if t<=keys[i+1][0])
    a,b=keys[k],keys[k+1];dt=b[0]-a[0];s=(t-a[0])/dt
    def vel(i,j):
        if i==0 or i==len(keys)-1:return 0
        x,y,z=keys[i-1:i+2]
        m=(y[j]-x[j])/(y[0]-x[0]);n=(z[j]-y[j])/(z[0]-y[0])
        return 2*m*n/(m+n) if m*n>0 else 0
    return [a[j]+(b[j]-a[j])*s*s*(3-2*s)+dt*s*(1-s)*((1-s)*vel(k,j)-s*vel(k+1,j)) for j in range(1,len(a))]
def lid(t):
    return path(t,[(0,0),(.122,0),(.167,13),(.264,151),(.306,146),
        (.779,146),(.822,133),(.862,55),(.894,0),(.922,2.1),(.950,0)])[0]
def token(t):
    # Soft wrist arc from below. The last alignment and seating stroke run
    # exactly on the front axis. No reverse translation of the round.
    x,y,z,a,b,c=path(t,[
        (0,11,-5,-23,31,-24,-26),(.23,11,-5,-23,31,-24,-26),
        (.308,10.65,-10.9,-18,19,-15.7,-30),(.380,8.2,-15.8,-11.4,8,-4,-27),
        (.446,4.3,-18.63,-6.5,1,6,-15),(.505,1.42,-19.01,-3.36,-4,8,-6),
        (.566,.13,-18.43,-1.732,-1.75,3,-.93),(.594,0,-17.95,-1.4824,0,0,0),
        (.652,0,-14.94,-1.4824,0,0,0),(.681,0,-14.74,-1.4824,0,0,0),
        (.737,0,-12.29,-1.4824,0,0,0),(.758,0,-11.82,-1.4824,0,0,0)])
    # Raise only the closing part of the carried object and both matching
    # fingertip contacts, retaining the R8 gun, pickup and return clocks.
    return tr(x,y,z+.5424*fac(.298,.566,t))@r(a,b,c)
def gun(t):
    # Dominant hand supports the wrist in one continuous presentation arc.
    # No Euler wobble keys: two small pressure responses on a quiet cradle.
    def rise(a,b):return fac(a,b,t)
    def bump(mid,width):return math.exp(-.5*((t-mid)/width)**2)
    def arc(a,b,c,d):return rise(a,b)*(1-rise(c,d))
    primary=arc(.018,.345,.795,1.168)
    near=arc(.137,.51,.79,1.112)
    follow=arc(.236,.594,.63,1.036)
    contact=.77*bump(.762,.034)+bump(.895,.037)
    anticipation=bump(.070,.039)*arc(.0,.062,.102,.192)
    x=-3.60*primary-1.94*follow-.058*contact
    y=8.05*primary+4.89*near+.12*contact
    z=4.72*primary+.76*follow+.105*contact-.19*anticipation
    pitch=2.26*primary-.74*follow-.37*contact-.29*anticipation
    roll=-24.1*primary-4.81*arc(.055,.316,.321,.602)+6.1*follow
    yaw=41.2*primary+12.08*follow+1.23*near
    return tr(x,y,z)@around(idle['WPN_root'].translation,r(pitch,roll,yaw))@idle['WPN_root']
rig=open_source('Single')
idle=pose(rig)
par={b.name:(b.parent.name if b.parent else None) for b in rig.pose.bones}
def relatives(P):return {n:(P[p].inverted()@P[n] if p else P[n]) for n,p in par.items()}
lidle=relatives(idle)
act=bpy.data.actions['A_G18_reload']
rig.animation_data.action=act;rig.animation_data.action_slot=act.slots[0]
bpy.context.scene.frame_set(40);source=pose(rig)
# Use the native joint frames. The distal index is a hinge, not a free
# spherical joint. Preserve translations and scales from the V9 donor.
fit=json.loads((dest/'grasp.json').read_text())
grip=M.Translation(V(fit['offset']))@tr(0,-8,13.55)@source['WPN_root'].inverted()
pinch={n:grip@a for n,a in source.items()}
def digit_set(stage):
    poses=relatives(source)
    for n,angles in fit[stage].items():
        bone=rig.data.bones[n]
        ref=bone.parent.matrix_local.inverted()@bone.matrix_local
        v=V(angles)
        poses[n]=ref@Q(v.normalized(),rd(v.length)).to_matrix().to_4x4()
    return poses
lp=digit_set('hold')
loose=digit_set('release')
def rotate_joint(base,pose,k):
    result=base.copy()
    result=base.to_quaternion().slerp(pose.to_quaternion(),k).to_matrix().to_4x4()
    result.translation=base.translation
    return result
# Move the arm rigidly up to the wrist, then redistribute roll to the two twist bones.
def arm(p,s,wrist,poleBias):
    upper='upperarm_'+s;lower='lowerarm_'+s;hand='hand_'+s
    shoulder,elbow,rest=[idle[n].translation for n in (upper,lower,hand)]
    a=(elbow-shoulder).length;b=(rest-elbow).length
    d=wrist.translation-shoulder
    if d.length>a+b-.0002:
        shift=d.normalized()*(d.length-a-b+.0002)
        p['clavicle_'+s]=M.Translation(shift)@idle['clavicle_'+s]
        shoulder=shoulder+shift;d=wrist.translation-shoulder
    axis=d.normalized();bend=elbow+poleBias-shoulder
    perp=(bend-axis*bend.dot(axis)).normalized()
    ca=(a*a+d.length_squared-b*b)/(2*d.length)
    joint=shoulder+ca*axis+math.sqrt(max(a*a-ca*ca,0))*perp
    for n,start,end,old1,old2 in [(upper,shoulder,joint,idle[upper].translation,elbow),(lower,joint,wrist.translation,elbow,rest)]:
        rot=(old2-old1).rotation_difference(end-start)
        if n==lower:
            roll=(wrist.to_quaternion()@idle[hand].to_quaternion().inverted())@rot.inverted()
            axis=(end-start).normalized()
            twist=Q((roll.w,*(axis*axis.dot(roll.axis)*math.sin(roll.angle/2)))).normalized()
            rot=Q().slerp(twist,.47)@rot
        p[n]=M.Translation(start)@rot.to_matrix().to_4x4()@M.Translation(-old1)@idle[n]
    p[hand]=wrist
    for idx,weight in [('01',.84),('02',.39)]:
        n='lowerarm_twist_'+idx+'_'+s
        if n in idle:
            plain=p[lower]@lidle[n]
            q=(wrist.to_quaternion()@(p[lower]@lidle[hand]).to_quaternion().inverted())
            axis=(wrist.translation-joint).normalized()
            twist=Q((q.w,*(axis*axis.dot(q.axis)*math.sin(q.angle/2)))).normalized()
            p[n]=around(plain.translation,Q().slerp(twist,weight).to_matrix().to_4x4())@plain
    p['ik_hand_'+s]=wrist@idle[hand].inverted()@idle['ik_hand_'+s]
def left(t):
    # Interpolate the loose part of the arc in camera space. Pivot around
    # the two finger pads from presentation until the guide takes the load.
    g=gun(t)
    start=idle['WPN_root'].inverted()@idle['hand_l']
    hand_to_ball=tr(0,-.71,.01)@r(20,-18,-8)@pinch['hand_l']
    hold=token(min(t,.688))@hand_to_ball
    wrist=g@hold
    if t<.485:
        orig=idle['hand_l']
        pts=path(t,[(0,*(orig.translation*100)),(.043,.58,-31.14,-20.59),
            (.124,6.64,-26.8,-25.2),(.219,11.9,-18.9,-36.7),
            (.267,13.54,-17.8,-37.45),(.333,14.35,-21.1,-33.55),
            (.426,10.72,-28.7,-26.47),(.485,8.17,-30.84,-23.93)])
        lift=tr(3.33,-.65,-1.52)@start
        off=g@start.lerp(lift,fac(.02,.144,t))
        off=off.lerp(wrist,fac(.083,.297,t))
        off.translation=V(pts)*.01
        wrist=off.lerp(wrist,fac(.308,.485,t))
    if t>=.688:
        # One continuous rolling thumb push through the detent. Leave space
        # for the opening cover, skim its perimeter and finish under the grip.
        x,y,z,rx,ry,rz=path(t,[(.688,0,0,0,0,0,0),
            (.757,-.78,1.40,-.24,2.8,1.1,1.7),
            (.806,-.70,1.51,-1.33,4.4,3,2.6),
            (.864,-.06,1.72,-1.82,4.75,4.3,1.35),
            (.912,.79,2.18,-2.14,3.82,4,.34),
            (1.025,3.42,4.16,-4.14,.8,.84,-1.46)])
        thumb=tr(x,y,z)@around(hold.translation,r(rx,ry,rz))@hold
        arc=tr(8.7,-4.8,-14.9)@r(11,-6,-6)@hold.to_quaternion().to_matrix().to_4x4()
        sweep=tr(4.1,-.81,-1.32)@start
        moving=thumb.lerp(arc,fac(.897,1.028,t))
        moving=moving.lerp(sweep,fac(.937,1.098,t)).lerp(start,fac(1.004,1.178,t))
        wrist=g@moving
    return wrist
def filtered(t):
    # Short centered filter across wrist handoffs. Keep the actual pinch
    # and seating frames rigid relative to the round.
    raw=left(t)
    if .497<=t<=.688:return raw
    span=.014+.018*(1-fac(.366,.481,t)+fac(.909,1.019,t))
    result=raw.copy()
    weight=1.
    for mult,w in [(1.,.53),(2.,.12)]:
        pair=left(max(0,t-span*mult)).lerp(left(min(1.18,t+span*mult)),.5)
        result=result.lerp(pair,2*w/(weight+2*w))
        weight+=w*2
    mix=fac(.006,.065,t)*(1-fac(1.107,1.169,t))
    mix*=1-fac(.419,.497,t)*(1-fac(.688,.723,t))
    return raw.lerp(result,mix)
def sample(t):
    p={};g=gun(t);p['WPN_root']=g
    w=idle['WPN_root'].inverted()
    arm(p,'r',g@w@idle['hand_r'],V((-.029,.009,-.014))*fac(.03,.242,t)*(1-fac(.87,1.164,t)))
    active=fac(.024,.212,t)*(1-fac(.921,1.156,t))
    swing=fac(.125,.375,t)*(1-fac(.37,.653,t))
    arm(p,'l',filtered(t),V((.048+.021*swing,.016,-.058-.03*swing))*active)
    for name,parent in par.items():
        if name in p:continue
        local=lidle[name]
        if name.endswith('_l') and name.startswith(('index_','thumb_','middle_','ring_','pinky_')):
            digitname=name.split('_')[0]
            lead={'thumb':.014,'index':0.,'middle':.018,'ring':.029,'pinky':.041}[digitname]
            release={'thumb':.729,'index':.669,'middle':.713,'ring':.728,'pinky':.743}[digitname]
            strength=fac(.045+lead,.244+lead,t)*(1-fac(.888+lead,1.13+lead,t))
            opened=fac(release,release+.128,t)
            local=rotate_joint(local,rotate_joint(lp[name],loose[name],opened),strength)
        p[name]=p[parent]@local if parent else local
    return p
frames=[sample(i/100) for i in range(119)]
def twin(n):return n[:-2]+('_l' if n.endswith('_r') else '_r') if n.endswith(('_l','_r')) else n
mirror=M.Diagonal(V((-1,1,1,1)))
def export(side):
    rig=open_source(side);base=pose(rig)
    rig.animation_data_clear()
    bpy.ops.object.select_all(action='DESELECT');rig.select_set(True);bpy.context.view_layer.objects.active=rig
    key='A_P18_PortFeed_'+side
    act=bpy.data.actions.new(key)
    rig.animation_data_create();rig.animation_data.action=act
    bpy.context.scene.render.fps=100;bpy.context.scene.render.fps_base=1.
    bpy.context.scene.frame_start=0;bpy.context.scene.frame_end=118
    last={}
    for i,fr in enumerate(frames):
        poses={}
        for b in rig.pose.bones:
            n=b.name
            src=twin(n) if side=='Left' else n
            if src not in fr:src=n
            target=fr[src] if side=='Single' else mirror@fr[src]@idle[src].inverted()@mirror@base[n]
            if n.startswith('WPN_') and n!='WPN_root' and b.parent:
                target=poses[b.parent.name]@base[b.parent.name].inverted()@base[n]
            poses[n]=target
            local=b.bone.matrix_local.inverted()@b.parent.bone.matrix_local@poses[b.parent.name].inverted()@target if b.parent else b.bone.matrix_local.inverted()@target
            q=local.to_quaternion().normalized()
            if n in last and last[n].dot(q)<0:q.negate()
            last[n]=q
            # A mirrored asymmetric rest rig must never move a finger socket.
            if n.startswith(('index_','thumb_','middle_','ring_','pinky_')):
                local.translation=V((0,0,0))
            b.rotation_mode='QUATERNION';b.rotation_quaternion=q;b.location=local.translation
            b.keyframe_insert(data_path='location',frame=i)
            b.keyframe_insert(data_path='rotation_quaternion',frame=i)
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for pt in fc.keyframe_points:pt.interpolation='LINEAR'
    bpy.context.scene.frame_set(0)
    bpy.ops.export_scene.fbx(filepath=str(out/(key+'.fbx')),axis_forward='-Y',axis_up='Z',add_leaf_bones=False,use_selection=True,
        object_types={'ARMATURE'},bake_anim=True,bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False,bake_anim_step=1.,bake_anim_simplify_factor=0.,path_mode='STRIP')
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(key+'.blend')),compress=True)
# Positive local Y in UE points forward. Both roots use the same forward and up.
with (out/'P18FeedKeys.inl').open('w',encoding='utf8') as f:
    f.write('// Generated alongside the V9 animation. Gun-local cm, forward and up vectors, cap angle.\n')
    # Transfer the reference from the animated hand to the receiver on contact.
    hand_to_round=(frames[55]['hand_l'].inverted()@frames[55]['WPN_root'])@token(.55)
    for i,pose_frame in enumerate(frames):
        t=i/100
        carried=pose_frame['WPN_root'].inverted()@pose_frame['hand_l']@hand_to_round
        x=carried.lerp(token(t),fac(.635,.682,t))
        def ue(v):return [v.x,-v.y,v.z]
        v=ue(x.translation*100)+ue(x.to_3x3()@V((0,-1,0)))+ue(x.to_3x3()@V((0,0,1)))+[lid(t)]
        f.write('{'+','.join('%.7ff'%z for z in v)+'},\n')
for side in ('Single','Left'):export(side)
