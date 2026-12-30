"""Fitting pass for the four supplied studio takes. No changes to the source rig.

MCA rotations drive the pose; the separate predicted position stream supplies
the missing reaches. Silhouette and explicit contact constraints restore body
translation and floor support, which this release omits in BVH.
"""
import sys,json
from pathlib import Path
import numpy as np
import cv2
from scipy.ndimage import gaussian_filter1d as gauss, median_filter
from scipy.spatial.transform import Rotation
from take_io import read,correct_heading,load_bear,resample,angles,rot,axis_rot,PAWS,ROOT,TAKES,vec,re
from prepare_gaits import norm,align
from studio import geometry


def s(x):
    x=np.clip(x,0,1)
    return x*x*(3-2*x)


def ramp(t,a,b):
    return s((t-a)/(b-a))


def bell(t,peak,width):
    return np.exp(-.5*((t-peak)/width)**2)


def mix(a,b,w):
    w=np.asarray(w)
    return a+(b-a)*w.reshape(w.shape+(1,)*(a.ndim-w.ndim))


def blend(a,b,w):
    a,b=np.broadcast_arrays(a,b)
    k=np.asarray(w)
    v=angles(b[...,:3,:3]@a[...,:3,:3].swapaxes(-1,-2))
    r=mix(a,b,k)
    r[...,:3,:3]=rot(v*k.reshape(k.shape+(1,)*(v.ndim-k.ndim)))@a[...,:3,:3]
    return r


def axes(m):
    # yaw, pitch, roll
    return np.degrees(np.stack([np.arctan2(m[:,0,2],m[:,2,2]),-np.arcsin(m[:,1,2].clip(-1,1)),
                                np.arctan2(m[:,1,0],m[:,1,1])],axis=1))


def ypr(y,p,r):
    return axis_rot(1,y)@axis_rot(0,p)@axis_rot(2,r)


def silhouette(path):
    cap=cv2.VideoCapture(str(path))
    trace=[]
    while True:
        ok,im=cap.read()
        if not ok:break
        f=im.astype(np.int16)
        mask=((f[:,:,2]-f[:,:,0]>18)&(f[:,:,2]>38)).astype('uint8')
        _,labels,stats,_=cv2.connectedComponentsWithStats(mask)
        group=1+stats[1:,4].argmax()
        y,x=np.where(labels==group)
        nose=np.median(y[x>np.quantile(x,.97)])
        trace.append([y.min(),np.quantile(y,.01),np.median(y),np.quantile(y,.99),
                      x.min(),np.median(x),x.max(),nose])
    cap.release()
    return np.array(trace)


def motion_data(b,stage,stem):
    raw=stage/'raw'
    m,heading=correct_heading(b,read(raw,stem,b))
    count=2*len(m)-1
    t=np.arange(count)/60.
    m=resample(m,np.arange(len(m))/30.,t)
    header=(raw/(stem+'.bvh')).read_text().split('MOTION')[0]
    names=re.findall(r'(?:ROOT|JOINT)\s+(\S+)',header)
    ids=[names.index('Body' if k=='root' else k) for k in b.names]
    p=np.load(raw/(stem+'_pose_pred.npy'))[:,ids]
    p=p-p[:,40:41]
    yaw=np.degrees(np.arctan2(p[:18,30,0].mean(),p[:18,30,2].mean()))
    p=(p@axis_rot(1,-yaw).T)*(1.69/np.linalg.norm(p[:18,30],axis=1).mean())
    p=gauss(median_filter(p,(3,1,1)),1.1,axis=0)
    joint=np.empty((count,41,3))
    joint[::2]=p
    joint[1::2]=(p[:-1]+p[1:])*.5
    joint-=np.median(joint[:36],axis=0)
    cache=stage/(stem+'_tracks.npy')
    if not cache.exists():
        np.save(cache,silhouette(stage/'inputs'/(stem+'.mp4')))
    f=np.load(cache)
    screen=gauss(np.array([np.interp(t,np.arange(len(f))/24.,c) for c in f.T]).T,2,axis=0)
    screen-=np.median(screen[:34],axis=0)
    return m,t,joint,screen,heading


