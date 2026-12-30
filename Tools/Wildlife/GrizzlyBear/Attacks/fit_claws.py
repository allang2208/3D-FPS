"""R6: map user takes 37971455 and f40e5edd onto the corrected grizzly.
Working axes: Y up, +Z facing, +X the bear's left, metres. Source keys are
24 Hz. The exported attacking clips use the existing 60 Hz character clock.
"""
import json
import re
import sys
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import median_filter

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'VideoCapture'))
from take_io import load_bear,read,correct_heading,resample,angles,rot,axis_rot,PAWS,ROOT,vec
from prepare_gaits import norm
from fit_takes import blend,ypr,axes,mix
from polish_reactions import fade,arc,between,gaussian,curve,Support
from fit_pounce import solve

# 60 Hz action frame -> 24 Hz input frame. Re-time recoveries independently.
SYNC={
 'Triple':[(0,11),(10,20),(18,24),(31,30),(35,32),(43,36),(50,40),
           (61,47),(65,49),(70,51),(77,54),(81,56),(89,60),(98,65),
           (108,71),(115,75),(124,80),(136,86),(145,92),(151,96),
           (157,99),(162,101),(168,103),(174,105),(183,110),(193,116),(216,132)],
 'Sweep':[(0,14),(10,24),(19,30),(29,37),(42,46),(52,53),(61,59),(69,64),
          (75,67),(81,70),(88,75),(96,80),(101,84),(109,91),(122,101),
          (139,113),(154,128),(165,139)]}
ROLES={'Triple':'AttackTripleClaw','Sweep':'AttackSingleSweep'}
HITS={'Triple':[('Left',36,40,46),('Right',82,86,92),('Both',160,166,174)],
      'Sweep':[('Right',66,71,80)]}
# Observed screen X of the active right claw on the 256 px wide source boards.
# Measure real fur rather than the white VFX streak or the base of the shadow.
# Take one has TWO right-paw passes. Reflect the opening pass at retarget time.
OBS=[
 [(30,50),(32,74),(34,159),(36,231),(38,237)],
 [(54,37),(56,85),(58,175),(60,235),(62,237)],
 [(59,32),(61,73),(63,145),(65,222),(67,239),(69,239)]]

def captured(b,raw,name,source):
    m,heading=correct_heading(b,read(raw,name,b))
    header=(raw/(name+'.bvh')).read_text().split('MOTION')[0]
    ids=re.findall(r'(?:ROOT|JOINT)\s+(\S+)',header)
    order=[ids.index('Body' if n=='root' else n) for n in b.names]
    pos=np.load(raw/(name+'_pose_pred.npy'))[:,order].astype(float)
    pos-=pos[:,ROOT:ROOT+1].copy()
    head=pos[:16,30].mean(0)
    yaw=np.degrees(np.arctan2(head[0],head[2]))
    pos=(pos@axis_rot(1,-yaw).T)*(1.69/norm(pos[:16,30]).mean())
    times=np.arange(len(m))/30.
    joint=PchipInterpolator(times,gaussian(median_filter(pos,(3,1,1)),.94))(source/24.)
    local=resample(m,times,source/24.)
    return local,joint,float(heading),float(yaw)

