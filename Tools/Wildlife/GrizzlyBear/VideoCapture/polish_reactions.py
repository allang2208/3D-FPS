"""Grizzly R5, a non-destructive polish of the saved R4 motion capture.

Metres in bind space: Y is up, Z is forward. All contact times are in 60 Hz
frames. The gameplay root stays fixed. Corrections are applied to Body or to
the appropriate chain, never to the mesh object or the world actor.
"""
from pathlib import Path
import sys, json
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from scipy.sparse import csr_matrix

from take_io import PAWS, ROOT, angles, rot, axis_rot, load_bear, resample
from fit_takes import blend, mix, axes, Surface, solve_leg

FPS=60
BED_FRAMES=144
MOVE=('idle','walk','run')
FALL=('Knockdown','KnockdownIdle','GetUp')
DAZE=('StunEnter','StunLoop','StunExit')
HITS=('HitLight','HitMedium','HitHeavy')


def ease(x):
    x=np.clip(x,0.,1.)
    return x**3*(10.+x*(6.*x-15.))


def fade(t,a,b):
    return ease((t-a)/(b-a))


def arc(t,a,b):
    x=np.clip((t-a)/(b-a),0.,1.)
    return (4*x*(1-x))**3


def between(t,a,b,c,d):
    return fade(t,a,b)*fade(t,d,c)


def gaussian(x,r):
    return gaussian_filter1d(x,r,axis=0,mode='nearest')


def curve(t,*pairs):
    x,y=zip(*pairs)
    return PchipInterpolator(x,y,axis=0)(t.clip(x[0],x[-1]))


def smooth_motion(p,width):
    out=p.copy()
    out[:,:,:3,:3]=rot(gaussian(angles(p[:,:,:3,:3]),width))
    out[:,:,:3,3]=gaussian(p[:,:,:3,3],width)
    return out


def trim(p,keys):
    t=np.arange(keys[-1][0]+1)
    return resample(p,np.arange(len(p)),curve(t,*keys))


def periodic_join(p,start,end,radius):
    # A single periodic neighbourhood is shared by the incoming tail,
    # repeating span and outgoing lead. It preserves the first derivative,
    # including the slight active motion of the neck at the transition.
    cycle=p[start:end].copy()
    n=end-start
    for i in (start,end):
        frames=np.arange(i-radius,i+radius+1)
        wt=fade(abs(frames-i),radius,1)
        p[frames]=blend(p[frames],cycle[(frames-start)%n],wt)
    p[end]=p[start]
    return p


class Support:
    """Map bone transforms directly to the Y coordinates of the actual LOD0 vertices."""
    def __init__(self,bear,glb):
        mesh=Surface(bear,glb)
        self.b=bear
        self.v=mesh.p
        l=len(self.v)
        xyz=np.c_[mesh.p,np.ones(l)]
        matrix_id=(mesh.j[:,:,None]*4+np.arange(4)).reshape(l,16)
        values=(mesh.w[:,:,None]*xyz[:,None,:]).reshape(l,16)
        self.map=csr_matrix((values.ravel(),matrix_id.ravel(),np.arange(l+1)*16),shape=(l,42*4))
        self.map.eliminate_zeros()
        x,h,z=self.v.T
        self.groups=[
            (z<-.475)&(h>.405), (z>=-.475)&(z<.595)&(h>.405),
            (z>=.595)&(h>.405), h<=.405]
        self.soles=mesh.parts
        self.idle=None

    def floors(self,w):
        y=(w@self.b.ib)[:,:,1,:]
        y=np.concatenate([y,np.tile([[[0.,1.,0.,0.]]],(len(w),1,1))],axis=1).reshape(len(w),-1)
        rows=[]
        for off in range(0,len(w),32):
            v=self.map @ y[off:off+32].T
            rows.append(np.column_stack([np.min(v[g],axis=0) for g in self.groups]))
        return np.vstack(rows)

    def pad_heights(self,idx,orient):
        return -(orient[:,1,:]@self.soles[idx].T).min(axis=1)-.00065


def unite(seq):
    return np.concatenate([x[:-1] for x in seq[:-1]]+[seq[-1]])


def separate(seq,labels,ab):
    a,b=ab
    return dict(zip(labels,(seq[:a+1],seq[a:b+1],seq[b:])))