def solve_leg(b,world,index,target,foot,pole_roll):
    a,k,c,d,e=PAWS[index]
    rest=b.bind[:,:3,3]
    upper,lower=rest[k]-rest[a],rest[c]-rest[k]
    l1,l2=map(np.linalg.norm,(upper,lower))
    start=world[:,a,:3,3].copy()
    axis=vec(target-start)
    reach=norm(target-start)
    # Soften compression and extension; the fitted girdle follows excess reach.
    hi=(l1+l2)*.993
    lo=(l1+l2)*.456
    length=hi-.014*np.logaddexp(0,(hi-reach)/.014)
    length=lo+.022*np.logaddexp(0,(length-lo)/.022)
    flex=np.arccos(((length**2-l1**2-l2**2)/(2*l1*l2)).clip(-1,1))
    length=np.sqrt(l1*l1+l2*l2+2*l1*l2*np.cos(gauss(flex,1.25,axis=0)))
    start=target-axis*length
    fore=index<2
    side=1 if index%2==0 else -1
    pole=axis_rot(2,pole_roll)@np.array([(.19 if fore else -.095)*side,0,-1 if fore else 1])
    normal=vec(pole-(pole*axis).sum(-1,keepdims=True)*axis)
    along=(length*length+l1*l1-l2*l2)/(2*length)
    joint=start+along*axis+np.sqrt(np.maximum(0,l1*l1-along*along))*normal
    for j,point,init,link in ((a,start,upper,joint-start),(k,joint,lower,target-joint)):
        world[:,j,:3,:3]=align(np.broadcast_to(init,link.shape),link)
        world[:,j,:3,3]=point
    for j in (c,d,e):
        world[:,j,:3,:3]=foot
        world[:,j,:3,3]=target+foot@(rest[j]-rest[c])


class Surface:
    def __init__(self,b,path):
        geo=geometry(b,path)
        p=geo['POSITION']
        indices=np.unique(p,axis=0,return_index=True)[1]
        self.p=p[indices].astype(float)
        self.w=geo['WEIGHTS_0'][indices]
        self.j=geo['JOINTS_0'][indices]
        self.b=b
        self.parts=[]
        for k in range(4):
            sel=(self.p[:,1]<.083)&(self.p[:,0]*(1 if k%2==0 else -1)>.1)&(self.p[:,2]*(1 if k<2 else -1)>.1)
            self.parts.append(self.p[sel]-b.bind[PAWS[k][2],:3,3])

    def bottom(self,world,mask):
        # Evaluate the actual R3 linear blend skin in small strides to keep the
        # 3080 Ti available for inference/rendering. Evaluate Y only.
        mat=(world@self.b.ib)[:,:,1,:]
        mat=np.concatenate([mat,np.tile([[[0,1,0,0]]],(len(world),1,1))],axis=1)
        vertices=np.column_stack([self.p[mask],np.ones(mask.sum())])
        w=self.w[mask]
        j=self.j[mask]
        result=[]
        for start in range(0,len(world),24):
            m=mat[start:start+24]
            y=np.zeros((len(m),len(vertices)))
            for k in range(4):
                y+=np.einsum('ijk,jk,j->ij',m[:,j[:,k]],vertices,w[:,k])
            result.extend(y.min(1))
        return np.array(result)


def window(t,a,b,fade=.16):
    return ramp(t,a,a+fade)*ramp(t,b,b-fade)


