"""Choir V2. Use rigid segment FK through the stroke and grounded IK at either end."""
import sys,json,bpy,math
from pathlib import Path
from mathutils import Vector as V,Matrix as M
sys.path.insert(0,str(Path(__file__).parent))
from strike_v2 import T,R,at,pt,s,rush,hold,P,two,rig,scene,src,batch,author,mesh

def rotate_at(bone,base,q):
    return T(base@pt[bone])@q.to_matrix().to_4x4()@T(-pt[bone])

def chained(D,side,shoulder,forearm,palm,amount,brace,clearance):
    a,b,c,d=('Shoulder_'+side,'Elbow_'+side,'Forewing_'+side,'Wrist_'+side)
    sign=1 if side=='L' else -1
    planted={}
    # Only solve support poses while weight is actually on that limb.
    if amount<1.:
        two(planted,[a,b,d],D['Chest'],M.Identity(4),(sign*6,2,brace))
    def mix(k,target):
        q=target.to_quaternion()
        return planted[k].to_quaternion().slerp(q,amount) if amount<1. else q
    D[a]=rotate_at(a,D['Chest'],mix(a,D['Chest']@shoulder))
    D[b]=rotate_at(b,D[a],mix(b,D['Chest']@forearm))
    # Forewing follows the ulna. Feather only the twist about its own long axis.
    D[c]=D[b]
    D[d]=rotate_at(d,D[c],mix(d,D['Chest']@palm))
    # Shape the low pass at the elbow, about a fixed length. Transport the
    # forearm orientation as a unit so the folded web never rolls inside out.
    start=D[a]@pt[b]
    v=D[b]@pt[d]-start
    floor=pt[d].z+amount*clearance
    gap=floor-start.z-v.z
    softness=19.*amount
    if gap>0. or (softness>.001 and gap>-softness):
        correction=gap if gap>=softness else (gap+softness)**2/(4.*softness)
        dz=min(v.z+correction,v.length*.94)
        flat=V((v.x,v.y,0.)).normalized()*math.sqrt(max(.01,v.length_squared-dz*dz))
        q=v.rotation_difference(flat+V((0,0,dz)))
        D[b]=T(start)@q.to_matrix().to_4x4()@T(-start)@D[b]
        D[c]=D[b]
        D[d]=rotate_at(d,D[b],q.slerp(M.Identity(3).to_quaternion(),.68)@D[d].to_quaternion())

def ears(f,sign,j):
    t=f-j*.82-sign*.55
    return (-3*hold(t,11,26,31,45)+4*hold(t,38,48,49,60),
            sign*(5*hold(t,4,16,17,36)+6*hold(t,34,46,48,69)))

def flap(tag,f):
    D={}
    load=hold(f,0,11,13,27)
    rise=hold(f,10,29,30,47)
    push=P(f,26,45,2.3,49,80)
    snap=P(f,32,48,2.8,50,66)
    recoil=hold(f,46,55,57,71)
    land=hold(f,65,78,80,98)
    sway=6*load-11*rise+10*push-7*recoil+2*land
    y=-21*load-26*rise+63*push+8*snap-8*recoil-5*land
    z=-34*load+14*rise-42*push-10*snap+7*recoil-10*land
    pitch=6*load-11*rise+9*push+4*snap-4*recoil+2*land
    roll=3*load-4*rise+5*snap-3*recoil
    yaw=3*load-5*rise+4*push-5*recoil
    D['Pelvis']=T((sway,-y,z))@at('Pelvis',R(.14*pitch,.24*roll,.24*yaw))
    for k,p,w in [('Spine01','Pelvis',.24),('Spine02','Spine01',.32),('Chest','Spine02',.44)]:
        D[k]=D[p]@at(k,R(w*pitch,w*roll,w*yaw))
    tilt=6*load+2*rise+7*snap-9*recoil+3*land
    glance=-4*load+6*rise-4*push+3*recoil
    for k,p,w in [('Neck01','Chest',.29),('Neck02','Neck01',.34),('Head','Neck02',.37)]:
        D[k]=D[p]@at(k,R(tilt*w,-.68*roll*w,glance*w))
    D['Jaw']=D['Head']@at('Jaw',R(-12-6*load+20*hold(f,18,39,43,57)-5*recoil))
    for side,sign in [('L',1),('R',-1)]:
        # The heavy mineral side trails by 1.4 frames. Lead with the
        # humerus and let the digits finish their roll after the forearm.
        t=f-sign*.7
        take=hold(t,8,22,60,80)
        back=hold(t,8,28,29,45)
        open_=hold(t,10,32,33,49)
        lead=P(t,26,45,2.65,49,73)
        sweep=P(t,31,49,2.7,52,75)
        curl=P(t,34,51,2.8,53,75)
        fan=math.sin(math.pi*rush(t,30,48,2.25))**2
        pull=hold(t,49,60,61,76)
        shoulder=R(-8*back+5*lead,sign*(-26*back-7*fan-13*lead-6*pull),
                   sign*(24*back-38*lead+10*pull))
        lower=R(-48*open_-31*sweep-8*pull,sign*(-8*open_-9*fan+6*sweep),
                sign*(61*open_-19*sweep+15*pull))
        palm=lower@R(12*open_-8*curl+4*pull,sign*(9*open_-8*curl),sign*(-12*open_+9*curl))
        chained(D,side,shoulder,lower,palm,take,14*load+17*land,49+53*fan+18*lead-8*pull)
        for i in range(1,5):
            k='WingClaw%d_1_'%i+side
            D[k]=D['Wrist_'+side]@at(k,R(7*open_-11*curl,sign*3*open_,sign*(i-2.5)*(4*open_-6*curl)))
        foot='Foot_'+side
        toe=V((0,104.57,0))
        ankle=T(toe)@R(.9*push)@T(-toe)
        two(D,['Hip_'+side,'Knee_'+side,'Hock_'+side],D['Pelvis'],ankle@at(foot,R(17*push)),(0,-4,0))
        D[foot]=ankle
    return D,V((pitch+tilt,roll,yaw+glance))