# Pelvis path xyz, shoulder turn, spine pitch, bank, upper neck pitch, muzzle
# pitch and gaze yaw. These are balance and reach constraints on the take.
BODY={
'Triple':[
 (0,[.035,.842,-.729,-3,3,3,-4,-15,0]),
 (11,[.013,.748,-.704,0,6,0,5,-3,0]),
 (21,[-.05,.713,-.702,8,-1,7,0,-10,9]),
 (31,[-.104,.707,-.698,15,-10,12,-1,-6,8]),
 (36,[-.084,.754,-.63,2,-6,9,3,0,-4]),
 (43,[-.036,.791,-.588,-22,0,5,7,-2,-18]),
 (50,[-.01,.76,-.592,-29,5,3,9,2,-20]),
 (59,[.031,.712,-.629,-15,6,2,7,3,-8]),
 (65,[.066,.693,-.672,-8,2,-2,2,-5,1]),
 (77,[.103,.704,-.689,-16,-11,-12,-3,-9,-10]),
 (82,[.083,.748,-.63,0,-7,-9,2,-5,2]),
 (90,[.044,.787,-.578,25,0,-5,7,0,18]),
 (98,[.022,.756,-.594,32,4,-2,10,3,20]),
 (108,[.014,.657,-.697,22,-1,-3,-3,-6,13]),
 (115,[.014,.628,-.754,12,-15,-4,-14,-13,4]),
 (124,[.01,.724,-.814,3,-42,-2,-30,-18,-2]),
 (136,[-.005,.821,-.804,0,-66,1,-45,-28,-4]),
 (146,[-.012,.854,-.794,-2,-73,0,-51,-33,-3]),
 (152,[-.008,.835,-.77,-1,-71,0,-47,-29,-1]),
 (157,[0,.805,-.711,0,-58,0,-31,-14,0]),
 (162,[.002,.812,-.638,2,-38,0,-12,-5,1]),
 (168,[.006,.837,-.574,2,-13,0,3,1,2]),
 (174,[.01,.838,-.578,0,4,0,8,3,1]),
 (181,[.006,.733,-.604,-2,8,0,11,6,-1]),
 (189,[.011,.742,-.659,-3,5,2,6,2,-2]),
 (202,[.025,.829,-.721,-1,1,3,-4,-13,0]),
 (216,[.035,.842,-.729,-3,3,3,-4,-15,0])],
'Sweep':[
 (0,[.035,.842,-.729,-3,3,3,-4,-15,0]),
 (12,[.018,.736,-.683,4,6,1,5,-2,5]),
 (23,[.077,.714,-.683,7,-4,-9,-2,-9,10]),
 (30,[.102,.68,-.725,2,-13,-7,-9,-10,6]),
 (43,[.064,.715,-.759,-18,-27,-5,-11,-9,-3]),
 (51,[.05,.721,-.754,-24,-24,-7,-8,-8,-6]),
 (59,[.062,.736,-.684,-19,-11,-11,-3,-6,-3]),
 (64,[.079,.764,-.627,-8,-4,-10,1,-5,2]),
 (70,[.062,.787,-.60,14,0,-6,2,-8,12]),
 (77,[.048,.754,-.628,35,3,-4,7,-4,25]),
 (84,[.033,.713,-.649,39,5,-3,7,-2,26]),
 (93,[.026,.74,-.691,26,5,-1,9,-4,18]),
 (101,[-.018,.78,-.684,12,6,3,10,-2,10]),
 (109,[-.067,.706,-.673,3,6,3,10,6,4]),
 (122,[-.059,.732,-.689,-6,4,5,4,-3,-2]),
 (136,[.018,.807,-.709,-4,1,3,-4,-12,-2]),
 (150,[.037,.854,-.731,1,2,2,-6,-16,3]),
 (165,[.035,.842,-.729,-3,3,3,-4,-15,0])]}