def pose_takes(b,base,stage,stem,surface):
    m,t,pos,screen,heading=motion_data(b,stage,stem)
    n=len(m)
    idle=base[0]
    standing=b.global_pose(idle[None])[0]
    fall=stem=='Fall'
    death=stem=='Death'
    hit=stem=='Hit'
    stun=stem=='Stun'
    # Remove a single camera yaw and neutral-pose bias for each captured take.
    # Keep relative spine and head turns, including their timing.
    sm=gauss(angles(m[:,:,:3,:3]),1.08 if hit else 1.65,axis=0)
    sm-=np.mean(sm[:26],axis=0,keepdims=True)
    local=np.tile(idle,(n,1,1,1))
    for i in range(20,41):
        local[:,i,:3,:3]=rot(sm[:,i])@idle[i,:3,:3]
    src=b.global_pose(m)
    raw=axes(src[:,39,:3,:3])
    raw=gauss(raw,1.55,axis=0)
    raw-=raw[:26].mean(0)
    yaw,pitch,roll=raw.T
    drop=gauss((.58*screen[:,1]+.42*screen[:,2]),1.5)
    root=local[:,ROOT,:3,3]
    reach=screen[:,5]/245.
    head=screen[:,7]/247.
    # The three clips are separate responses in order of the impacts on screen.
    if hit:
        pulse=bell(t,1.43,.168)+.61*bell(t,3.62,.152)+1.30*bell(t,5.52,.208)
        root[:,1]-=.00098*drop.clip(-16,49)+.048*pulse
        root[:,0]-=.07*pulse
        root[:,2]+=reach*.55-.043*pulse
        yaw=yaw*.55+pos[:,26,0]*11.
        pitch=pitch*.65+3.8*pulse
        roll=roll+5.5*pulse
    if stun:
        bend=ramp(t,1.01,1.58)*ramp(t,6.88,6.08)
        sway=gauss(pos[:,26,0],3,axis=0)
        sway-=.115*bend
        root[:,1]-=.00224*drop.clip(0,32)
        root[:,0]+=.19*sway
        root[:,2]+=reach*.52
        yaw=yaw*.40+sway*12
        pitch=pitch+.68*head*10.
        roll=roll-10*sway
    bed=np.zeros(n)
    angle=np.zeros(n)
    if fall or death:
        # The motion network detected the lean but under-rotated onto the side.
        # Recover the fall arc from the observed roll AND the measured silhouette.
        tilt=s((-roll-5.)/47.)
        low=s((drop-23.)/(95. if fall else 86.))
        if fall:
            side=ramp(t,1.53,2.56)*ramp(t,5.22,4.19)
            squat=ramp(t,.99,2.35)*ramp(t,6.02,4.07)
            bed=gauss((.53*low+.47*squat),1.6)
            angle=(.38*tilt+.62*side)*ramp(t,5.15,4.55)
            angle=mix(angle,np.ones(n),window(t,2.26,4.51,.43))
            pitch=.38*pitch+4.6*bell(t,1.63,.34)-12.3*bell(t,5.07,.46)
            yaw=yaw*(.33+.23*(1-side))
            root[:,2]+=.66*reach-.145*bell(t,5.13,.54)
        else:
            side=ramp(t,3.53,4.78)
            bed=.58*low+.42*ramp(t,2.24,4.24)
            angle=.37*tilt+.63*side
            angle=mix(angle,np.ones(n),ramp(t,4.3,4.94))
            pitch=.25*pitch+4.1*bell(t,3.44,.46)+1.6*side
            yaw=yaw*(.36-.18*side)
            root[:,2]+=.52*reach
        angle=angle.clip(0,1)
        # Level the hip and shoulder rather than balancing the entire flank
        # on the extended elbow. Keep the sternum turned toward the floor.
        prone=s((angle-.30)/.67)
        pitch=mix(pitch,np.full(n,-3.7 if fall else -4.35),prone)
        roll=-angle*(75 if fall else 77)+roll*.044
        root[:,0]+=.27*angle+.12*bed
        root[:,1]-=(.54*bed+.138*angle)
    # Aim the captured hip frame without compounding the library reference's yaw.
    desired=ypr(yaw,pitch,roll)
    local[:,ROOT,:3,:3]=desired@local[:,39,:3,:3].swapaxes(-1,-2)
    # Axial tracking. Compensate right/left ambiguity by also using the positional
    # prediction and how much the visible muzzle foreshortens on the fixed camera.
    if hit or stun:
        fx=.46*pos[:,26,0]+screen[:,6]*.0028
        local[:,33,:3,:3]=axis_rot(1,fx*12.)@local[:,33,:3,:3]
        local[:,31,:3,:3]=axis_rot(1,fx*30.)@local[:,31,:3,:3]
        amp=1. if hit else .84
        local[:,31,:3,:3]=axis_rot(0,head*amp*11)@local[:,31,:3,:3]
        if stun:
            shake=gauss(np.gradient(screen[:,6]),1)*window(t,5.73,7.55,.23)
            local[:,30,:3,:3]=axis_rot(1,(shake*1.75).clip(-14,14))@local[:,30,:3,:3]
    if fall or death:
        # Rotate the neck about its base in world space while the spine rolls.
        # The pose branch retains the head lift on recovery much better than the
        # rotation branch; follow that cue rather than keeping the muzzle buried.
        w=b.global_pose(local)
        torso=(surface.p[:,1]>.57)&(surface.p[:,2]<.59)
        min_y=surface.bottom(w,torso)
        press=ramp(angle,.66,.98)
        lift=mix(np.maximum(0,-min_y),-min_y,press)
        root[:,1]+=gauss(lift,1.65)
        if fall:
            head_h=1.03-head*.94+.18*pos[:,26,1]-.095*bed
            head_h-=.055*bell(t,2.66,.32)
            head_h+=.15*bell(t,4.72,.32)
        else:
            head_h=1.05-head*.86+.075*pos[:,26,1]-.097*bed
        head_h=gauss(head_h,2.7)
        for _ in range(3):
            w=b.global_pose(local)
            direction=w[:,26,:3,3]-w[:,32,:3,3]
            d=np.arctan2(direction[:,1],direction[:,2])
            wanted=np.arcsin(((head_h-w[:,32,1,3])/np.maximum(.1,norm(direction).ravel())).clip(-.86,.83))
            gain=.57
            change=gauss(np.degrees(d-wanted)*gain,1.8).clip(-32,32)
            parent=w[:,33,:3,:3]
            local[:,32,:3,:3]=parent.swapaxes(1,2)@axis_rot(0,change)@parent@local[:,32,:3,:3]
        w=b.global_pose(local)
        floor=surface.bottom(w,surface.p[:,2]>.778)
        sink=(ramp(t,4.05,4.89) if death else np.zeros(n))
        adjust=mix(np.maximum(.008-floor,0),.002-floor,sink)
        parent=w[:,33,:3,:3]
        local[:,32,:3,:3]=parent.swapaxes(1,2)@axis_rot(0,-gauss(adjust,2)*76.)@parent@local[:,32,:3,:3]

    world=b.global_pose(local)
    for i,(a,k,c,d,e) in enumerate(PAWS):
        front=i<2
        side=1 if i%2==0 else -1
        # R3's own planted pose, with measured lifts from both MCA estimates.
        p=np.tile(standing[c,:3,3],(n,1))
        turn=np.zeros(n)
        footroll=np.zeros(n)
        wrist_delta=src[:,c,:3,3]-src[:18,c,:3,3].mean(0)
        vpred=.70*pos[:,c]+.30*wrist_delta
        if hit or stun:
            if hit:
                free=window(t,1.11,2.05,.23)+window(t,3.19,4.11,.20)+window(t,5.13,6.56,.22)
                weight=free*np.clip((vpred[:,1]-.04)*9,0,1)
                p[:,1]+=free*np.maximum(0,vpred[:,1]-.03)
                p[:,2]+=weight*vpred[:,2].clip(-.11,.18)
                p[:,0]+=weight*vpred[:,0].clip(-.065,.065)
                turn=weight*14
                if i==0:
                    # A second shorter correcting step, as the paw briefly leaves the ground.
                    recoil=bell(t,5.53,.117)
                    p[:,1]+=.085*recoil
                    p[:,2]+=.078*recoil
                    turn+=8*recoil
            if stun:
                p[:,0]+=.13*vpred[:,0]*ramp(t,1.1,1.65)*ramp(t,7.28,6.62)
        else:
            # Solve in the rolling frame. Contacts transition from pads to the
            # lower flank, then forefeet press down before the hindquarters rise.
            if fall:
                # Tuck the hidden hind paw underneath before the hips rise.
                off,finish=[(4.17,4.92),(4.35,5.24),(4.18,5.02),(4.72,5.84)][i]
                loaded=ramp(t,1.26,2.5)*ramp(t,finish,off)
                forward=bell(t,1.94,.39)*(.28 if front else -.09)
                press=bell(t,5.05,.36)
                forward+=press*(.11 if front else -.045)
            else:
                loaded=ramp(t,3.04,4.38)
                forward=bell(t,3.7,.44)*(.18 if front else -.05)
            p[:,2]+=forward
            if fall:
                p[:,1]+=(.13 if front else .03)*np.maximum(0,bell(t,1.45,.125)+bell(t,5.93 if i==1 else 6.25,.135))
            # Retain the camera-side reach of each digit. The occluded far legs
            # cannot inherit the same translation as the upper pair.
            body=world[:,a,:3,3]
            offsets=np.array([[-.590,-.068,.26],[-.360,-.56,-.085],
                              [-.563,-.085,.193],[-.294,-.556,-.318]])
            rel=offsets[i]
            folded=body+rel
            folded[:,2]+=np.clip(vpred[:,2],-.4,.42)*.31
            folded[:,0]+=np.clip(vpred[:,0]+.22,-.30,.3)*.21
            folded[:,1]+=.14*(vpred[:,1]-.52)
            # Front arm nearest the viewer rolls over the forearm on the floor.
            if i==1:
                folded[:,2]+=.05*angle
                folded[:,1]-=.04*angle
            folded[:,1]=mix(folded[:,1],np.full(n,.115),prone)
            p=mix(p,folded,loaded)
            if fall:
                brace=window(t,4.30,5.78,.29)
                p[:,1]=mix(p[:,1],np.full(n,.11),brace)
                if not front:
                    p[:,2]+=(.12 if i==2 else .14)*brace
            footroll=-(78 if side>0 else 24)*loaded
            turn=(4 if front else 7)*loaded
            if fall:
                turn+=11*bell(t,1.46,.155)*(1 if front else 0)
        foot=axis_rot(2,footroll)@axis_rot(0,turn)
        lowest=-(foot[:,1,:]@surface.parts[i].T).min(1)
        p[:,1]=np.maximum(p[:,1],lowest-.0005)
        p=gauss(p,1.2,axis=0)
        solve_leg(b,world,i,p,foot,roll)
    for j in range(ROOT):
        local[:,j]=np.linalg.inv(world[:,b.parent[j]])@world[:,j]

    # The load can lie on elbows or knees. Recalculate support from the skin,
    # never make a paw the only body ground reference in a lateral pose.
    if fall or death:
        floor=surface.bottom(world,np.ones(len(surface.p),dtype=bool))
        local[:,ROOT,1,3]+=gauss(-floor-.002,1.45)
        # Let the cheek and muzzle settle after the shoulders. Retain the
        # lifted head during recovery and a completely still final death pose.
        relax=ramp(t,3.96,4.87) if death else window(t,2.15,4.42,.34)
        for joint in (30,32,32,32):
            w=b.global_pose(local)
            mask=surface.p[:,2]>(1.03 if joint==30 else .795)
            lowest=surface.bottom(w,mask)
            target_height=.002 if death else .056
            adj=gauss(lowest-target_height,2.1)*(120 if joint==32 else 88)
            adj=adj.clip(-6,18)*relax
            parent=w[:,b.parent[joint],:3,:3]
            local[:,joint,:3,:3]=parent.swapaxes(1,2)@axis_rot(0,adj)@parent@local[:,joint,:3,:3]
    return local,heading