def fall(tag,f):
    # Used only without a live soft simulation slot. Knees fold first, the
    # heavier left side gives way, the sternum lands, and the head follows.
    D={}
    knees=s(f,1,29)
    impact=rush(f,4,41,1.85)
    unload=s(f,4,32)
    flank=s(f,11,45)
    settle=s(f,41,76)
    nod=s(f,17,49)
    # Let the breastbone take the load as the neck continues to settle.
    z=-37*knees-43*impact+1.4*settle
    pitch=5*knees+13*impact+2*settle
    yaw=5*unload+7*flank
    roll=7*flank+4*settle
    D['Pelvis']=T((18*flank,-14*impact,z))@at('Pelvis',R(.22*pitch,.38*roll,.29*yaw))
    for k,p,w in [('Spine01','Pelvis',.24),('Spine02','Spine01',.32),('Chest','Spine02',.44)]:
        D[k]=D[p]@at(k,R(w*pitch,.62*w*roll,.71*w*yaw))
    tilt=12*nod-5*settle
    for k,p,w in [('Neck01','Chest',.31),('Neck02','Neck01',.34),('Head','Neck02',.35)]:
        D[k]=D[p]@at(k,R(tilt*w,17*flank*w,15*nod*w))
    D['Jaw']=D['Head']@at('Jaw',R(-12+7*knees-9*nod))
    for side,sign in [('L',1),('R',-1)]:
        t=f+2*sign
        drop=s(t,5,42)
        out=74*drop+18*settle
        wrist='Wrist_'+side
        hand=T((sign*out,35*drop-13*settle,0))@at(wrist,R(0,0,sign*8*drop))
        two(D,['Shoulder_'+side,'Elbow_'+side,wrist],D['Chest'],hand,
            (sign*(5+21*drop),12*drop,75*drop))
        D['Forewing_'+side]=D['Elbow_'+side]
        foot='Foot_'+side
        boot=T((sign*52*knees,48*flank,0))@at(foot,R(0,0,sign*21*flank))
        two(D,['Hip_'+side,'Knee_'+side,'Hock_'+side],D['Pelvis'],boot,(sign*38*flank,-12,0))
        D[foot]=D['Hock_'+side]
    return D,V((pitch+tilt,roll,yaw+15*nod))

def limp(f,sign,j):
    v=s(f-j*1.4,17,56)
    return (11*v,sign*(10 if sign==1 else 8)*v)

if __name__=='__main__':
    specs={'WingVolley':dict(total=100,contact=44,lock=32,flight=30),'Death':dict(total=96,contact=41)}
    for tag,fn,response in [('WingVolley',flap,ears),('Death',fall,limp)]:
        name,_=author(tag,specs[tag],fn,'V2',response)
        specs[tag]['asset']=name
    # Bake a support envelope for the non-simulation fallback. Use the mesh
    # underside for each frame instead of a constant offset based on the capsule.
    from measure_strikes import geometry
    rig.animation_data.action=bpy.data.actions[specs['Death']['asset']]
    support=[]
    for f in range(specs['Death']['total']+1):
        scene.frame_set(f)
        posed=geometry(mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        support.append(round(float(posed[:,2].min()),2))
        if f in [40,64,96]:
            k=int(posed[:,2].argmin())
            print('CHOIR_WING support',f,posed[k],[(mesh.vertex_groups[g.group].name,round(g.weight,2)) for g in mesh.data.vertices[k].groups],flush=True)
    print('CHOIR_WING fallback supports',support[::8],flush=True)
    specs['Death']['floor']=support
    rig.animation_data.action=bpy.data.actions[specs['WingVolley']['asset']]
    scene.frame_set(0)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(src/'Blender'/'Choir_WingFall_V2.blend'))
    (batch/'actions.json').write_text(json.dumps(specs,indent=2),encoding='utf8')
    print('CHOIR_WING_FALL_SAVED',flush=True)