class Take:
    def __init__(self,b,skin,data,folder,name):
        self.b=b
        self.skin=skin
        self.name=name
        self.idle=data['idle']
        self.home=b.global_pose(self.idle[:1])[0]
        self.t=t=np.arange(SYNC[name][-1][0]+1)
        self.src=curve(t,*SYNC[name])
        self.m,self.joint,self.yaw,self.pos_yaw=captured(b,folder/'Raw',name,self.src)
        self.d=np.zeros_like(t,dtype=float) if name=='Triple' else .50*fade(t,50,91)
        self.p=self.idle[t%120].copy()
        # Reflect the original right strike continuously into the left lane.
        self.flip=2*fade(t,54,72)-1 if name=='Triple' else np.ones(len(t))
        self.targets=[]
        self.trunk()

    def trunk(self):
        p,t,j=self.p,self.t,self.joint
        spine=j[:,33]-j[:,39]
        measured=np.degrees(np.arctan2(spine[:,0],spine[:,2]))
        lift=np.degrees(np.arctan2(spine[:,1],np.hypot(spine[:,0],spine[:,2])))
        # Near the climax the camera moves around the standing bear. Preserve
        # the relative arm lift, while damping that change of compass heading.
        turn=(measured-measured[0])*self.flip
        elev=lift[0]-lift+2.9
        world=self.b.global_pose(self.m)
        fk={i:gaussian(axes(world[:,i,:3,:3]),1.5) for i in (39,33,32,30)}
        for i,v in fk.items():
            v-=v[:1].copy()
            v[:,[0,2]]*=self.flip[:,None]
        xyz=gaussian(curve(t,*BODY[self.name]),1.08)
        hip=xyz[:,:3].copy()
        yaw,pitch,roll,neck,muzzle,look=xyz[:,3:].T.copy()
        # Retain the measured drive in the spine and opposing head motion.
        pitch+=.38*np.tanh((elev-pitch)/12)*12
        yaw+=.30*np.tanh((turn-yaw)/17)*17
        yaw+=2.7*np.tanh((fk[33][:,0]-.6*turn)/10)
        roll+=1.6*np.tanh(fk[39][:,2]/4)
        hip[:,0]+=.014*np.tanh((j[:,39,0]-j[0,39,0])*self.flip/.04)
        hip[:,1]+=.014*np.tanh((j[:,39,1]-j[0,39,1])/.05)
        # World-space hips and distributed, non-rigid spine bending.
        pelvis=ypr(.32*yaw+1.3*np.tanh(fk[39][:,0]/9),
                   pitch*.77+1.25*np.tanh(fk[39][:,1]/6),roll*.34)
        p[:,ROOT,:3,:3]=pelvis@p[:,39,:3,:3].swapaxes(1,2)
        p[:,ROOT,:3,3]=hip-np.einsum('tij,tj->ti',p[:,ROOT,:3,:3],p[:,39,:3,3])
        current=pelvis
        for bone,part,angle,bank in ((36,.44,.91,.46),(35,.65,1.02,.73),(34,.91,1.04,.91),(33,1.,.95,1.)):
            target=ypr(yaw*part,pitch*angle,roll*bank)
            p[:,bone,:3,:3]=current.swapaxes(1,2)@target
            current=target
        # Head and neck: mix MCA's original nod and twists with a forward
        # gaze limit so a cropped snout cannot turn the attack away.
        rel=j[:,30]-j[:,33]
        neck-=5.7*np.tanh((rel[:,1]-rel[0,1])/.12)
        gaze=look+4.4*np.tanh((fk[30][:,0]-turn)/13)
        drop=fk[30][:,1]-fk[32][:,1]
        muzzle+=5.*np.tanh(drop/13.)+2.3*np.tanh(fk[30][:,1]/28.)
        for bone,heading,tilt,bank in ((32,.47*gaze+.53*yaw,neck,.53*roll),
                                      (31,.83*gaze+.17*yaw,.59*neck+.41*muzzle,.31*roll),
                                      (30,gaze,muzzle,.2*roll+3*np.tanh(fk[30][:,2]/12))):
            target=ypr(heading,tilt,bank)
            p[:,bone,:3,:3]=current.swapaxes(1,2)@target
            current=target
        # A brief delay through the ears and tail follows the change of heading.
        for bone,side in ((21,1),(23,-1)):
            p[:,bone,:3,:3]=axis_rot(2,gaussian(side*np.gradient(neck+pitch)*.83-np.gradient(yaw)*.6,1.7))@p[:,bone,:3,:3]
        p[:,38,:3,:3]=ypr(gaussian(-yaw*.31,2.8),gaussian(-pitch*.28,3.),roll*.1)@p[:,38,:3,:3]
        self.p=blend(p,self.idle[t%120],fade(t,12,0))
        self.p=blend(self.p,self.idle[(t-t[-1])%120],fade(t,t[-1]-16,t[-1]))
        self.rest=self.b.global_pose(self.p)

    def swipe(self,i,index):
        # Recover an arc (not a straight chord) from the forearm's measured
        # azimuth, the marked claw path, and the actor's fixed bone lengths.
        t=self.t
        side=1 if i==0 else -1
        a=PAWS[i][0]
        arm=self.joint[:,17]-self.joint[:,19]
        measured=np.degrees(np.arctan2(-arm[:,0],np.maximum(arm[:,2],.03)))
        obs=OBS[index]
        x=curve(self.src,*obs)
        unit=(x-obs[0][1])/(obs[-1][1]-obs[0][1])
        wide=index==2
        full,across=(78.,-53.) if wide else (69.,-44.)
        # Image time leads MCA by about one to two input frames at extension.
        recover=gaussian(np.interp(self.src+1.05,self.src,measured),1.45)
        phi=full+(across-full)*unit
        phi+=.48*np.clip(recover-phi,-31,31)
        phi=gaussian(phi,1.09)
        r=(.703 if wide else .678)+.02*np.tanh(3*(norm(arm)[:,0]-.78))
        shoulder=self.rest[:,a,:3,3]
        c=shoulder.copy()
        c[:,0]+=side*np.sin(np.radians(phi))*r
        c[:,2]+=np.cos(np.radians(phi))*r+.064
        # The original sweep leaves a bright dust streak. Use the wrist centre
        # instead and keep the claw on one low plane as the chest advances.
        c[:,1]=(.853 if wide else .867)+(.044 if wide else .109)*np.tanh((arm[:,1]+.465)/.215)
        c[:,1]+=(.021 if wide else .065)*np.cos(unit*np.pi)
        if wide:
            c[:,2]+=.035
        orient=np.c_[side*(phi-19.),(3 if wide else 6)+8*unit,-side*(16+9*unit)]
        return np.c_[c,orient]

    def keyed(self,i,keys,recorded=None,mirror=False):
        # Helpers operate on wrist positions, with pitch controlling claw curl.
        t=self.t
        side=1 if i==0 else -1
        vals=[]
        for k,row in keys:
            if isinstance(row,str):
                row=recorded[k].copy()
            else:
                row=np.array(row,dtype=float)
                if mirror:
                    row[[0,3,5]]*=side
            vals.append((k,row))
        q=curve(t,*vals)
        if recorded is not None:
            sel=[k for k,row in keys if isinstance(row,str)]
            q=mix(q,recorded,between(t,sel[0],sel[0]+3,sel[-1]-3,sel[-1]))
        return q

    def arm_path(self,i):
        t=self.t
        side=1 if i==0 else -1
        if self.name=='Sweep':
            if i==0:
                # Left paw comes down ahead of the right slash, then carries
                # weight until the right paw has braked the body.
                return [(26,60,self.keyed(i,[
                   (31,[.38,.315,.536,7,49,-7]),(39,[.434,.565,.524,16,63,-14]),
                   (47,[.456,.575,.628,11,52,-9]),(54,[.386,.393,.781,5,25,-5]),
                   (58,[.323,.211,.779,1,6,-1])]))]
            q=self.keyed(i,[
              (19,[-.343,.327,.365,-16,49,5]),(28,[-.375,.475,.498,-9,63,13]),
              (41,[-.558,.606,.394,-20,62,19]),(50,[-.786,.675,.236,-38,47,21]),
              (55,[-.966,.759,.179,-52,23,21]),(60,'raw'),(65,'raw'),(69,'raw'),
              (73,'raw'),(77,'raw'),(81,'raw'),(85,[.592,.718,.942,60,15,24]),
              (90,[.382,.532,.967,42,29,19]),(95,[-.047,.358,.731,18,34,11]),
              (99,[-.267,.21,.405,2,10,1])],self.swipe(i,2))
            return [(14,101,q)]
        # First pass and second pass use independent observed time bases.
        if i==0:
            q=self.keyed(i,[
             (21,[.416,.382,.498,13,58,-9]),(26,[.73,.645,.384,37,37,-19]),
             (30,'raw'),(34,'raw'),(39,'raw'),(44,'raw'),(48,'raw'),
             (52,[-.309,.536,.966,-50,28,-22]),(56,[-.068,.405,.832,-22,37,-14]),
             (60,[.213,.247,.609,-3,15,-5])],self.swipe(i,0))
            result=[(16,63,q)]
        else:
            q=self.keyed(i,[
             (71,[-.418,.394,.366,-14,59,9]),(74,[-.708,.677,.344,-38,35,19]),
             (77,'raw'),(81,'raw'),(85,'raw'),(89,'raw'),(94,'raw'),
             (99,[.347,.558,.927,51,29,22]),(104,[.076,.407,.803,24,42,15]),
             (109,[-.216,.289,.663,6,58,10]),(114,[-.338,.421,.566,-8,60,8])],
             self.swipe(i,1))
            result=[]
        return result+[(114 if i==0 else 66,174,self.finisher(i,None if i==0 else q))]

    def finisher(self,i,opening):
        t=self.t
        side=1 if i==0 else -1
        # Double strike: average both wrist heights after occlusion; keep
        # L/R separation, elbow widths and claw orientation independent.
        v=(self.joint[:,12]-self.joint[:,14]+self.joint[:,17]-self.joint[:,19])*.5
        both=self.keyed(i,[
            (114,[.319,.163,.528,0,3,0]),(120,[.429,.66,.593,10,55,-12]),
            (127,[.599,1.195,.49,18,36,-18]),(136,[.658,1.928,.118,21,-21,-15]),
            (144,[.59,2.185,-.055,16,-61,-17]),(151,[.551,2.222,-.034,11,-67,-13]),
            (156,[.534,2.171,.218,5,-45,-12]),(161,[.474,1.805,.674,1,-20,-13]),
            (165,[.414,1.253,.998,-1,5,-9]),(169,[.365,.66,.945,2,23,-6]),
            (172,[.312,.302,.689 if i==0 else .56,2,18,-3]),
            (174,[.285,.137,.527 if i==0 else .303,0,0,0])],mirror=True)
        lift=between(t,116,130,165,174)
        shoulder=self.rest[:,PAWS[i][0],:3,3]
        measured=shoulder[:,1]+v[:,1]*.84
        both[:,1]+=.118*np.tanh((measured-both[:,1])/.225)*lift
        both[:,2]+=.076*np.tanh((shoulder[:,2]+v[:,2]-both[:,2])/.22)*lift
        if opening is None:return both
        return mix(opening,both,fade(t,113,123))

    def target(self,i):
        t=self.t
        a,k,j,foot,toe=PAWS[i]
        c=np.tile(self.home[j,:3,3],(len(t),1))
        c[:,2]-=self.d
        idle=c.copy()
        ypr_deg=np.zeros_like(c)
        free=np.zeros(len(t))
        step=np.zeros(len(t))
        if self.name=='Sweep':
            # Each supporting paw owns a stationary point in world space. Step
            # the left forepaw early, then follow the push with alternate legs.
            if i==0:
                c[:,2]+=.269*fade(t,26,60)
                c[:,0]+=.026*between(t,26,59,110,132)
            if i==1:c[:,2]+=.5*fade(t,14,101)
            for leg,begin,end,dz,high in [(2,68,91,.5,.113),(3,88,111,.5,.103),(0,111,134,.231,.079)]:
                if i!=leg:continue
                f=fade(t,begin,end)
                step=between(t,begin,begin+6,end-6,end)
                c[:,2]+=dz*f
                c[:,0]+=(1 if i%2==0 else -1)*.029*arc(t,begin,end)
                ypr_deg[:,1]+=curve(t,(begin,0),(begin+6,24),(begin+10,30),(end-4,3),(end,0))
                c[:,1]+=high*arc(t,begin,end)
                free+=step
        if i<2:
            for off,on,path in self.arm_path(i):
                # All reach paths are in local metres. Rebuild the launch and
                # landing ramps around the individual stance constraints.
                ramp=between(t,off,off+6,on-6,on)
                if self.name=='Triple' and on==174:
                    ramp=fade(t,off,off+6)*fade(t,on,on-2)
                if self.name=='Sweep' and on==60:
                    ramp=fade(t,off,off+6)*fade(t,on,on-4)
                c=mix(c,path[:,:3],ramp)
                ypr_deg=mix(ypr_deg,path[:,3:],ramp)
                free+=ramp
        free=np.clip(free,0.,1.)
        # Preserve the planted feet while the trunk transitions to breathing.
        ori=ypr(*ypr_deg.T)
        floor=self.skin.pad_heights(i,ori)
        clearance=self.home[j,1,3]-self.skin.pad_heights(i,np.eye(3)[None])[0]
        floor+=clearance*(fade(t,14,0)+fade(t,t[-1]-17,t[-1]))
        c[:,1]=floor+np.maximum(c[:,1]-idle[:,1],0)*step+np.maximum(0,c[:,1]-floor)*(1-step)*(free>0)
        return c,ori,free,floor

    def place(self,body):
        w=self.b.global_pose(body)
        for i,(c,ori,free,floor) in enumerate(self.targets):
            a,k,j,_,_=PAWS[i]
            origin=w[:,a,:3,3]
            shoulder=c-origin
            side=1. if i%2==0 else -1.
            if i<2:
                # Controlled scapular glide. Fold the other shoulder down as
                # it takes weight, with a firm elbow plane throughout the arc.
                glide=np.clip((norm(shoulder)[:,0]-.51)*.22,0,.067)*free
                origin+=vec(shoulder)*glide[:,None]
                origin[:,0]+=side*.018*free
                origin[:,1]+=.015*(1-free)*between(self.t,12,24,self.t[-1]-32,self.t[-1]-12)
                shoulder=c-origin
            bound=.743 if i<2 else .708
            reach=bound-.017*np.logaddexp(0,(bound-norm(shoulder))/.017)
            goal=mix(c,origin+vec(shoulder)*reach,free)
            goal[:,1]=np.maximum(goal[:,1],floor)
            extent=free*fade(goal[:,1]-origin[:,1],-.5,-.11)
            if i<2:
                # Avoid a singular elbow pole as the paw crosses centre.
                extent*=.46+.54*fade(goal[:,2]-origin[:,2],.05,.40)
            solve(self.b,w,i,goal,ori,extent)
        # Blend upper joint placement back to the true idle in world space.
        # Distal targets stay on the ground even while the chest is blending.
        edges=fade(self.t,13,0)+fade(self.t,self.t[-1]-16,self.t[-1])
        neutral=self.idle[np.where(self.t<14,self.t,self.t-self.t[-1])%120]
        w[:,:20]=blend(w[:,:20],self.b.global_pose(neutral)[:,:20],edges)
        q=body.copy()
        for j in range(20):
            q[:,j]=np.linalg.inv(w[:,self.b.parent[j]])@w[:,j]
        q[0]=q[-1]=self.idle[0]
        return q

    def produce(self):
        self.targets=[self.target(i) for i in range(4)]
        body=self.p.copy()
        q=self.place(body)
        # LandingLock: use the skinned surface to correct the trunk first.
        # Re-solve support from immutable paw targets after every correction.
        # Never translate an already planted result as a single unit.
        for _ in range(3):
            low=self.skin.floors(self.b.global_pose(q)).min(axis=1)
            extra=np.maximum(0.,-.00066-low)
            if extra.max()<.00005:break
            body[:,ROOT,1,3]+=gaussian(extra,1.4)*1.2
            q=self.place(body)
        return q

    def info(self,folder):
        name=self.name
        source=next((folder/'Original').glob('*'+('37971455' if name=='Triple' else 'f40e5edd')+'*.mp4'))
        hits=[dict(paw=paw,frames=[u,k,v],seconds=[round(f/60.,6) for f in (u,k,v)]) for paw,u,k,v in HITS[name]]
        return dict(take=source.name,role=ROLES[name],source_fps=24,source_mapping=SYNC[name],
                    frames=len(self.t),seconds=float(self.t[-1]/60),source_board_px=256,
                    wrist_marks=OBS[:2] if name=='Triple' else OBS[2:],mirror_first=name=='Triple',
                    heading_degrees=self.yaw,joint_heading_degrees=self.pos_yaw,
                    forward_m=float(self.d[-1]),contacts=hits,
                    root_variant=None if name=='Triple' else ROLES[name]+'_RM',
                    support='hind feet planted' if name=='Triple' else 'left brace f60; right lands f101; left settles f134')