def close_loop(x,blend_frames):
    x=x.copy()
    n=len(x)
    seam=blend(x[0],x[-1],.5)
    k=min(blend_frames,(n-1)//2)
    w=s(np.linspace(1,0,k+1))
    x[:k+1]=blend(x[:k+1],seam,w)
    x[-k-1:]=blend(x[-k-1:],seam,w[::-1])
    return x


def cut(take,a,b):
    return take[round(a*60):round(b*60)+1].copy()


def trim_to_idle(seq,pose,lead,tail):
    t=np.arange(len(seq))
    if lead:
        seq=blend(seq,pose,1-s(t/lead))
    if tail:
        seq=blend(seq,pose,1-s(t[::-1]/tail))
    return seq


def build(source,r3,stage,target):
    target.mkdir(exist_ok=True,parents=True)
    bear=load_bear(source)
    surface=Surface(bear,r3/'Exports/GrizzlyBear_R3.glb')
    base=np.load(r3/'Rig/BearMotion.npz')['idle']
    library={}
    desc={}
    for name in TAKES:
        seq,heading=pose_takes(bear,base,stage,name,surface)
        segments={}
        if name in ('Fall','Stun'):
            if name=='Fall':
                roles=['Knockdown','KnockdownIdle','GetUp']
                times=[.9,2.8,4.,6.9]
                fade=10
            else:
                roles=['StunEnter','StunLoop','StunExit']
                times=[.9,2.,5.8,7.6]
                fade=22
            loop=close_loop(cut(seq,*times[1:3]),fade)
            start=trim_to_idle(cut(seq,*times[:2]),base[0],9,0)
            end=trim_to_idle(cut(seq,*times[2:]),base[0],0,15)
            start[-fade:]=blend(start[-fade:],loop[0],s(np.linspace(0,1,fade)))
            end[:fade]=blend(end[:fade],loop[-1],s(np.linspace(1,0,fade)))
            for k,(role,clip) in enumerate(zip(roles,(start,loop,end))):
                segments[role]=(clip,times[k:k+2])
        if name=='Hit':
            for role,x,y in [('HitMedium',31/30,77/30),('HitLight',94/30,137/30),('HitHeavy',152/30,218/30)]:
                segments[role]=(trim_to_idle(cut(seq,x,y),base[0],7,13),[x,y])
        if name=='Death':
            death=trim_to_idle(cut(seq,1.,5.8),base[0],9,0)
            end=death[-37].copy()
            death[-60:]=blend(death[-60:],end,s(np.arange(60)/23.))
            segments['Death']=(death,[1.,5.8])
        for role,(clip,span) in segments.items():
            library[role]=clip
            desc[role]={'take':name,'source_s':span,'heading_removed':heading,
                        'intervals':len(clip)-1,'seconds':(len(clip)-1)/60.}
        print(name,[(k,len(c[0])) for k,c in segments.items()],flush=True)
    np.savez_compressed(target/'Reactions.npz',**library)
    (target/'clips.json').write_text(json.dumps(desc,indent=2),encoding='utf8')

if __name__=='__main__':
    build(*(Path(x) for x in sys.argv[1:5]))