class R5:
    def __init__(self,source,r3,r4):
        self.b=load_bear(source)
        self.data=np.load(r4/'Rig/BearMotion.npz')
        self.mesh=Support(self.b,r3/'Exports/GrizzlyBear_R3.glb')
        self.idle=self.data['idle']
        self.stand=self.b.global_pose(self.idle[:1])[0]
        self.raw={key:self.data[key] for key in (*FALL,*DAZE,*HITS,'Death')}
        self.lengths={k:len(x)-1 for k,x in self.raw.items()}
        self.rest=self.raw['KnockdownIdle'][0]
        self.rest_w=self.b.global_pose(self.rest[None])[0]
        self.clips={}

    def remove_noise(self,p,fade_in,fade_out):
        t=np.arange(len(p))
        if fade_in:
            p=blend(p,self.idle[t%120],fade(t,fade_in,0))
        if fade_out:
            p=blend(p,self.idle[(t-t[-1])%120],fade(t,t[-1]-fade_out,t[-1]))
        return p

    def continuous_floor(self,p):
        # One last sub-frame height envelope after the local-space seam blends.
        # Keep the palm just inside the fur line. Never pull the entire body up
        # to match a paw that is intentionally in its swing phase.
        floors=self.mesh.floors(self.b.global_pose(p))
        gap=floors.min(axis=1)
        p[:,ROOT,1,3]+=-gap-.00065
        return p

    def solve(self,p,tracks,land=None,chin=None):
        """Alternate rib/pelvis placement against the mesh with independent pad IK."""
        anchors=[p[:,leg[0],:3,3].copy() for leg in PAWS]
        def plant():
            for leg,anchor in zip(PAWS,anchors):
                p[:,leg[0],:3,3]=anchor
            w=self.b.global_pose(p)
            roll=axes(w[:,39,:3,:3])[:,2]
            for i,(goal,orient) in enumerate(tracks):
                solve_leg(self.b,w,i,goal,orient,roll)
            for leg in PAWS:
                for j in leg:
                    p[:,j]=np.linalg.inv(w[:,self.b.parent[j]])@w[:,j]
            return w

        w=plant()
        if land is not None:
            # The wide forequarter and the narrower hip must both support the
            # animal while it is on its side. Estimate pitch about the pelvis
            # and height separately. Keep a soft impact window during rollover.
            for iteration in range(5):
                floors=self.mesh.floors(w)
                hip,shoulder,face,limb=floors.T
                delta=-.0010-np.column_stack((hip,shoulder))
                adjust=np.maximum(0,delta)+land[:,None]*np.minimum(0,delta)
                adjust=gaussian(adjust,1.7 if iteration<3 else .85)
                rise=adjust[:,0]
                raise_chest=adjust[:,1]-rise
                # The lever arm from the pelvic to thoracic support is about a metre.
                angle=-np.degrees(np.arctan2(raise_chest,1.035)).clip(-3.6,3.6)
                p[:,ROOT,1,3]+=.80*(rise.clip(-.044,.052)+.09*np.radians(angle))
                p[:,ROOT,:3,:3]=axis_rot(0,angle*.83)@p[:,ROOT,:3,:3]
                w=plant()
            if chin is not None:
                fraction,high=chin
                for k in range(4):
                    face=self.mesh.floors(w)[:,2]
                    command=np.maximum(0.,-.001-face)*(1.-fraction)+(high-face)*fraction
                    turn=(-gaussian(command,1.15)*86).clip(-7,7)
                    parent=w[:,33,:3,:3]
                    p[:,32,:3,:3]=parent.swapaxes(1,2)@axis_rot(0,turn)@parent@p[:,32,:3,:3]
                    w=self.b.global_pose(p)
        return p

    def planted(self,i,pad_x,pad_z,lift,roll,tilt,yaw=0.):
        turn=axis_rot(1,yaw)@axis_rot(2,roll)@axis_rot(0,tilt)
        heights=self.mesh.pad_heights(i,turn)+lift
        return np.column_stack((pad_x,heights,pad_z)),turn

    def standing_tracks(self,t,role):
        tracks=[]
        for i,(_,_,c,_,_) in enumerate(PAWS):
            x,_,z=self.stand[c,:3,3]
            zero=np.zeros_like(t,dtype=float)
            # Every free paw has an explicit lift, reach, return and plant.
            # No motion is inferred from background blobs in these spans.
            lift=reach=turn=out=zero
            if role=='HitMedium' and i==0:
                a=arc(t,5,39)
                lift=.155*a
                reach=.167*arc(t,5,42)
                turn=14*arc(t,4,26)-8*arc(t,21,41)
                out=.042*a
            if role=='HitHeavy':
                if i==0:
                    a=arc(t,5,32)
                    lift=.106*a
                    reach=.108*arc(t,5,33)
                    turn=10*arc(t,5,24)-4*arc(t,19,33)
                    out=.036*a
                if i==3:
                    a=arc(t,29,52)
                    lift=.056*a
                    reach=-.073*a
                    turn=8*a
            tracks.append(self.planted(i,x+out+zero,z+reach+zero,lift,zero,turn))
        return tracks

    def hits(self):
        for role,keys,recoil in (
            ('HitLight',[(0,0),(6,16),(17,33),(32,52),(47,74),(54,86)],.023),
            ('HitMedium',[(0,0),(6,10),(17,25),(33,43),(53,69),(70,92)],.044),
            ('HitHeavy',[(0,0),(6,11),(21,31),(43,59),(73,97),(98,132)],.066)):
            p=smooth_motion(trim(self.raw[role],keys),1.35)
            t=np.arange(len(p))
            peak=keys[2][0]
            charge=arc(t,0,2*peak-3)
            settle=arc(t,peak+4,len(p)-5)
            # Pelvis takes the impulse first; shoulder and muzzle follow.
            p[:,ROOT,2,3]+=recoil*(-charge+.23*settle)
            p[:,ROOT,1,3]-=recoil*.24*arc(t,5,2*peak+4)
            p[:,33,:3,:3]=axis_rot(2,-recoil*59*charge)@p[:,33,:3,:3]
            p[:,30,:3,:3]=axis_rot(1,(-charge+settle*.4)*recoil*71)@p[:,30,:3,:3]
            p=self.remove_noise(p,8,17)
            self.solve(p,self.standing_tracks(t,role))
            self.clips[role]=self.finish(p,6,11)

    def finish(self,p,lead=0,tail=0):
        p=self.remove_noise(p,lead,tail)
        p=self.continuous_floor(p)
        if lead:p[0]=self.idle[0]
        if tail:p[-1]=self.idle[0]
        return p

    def daze(self):
        a=self.lengths[DAZE[0]]
        end=a+self.lengths[DAZE[1]]
        p=smooth_motion(unite([self.raw[key] for key in DAZE]),2.)
        t=np.arange(len(p))
        loop=between(t,a-43,a-6,end+3,end+43)
        phase=(t-a)*2*np.pi/(end-a)
        shift=(np.sin(2*phase+.4)*.029+np.sin(phase-.35)*.013)*loop
        p[:,ROOT,0,3]+=shift
        p[:,ROOT,1,3]+=loop*(.009*np.cos(2*phase)-.014)
        p[:,33,:3,:3]=axis_rot(2,shift*78)@p[:,33,:3,:3]
        p[:,31,:3,:3]=axis_rot(1,loop*np.sin(2*phase-.42)*5.1)@p[:,31,:3,:3]
        # Recover the eyes before lifting the shoulders. One delayed head flick.
        flick=arc(t,end+18,end+42)-.79*arc(t,end+36,end+61)+.23*arc(t,end+55,end+77)
        p[:,30,:3,:3]=axis_rot(1,11.5*flick)@p[:,30,:3,:3]
        p=self.remove_noise(p,13,22)
        periodic_join(p,a,end,11)
        self.solve(p,self.standing_tracks(t,'stun'))
        p=self.finish(p,9,12)
        periodic_join(p,a,end,8)
        self.clips.update(separate(p,DAZE,(a,end)))

    def bed_tracks(self,t,mode,end=0):
        """World-space heel/wrist targets. Each diagonal supports the other while it folds."""
        # Bind-space z and lateral x in metres for the four laid-out paws.
        sleeping=np.array([[-.389,.800,-77,4],[-.241,.355,-14,2],
                           [-.414,-.426,-76,6],[-.237,-1.072,-13,3]])
        relaxed=np.array([[-.421,.750,-79,4],[-.290,.269,-17,1.5],
                          [-.419,-.474,-78,5],[-.253,-1.073,-17,3]])
        out=[]
        for i,(_,_,c,_,_) in enumerate(PAWS):
            x0,_,z0=self.stand[c,:3,3]
            home=np.array([x0,z0,0.,0.])
            if mode in ('hit_low','die_low'):
                progress=fade(t,8,52) if mode=='die_low' else t*0.
                path=mix(np.broadcast_to(sleeping[i],(len(t),4)),
                         np.broadcast_to(relaxed[i],(len(t),4)),progress)
                out.append(self.planted(i,path[:,0],path[:,1],0.,path[:,2],path[:,3]))
                continue

            death=mode=='death'
            # Arrival of the lead paw, failure of the other shoulder, then hip roll.
            # Motion while the body rolls is folding around a loaded edge, not a free step.
            lift_off,plant,roll_start,settled=(
                [(114,142,150,218),(132,156,170,231),(120,149,152,219),(129,155,167,222)]
                if death else
                [(16,40,53,96),(33,53,65,97),(30,53,49,94),(40,57,64,98)]
            )[i]
            reach=np.array((.138,.100,-.018,-.055) if death else (.203,.195,-.041,-.099))
            shift=np.array([(-.025,.016,-.037,-.015)[i],reach[i],0.,0.])
            brace=fade(t,lift_off,plant)
            lift=arc(t,lift_off,plant)*([.036,.012,0.,0.] if death else [.086,.043,.022,.0])[i]
            path=home[None,:]+brace[:,None]*shift
            path[:,3]+=(9,4,2,0)[i]*arc(t,lift_off,plant)
            rolled=fade(t,roll_start,settled)
            down=relaxed[i] if death else sleeping[i]
            path=mix(path,down,rolled)
            # Let the far limbs clear the sternum, but never release all four feet.
            lift+=arc(t,roll_start,settled)*(.029,0.,.047,0.)[i]
            if not death:
                u=t-end
                # The near paw braces first, the lower forelimb swings through next.
                # Rear feet are gathered only once there is support in front.
                sw,sw_end,step,swing=[(12,49,119,149),(7,33,94,122),
                                      (22,60,75,100),(44,82,80,106)][i]
                wide=home+np.array([[.021,.070,0,0],[-.017,.044,0,0],
                                    [0.,.039,0,0],[-.024,-.036,0,0]])[i]
                path=mix(path,wide,fade(u,sw,sw_end))
                lift+=arc(u,sw,sw_end)*(.057,0.,.034,.045)[i]
                path=mix(path,home,fade(u,step,swing))
                lift+=arc(u,step,swing)*(.068,.077,.029,.018)[i]
                path[:,3]+=arc(u,step,swing)*(8.,9.,4.,3.)[i]
            out.append(self.planted(i,path[:,0],path[:,1],lift,path[:,2],path[:,3]))
        return out

    def fall(self):
        a=self.lengths['Knockdown']
        end=a+BED_FRAMES
        bed=trim(self.raw['KnockdownIdle'],[(0,0),(BED_FRAMES,self.lengths['KnockdownIdle'])])
        p=unite((self.raw['Knockdown'],bed,self.raw['GetUp']))
        t=np.arange(len(p))
        p=smooth_motion(p,2.25)
        # Drive the captured roll smoothly through impact. Do not lift the pelvis
        # when the object that happens to be the lowest vertex changes.
        y=curve(t,(0,1.068),(13,1.060),(33,.973),(47,.855),(58,.786),
                (71,.664),(83,.584),(94,.548),(a,.548),(end,.548),
                (end+12,.545),(end+25,.555),(end+34,.601),(end+47,.666),
                (end+62,.709),(end+79,.867),(end+101,1.032),
                (end+116,1.061),(end+138,1.048),(end+154,1.072),(len(t)-1,1.068))
        p[:,ROOT,1,3]=y
        # Spinal compression, head lag, then a damped breath. Keep the planted
        # trunk fixed through the downed loop so GetUp can start at any phase.
        support=between(t,80,104,end+7,end+38)
        alive=between(t,a-18,a+2,end+3,end+25)
        p[:,ROOT,0,3]=gaussian(p[:,ROOT,0,3],3.3)
        p[:,ROOT,2,3]=gaussian(p[:,ROOT,2,3],3.5)
        p[:,ROOT,:3,3]=mix(p[:,ROOT,:3,3],self.rest[ROOT,:3,3],alive*.97)
        phase=2*np.pi*(t-a)/BED_FRAMES
        breath=np.sin(phase)*alive
        p[:,31,:3,:3]=axis_rot(1,1.8*breath)@p[:,31,:3,:3]
        p[:,30,:3,:3]=axis_rot(0,1.3*np.sin(phase-.76)*alive+3.6*arc(t,74,104))@p[:,30,:3,:3]
        # A smoother lift leads through the muzzle into the supporting shoulders.
        head=gaussian(angles(p[:,[32,31,30],:3,:3]),4.2)
        p[:,[32,31,30],:3,:3]=rot(head)
        p[:,33,:3,:3]=axis_rot(0,1.15*breath)@p[:,33,:3,:3]
        p=self.remove_noise(p,14,23)
        periodic_join(p,a,end,13)
        free=between(t,84,105,end+3,end+23)
        chin=.032+.011*np.sin(phase-.39)
        self.solve(p,self.bed_tracks(t,'fall',end),support,(free,chin))
        p=self.finish(p,9,15)
        periodic_join(p,a,end,8)
        self.clips.update(separate(p,FALL,(a,end)))

    def death(self):
        p=smooth_motion(self.raw['Death'],2.85)
        t=np.arange(len(p))
        p[:,ROOT,1,3]=curve(t,(0,1.068),(34,1.073),(66,1.056),(99,1.011),
                             (122,.944),(143,.826),(158,.777),(175,.739),(189,.67),
                             (210,.565),(218,.546),(230,.555),(248,.553))
        p[:,ROOT,2,3]=gaussian(p[:,ROOT,2,3],4.2)
        # Shoulder buckles before hip. The heavier muzzle and tail settle last.
        p[:,33,:3,:3]=axis_rot(0,3.3*arc(t,99,157))@p[:,33,:3,:3]
        p[:,38,:3,:3]=axis_rot(1,5.6*arc(t,172,237))@p[:,38,:3,:3]
        p=self.remove_noise(p,19,0)
        self.solve(p,self.bed_tracks(t,'death'),fade(t,188,221),(fade(t,186,218),.001))
        p=blend(p,p[252],fade(t,227,252))
        p=self.finish(p,11,0)
        p[252:]=p[252]
        self.clips['Death']=p

    def interrupts(self):
        down=self.clips['KnockdownIdle']
        # A grounded hit only reaches the upper torso. It never samples the
        # upright first frame of a regular flinch.
        nt=47
        t=np.arange(nt)
        p=np.tile(down[0],(nt,1,1,1))
        shock=arc(t,0,18)-.37*arc(t,12,39)
        p[:,31,:3,:3]=axis_rot(1,-8.*shock)@p[:,31,:3,:3]
        p[:,30,:3,:3]=axis_rot(2,6.*shock)@p[:,30,:3,:3]
        p[:,33,:3,:3]=axis_rot(0,2.*shock)@p[:,33,:3,:3]
        self.solve(p,self.bed_tracks(t,'hit_low'),np.ones(nt),(np.ones(nt),.032+.032*shock))
        p=blend(p,down[0],1.-between(t,0,8,35,46))
        p=self.continuous_floor(p)
        p[0]=p[-1]=down[0]
        self.clips['HitDowned']=p
        # Both death paths converge to exactly the same terminal pose as Death.
        t=np.arange(85)
        last=self.clips['Death'][-1]
        p=blend(np.tile(down[0],(len(t),1,1,1)),last,fade(t,2,52))
        p[:,30,:3,:3]=axis_rot(1,-2.1*arc(t,8,36))@p[:,30,:3,:3]
        target=.029*(1.-fade(t,7,36))+.001
        self.solve(p,self.bed_tracks(t,'die_low'),np.ones(len(t)),(np.ones(len(t)),target))
        p=blend(p,down[0],fade(t,8,0))
        p=blend(p,last,fade(t,41,58))
        p=self.continuous_floor(p)
        p[0]=down[0]
        p[58:]=last
        self.clips['DeathDowned']=p
        self.clips['FatalFall']=unite((self.clips['Knockdown'],p))

    def save(self,r4,out):
        info=json.loads((r4/'authoring.json').read_text(encoding='utf8'))
        records=info['reaction_clips']
        for key,clip in self.clips.items():
            rec=records.setdefault(key,{'take':'Downed transition','source_s':[]})
            rec.update(intervals=len(clip)-1,seconds=(len(clip)-1)/FPS)
        info.update(version='R5',trial=False,source_batch='R4',
                    exported_fbx=['A_WL_GrizzlyBear_'+n+'.fbx' for n in self.clips],
                    process='MCA V2, authored support choreography, paired torso contacts and phase-matched recovery')
        payload={key:self.data[key] for key in self.data.files}
        payload.update(self.clips)
        for sub in ('Master','Rig','Exports'):
            (out/sub).mkdir(parents=True,exist_ok=True)
        np.savez_compressed(out/'Rig/BearMotion.npz',**payload)
        (out/'Rig/clips.json').write_text(json.dumps(records,indent=2),encoding='utf8')
        (out/'authoring.json').write_text(json.dumps(info,indent=2),encoding='utf8')
        print('Baked',[(n,len(p)-1) for n,p in self.clips.items()],flush=True)


def build(source,r3,r4,out):
    if out.exists():
        raise FileExistsError('Choose a new output directory')
    project=R5(source,r3,r4)
    project.hits()
    project.daze()
    project.fall()
    project.death()
    project.interrupts()
    project.save(r4,out)


if __name__=='__main__':
    build(*(Path(x) for x in sys.argv[1:5]))