def produce(r1,pounce,folder):
    bear=load_bear(r1)
    skin=Support(bear,pounce/'Exports/GrizzlyBear_R6.glb')
    data=dict(np.load(pounce/'Rig/BearMotion.npz'))
    records={}
    for name in ('Triple','Sweep'):
        take=Take(bear,skin,data,folder,name)
        data[ROLES[name]]=take.produce()
        data[ROLES[name]+'_m']=take.d
        records[ROLES[name]]=take.info(folder)
        print('Fitted',name,len(take.t),take.d[-1],flush=True)
    rig=folder/'Rig'
    np.savez_compressed(rig/'BearMotion.npz',**data)
    (folder/'authoring.json').write_text(json.dumps(dict(version='R6-Claws',base='R6-Pounce-LandingLock',
        process='MoCapAnything V2 rotation and position streams, first-pass reflection, measured paw paths, stance IK',
        fps=60,actions=records),indent=2,ensure_ascii=False),encoding='utf-8')
    (rig/'sweep_motion.json').write_text(json.dumps(dict(fps=60,space='facing forward, ground axis',
        cumulative_cm=(100*data['AttackSingleSweep_m']).round(5).tolist()),indent=2),encoding='utf-8')

if __name__=='__main__':
    produce(*map(Path,sys.argv[1:4]))
