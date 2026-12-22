"""BriarHood R4: retain R3 body reactions, change the release, author three attacks.
Y up, Z forward, positive X is the creature's left. Events in zero-based 60 Hz samples."""
import os,sys
os.environ['OPENBLAS_NUM_THREADS']='1'
from reactions_r3 import Author,table,lagged
from grip_r4 import *
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Slerp

CLIP4={'Knockdown':78,'GetUp':132,'AttackClip':72,'AttackRush':144,'AttackFlurry':156}
CLOSE=12.82
CUTS={'AttackClip':[29],'AttackRush':[],'AttackFlurry':[28,51,72,91,111]}
DIST=528.
def scalar(t,points):
    return table(t,points)[:,0]
def window(t,a,b,c,d):
    return smooth(a,b,t)*(1-smooth(c,d,t))
def rush_travel(j):
    # Two full R2 cycles with the stance phase locked to actual root progress.
    u=np.asarray(j,dtype=float)-28
    active=np.clip(u,0,80)
    return np.where(active<10,active**2/20,np.where(active>70,70-(80-active)**2/20,active-5))*DIST/70

def sample_rotation(keys,t):
    return Slerp([v[0] for v in keys],R.from_matrix([v[1] for v in keys]))(t).as_matrix()

def sample_parameters(name,rig):
    t=np.arange(CLIP4[name]+1)
    home=[*rig.offset,*R.from_matrix(rig.r0['shears']).as_euler('YXZ',degrees=True),-2.03677]
    zeroes=[0.]*8
    n=len(t)
    foot=np.zeros((n,8))
    if name=='AttackClip':
        # hip translation, hip pitch, thorax pitch, gaze pitch, yaw, lateral tilt
        body=table(t,[[0,*zeroes],[7,-2,-3,-3,3,4,3,4,-2],
            [16,-6,-7,-8,1,-5,-6,11,-5],[21,-4,-8,-6,4,-2,-4,8,-3],
            [26,1,-11,5,11,13,2,-3,2],[30,4,-12,14,15,23,4,-9,3],
            [34,4,-11,15,16,24,5,-10,3],[41,2,-9,11,12,17,3,-7,1],
            [53,-2,-5,2,4,5,-1,2,-1],[62,0,.7,-1,-1,-2,1,1,0],[72,*zeroes]])
        # handle centre relative to shoulders, yaw, pitch, banking, opposing hinge angle
        gripkeys=[[0,*home],[6,3,-40,45,8,48,-15,-1],
           [15,4,-19,34,12,37,-21,-5.4],[20,3,-12,33,6,47,-14,-7.1],
           [24,2,-14,42,2,68,-9,-6.7],[26,1,-15,48,0,77,-6,-3.6],
           [29,-1,-17,51,0,84,-2,CLOSE],[32,-1,-17,51,-1,85,0,CLOSE],
           [37,-2,-20,47,-3,81,2,9.6],[46,0,-23,39,-4,70,-5,2.2],
           [56,2,-32,44,4,55,-16,-3.5],[67,2,-43,49,5,46,-14,-2.4],[72,*home]]
        foot[:,0:4]=table(t,[[0,0,0,0,0],[12,0,0,0,0],[19,13,10,12,2],
            [25,-8,2,33,3],[28,0,0,35,3],[43,0,0,35,3],[52,6,9,16,1],[60,0,0,0,0],[72,0,0,0,0]])
        foot[:,4]=17*window(t,22,31,36,48)
        foot[:,6]=5*window(t,22,31,36,48)
    elif name=='AttackRush':
        body=table(t,[[0,*zeroes],[10,-2,-3,-4,-1,-6,-5,5,-1],[20,2,-11,-10,8,5,0,-3,1],
            [29,4,-15,-5,14,19,3,1,-4],[42,0,-11,2,10,17,2,0,0],
            [96,0,-11,1,9,16,1,0,0],[105,-3,-12,10,12,22,4,8,2],
            [113,-4,-14,12,14,25,7,12,5],[124,2,-5,1,5,6,-4,-6,0],
            [135,0,1,-2,-2,-3,-1,-1,0],[144,*zeroes]])
        gripkeys=[[0,*home],[9,-4,-23,40,-4,34,-18,-1.7],
            [16,-2,-10,34,-2,51,-7,-4.4],[25,0,-17,43,0,79,0,-3.3],
            [33,0,-15,49,0,84,0,-2.0],[48,0,-17,48,0,84,0,-2.9],
            [92,0,-17,50,0,84,0,-2.2],[104,0,-17,50,0,87,-2,-1.1],
            [110,2,-18,49,1,87,-3,1.2],[118,3,-24,42,5,76,8,-.6],
            [130,-1,-32,42,-7,56,-1,-3.5],[144,*home]]
        foot[:,4:]=table(t,[[0,0,0,0,0],[13,0,0,0,0],[21,-8,10,20,3],
            [28,-7,1,41,6],[38,0,0,43,5],[100,0,0,43,5],[114,0,0,39,5],
            [124,10,7,20,4],[132,0,0,0,0],[144,0,0,0,0]])
    else:
        # Five staggered beats, with progressively shorter resets and a longer last compression.
        beats=CUTS[name]
        bkeys=[[0,*zeroes],[7,0,-4,-3,1,2,1,3,-1],[15,-4,-8,-6,2,-4,-5,11,-5]]
        gripkeys=[[0,*home],[7,1,-34,39,8,43,-16,-2.9],[15,5,-15,35,10,37,-23,-5.4]]
        for i,(f,swivel,bank) in enumerate(zip(beats,[6,-7,5,-5,0],[-20,22,-14,16,-3])):
            s=1 if i%2==0 else -1
            lean=13+2*i
            bkeys.extend([[f-8,-s*3,-7-i,-2+i,3+i,2+i*1.7,-3,10*s,-4*s],
                    [f+1,4*s,-11-i,9+i*1.4,10+i,lean+4,2+i*.45,-7*s,4*s],
                    [f+4,4*s,-10-i,9+i*1.4,9+i,lean+2,3,-8*s,3*s]])
            gripkeys.extend([[f-8,3*s,-17+i*.3,33+i*.8,swivel*1.7,55+2*i,bank*1.16,-7.35],
                             [f-5,2*s,-17,40,swivel*1.35,69,bank,-6.75],
                             [f-3,s,-16,46,swivel,77,bank*.79,-3.6],
                             [f,s,-17,48.5+i*.48,swivel*.65,82+i,bank*.54,CLOSE],
                             [f+2,s,-18,48.5+i*.48,swivel*.62,83+i,bank*.45,CLOSE],
                             [f+5,0,-20,45,swivel*.3,78,bank*.35,9.8 if i==4 else 4.4]])
        bkeys.extend([[122,2,-13,11,10,16,4,-5,1],[136,-2,-5,1,4,3,-3,3,-1],[147,0,.6,-1,-1,-2,0,1,0],[156,*zeroes]])
        body=table(t,bkeys)
        gripkeys.extend([[124,-1,-22,42,-4,72,4,7.6],[138,1,-32,43,3,58,-12,-3],[150,2,-43,49,5,45,-14,-2.4],[156,*home]])
        foot[:,:4]=table(t,[[0,0,0,0,0],[11,0,0,0,0],[18,11,8,12,2],[24,0,0,29,3],
            [78,0,0,29,3],[85,-5,6,32,5],[91,0,0,36,6],[121,0,0,36,6],[132,9,8,19,2],[143,0,0,0,0],[156,0,0,0,0]])
        foot[:,4:]=table(t,[[0,0,0,0,0],[30,0,0,0,0],[39,8,6,8,-2],[44,0,0,15,-3],
            [115,0,0,15,-3],[123,6,6,9,-1],[128,0,0,0,0],[156,0,0,0,0]])
    prop=table(t,gripkeys)
    if name=='AttackRush':
        cycle=2*np.pi*rush_travel(t)/264
        flow=window(t,29,42,92,107)
        prop[:,0]+=np.sin(cycle+.32)*flow*1.65
        prop[:,1]+=np.sin(2*cycle+.35)*flow*1.35
        prop[:,3]+=np.sin(cycle)*flow*1.55
        prop[:,4]+=np.cos(2*cycle)*flow*1.2
        prop[:,5]+=np.sin(cycle-.4)*flow*4.4
    return np.column_stack((body,np.zeros((n,5)))),foot,prop
class Combat(Author):
    def point(self,m,n):
        j=self.idx(n)
        return m[j,:,:3]@self.h[n]+m[j,:,3]
    def r(self,m,n):return m[self.idx(n),:,:3]
    def set(self,m,n,r,q):
        m[self.idx(n)]=np.column_stack((r,q-r@self.h[n]))
    def arm(self,m,s,k,elbow,wrist,rot,relax):
        # The lower arm turns from the elbow into the cuff, following the R2 split.
        shoulder=self.point(m,'upperarm'+k)
        ua=self.h['lowerarm'+k]-self.h['upperarm'+k]
        fa=self.h['hand'+k]-self.h['lowerarm'+k]
        upper=shortest(ua,elbow-shoulder);lower=shortest(fa,wrist-elbow)
        axis=unit(wrist-elbow)
        q=R.from_matrix(rot@lower.T).as_quat()
        if q[3]<0:q=-q
        roll=np.degrees(2*np.arctan2(axis@q[:3],q[3]))
        # Avoid wrapping across pi while reaching around a handle.
        if k in self.previous_roll:roll+=360*round((self.previous_roll[k]-roll)/360)
        self.previous_roll[k]=roll
        self.set(m,'upperarm'+k,upper,shoulder)
        self.set(m,'lowerarm'+k,rotate(axis,.28*roll)@lower,elbow)
        self.set(m,'lowerarm_twist'+k,rotate(axis,.91*roll)@lower,(elbow+wrist)*.5)
        self.set(m,'hand'+k,rot,wrist)
        g=self.grasp[int(s<0)]
        for n,(rr,tt) in g.items():
            if relax<=.00001:
                m[self.idx(n)]=np.column_stack((rot@rr,m[self.idx('hand'+k),:,3]+rot@tt))
            else:
                parent=self.b[n][0]
                r0=g.get(parent,(I,zero))[0]
                new=self.r(m,parent)@arc(r0.T@rr,I,relax)
                if n.startswith('thumb_01'):new=new@Y(-12*relax)
                self.set(m,n,new,m[self.idx(parent)]@np.r_[self.h[n],1])
    def prop_frame(self,m,axis,opening,p,keep_right=False):
        lever={k:axis@Z(-s*opening) for s,k in SIDES}
        offset={s:lever[k]@(grip(s)-REST) for s,k in SIDES}
        pivot=p-(offset[-1] if keep_right else .5*(offset[-1]+offset[1]))
        self.set(m,'shears',axis,pivot)
        for s,k in SIDES:
            self.set(m,'lever'+k,lever[k],pivot)
            self.set(m,'socket'+k,lever[k],pivot+offset[s])
    def ready(self,name):
        q,feet,tools=sample_parameters(name,self)
        lag=lagged(q,22,False)
        frames=[]
        for j,(row,b,g) in enumerate(zip(q,feet,tools)):
            m=self.pose(name,j,row,b,lag[j])
            if name=='AttackRush':
                blend=window(j,24,38,98,113)
                phase=rush_travel(j)*48/264
                if blend>0:
                    ii=int(phase)%48
                    running=self.blend(self.d['Run'][ii],self.d['Run'][ii+1],phase-int(phase))
                    m=self.blend(m,running,blend)
            palm=.5*sum(self.point(m,'upperarm'+k) for s,k in SIDES)+g[:3]
            self.prop_frame(m,orient(g[3:6]),g[6],palm)
            frames.append(m)
        return np.array(frames)
    def aside(self,name):
        # The outer right handle is the driver throughout the fall. Place the blade plane
        # near the floor along the body's right side, with the second lever outside the bag.
        seq=self.d[name].copy()
        t=np.arange(len(seq))
        # right grip relative to shoulder, yaw, pitch, bank, closure
        down=[-51,-23,35,-14,92.9,.35,7.2]
        kd=name=='Knockdown'
        if kd:
            keys=[[0,-7,-25,53,2,40,-10,-1],[10,-8,-7,54,-3,32,0,-2],
              [19,-25,2,51,-32,37,-12,2],[28,-43,-2,43,-57,48,-17,5],
              [36,-48,-6,39,-49,62,-10,6],[44,-52,-14,34,-28,78,-5,8],
              [50,*down],[54,-51,-19,35,-13,90.8,1.2,6.5],
              [59,*down],[65,*down],[78,*down]]
            w=smooth(8,22,t)
        else:
            keys=[[0,*down],[10,*down],[18,-47,-31,32,-17,77,-5,6.8],
              [29,-44,-33,33,-30,62,-9,4.5],[40,-42,-31,33,-28,49,-12,3],
              [49,-33,-29,38,-16,40,-11,1],[62,-22,-27,48,-5,40,-6,-3],
              [75,-5,-28,51,0,40,-4,-4],[85,3,-32,52,4,46,-8,-3],
              [102,5,-36,51,4,46,-12,-2],[132,4,-38,50,4,46,-12,-2]]
            w=1-smooth(75,98,t)
        led=table(t,keys)
        for j,(m,v) in enumerate(zip(seq,led)):
            if w[j]<=0:continue
            r0=self.r(m,'shears')
            r=arc(r0,orient(v[3:6]),w[j])
            before=R.from_matrix(r0.T@self.r(m,'lever_r')).as_rotvec()[2]*180/pi
            p=self.point(m,'upperarm_r')+v[:3]
            ground=smooth(45,50,j) if kd else 1-smooth(7,19,j)
            ground_p=V(-81.2,-90.76,-82)
            if kd:ground_p[1]+=2.85*window(j,50,54,54,59)
            p=mix(p,ground_p,ground)
            self.prop_frame(m,r,mix(before,v[6],w[j]),mix(self.point(m,'socket_r'),p,w[j]),True)
        return seq

    def loose(self,name):
        # Left palm opens before separation, braces beside the back, then scoops
        # up to the other handle from its outer side. Close the fingers only on contact.
        rest=[52,-94.2,-80,31,-88,88]
        if name=='Knockdown':
            return table(np.arange(79),[[0,32,0,33,0,-40,0],[10,26,4,12,12,-51,12],
               [19,52,11,-12,26,-56,33],[26,71,-10,-42,43,-76,46],
               [34,69,-56,-71,51,-80,60],[41,58,-91,-82,41,-88,85],
               [45,56,-89,-79,35,-87,89],[51,*rest],[78,*rest]])
        return table(np.arange(133),[[0,*rest],[18,*rest],[28,*rest],[36,54,-89,-74,28,-87,82],
          [43,60,-73,-61,21,-81,58],[52,60,-44,-30,14,-63,27],
          [61,53,-29,3,1,-42,6],[69,42,-26,34,0,-40,1],
          [76,33,-29,41,0,-35,-2],[84,27,-25,44,0,-42,-7],[132,27,0,42,0,-45,-7]])
    def arms(self,name,seq):
        t=np.arange(len(seq))
        kd=name=='Knockdown';up=name=='GetUp'
        change=smooth(5,14,t) if kd else 1-smooth(86,109,t) if up else window(t,0,11,len(t)-14,len(t)-1)
        if kd or up:
            loose=self.loose(name)
            free=smooth(7,17,t) if kd else 1-smooth(59,78,t)
            relax=smooth(3,10,t) if kd else 1-smooth(77,85,t)
        self.previous_roll={}
        for i,(s,k) in enumerate(SIDES):
            trial=[];records=[]
            for j,m in enumerate(seq):
                g=self.point(m,'socket'+k)
                sh=self.point(m,'upperarm'+k)
                lever=self.r(m,'lever'+k)
                pole=V(1.32*s,-.68,-.44)
                if kd or up:
                    floor=smooth(12,41,j) if kd else 1-smooth(24,58,j)
                    pole=mix(pole,V(.36*s,-1,-.58),floor)
                args=(s,g,lever,sh,self.d['centers'][i],self.b,pole)
                cost,_,_,_,_,_=rolls(*args)
                # Smooth the whole sequence, not each hinge event in isolation.
                records.append(args);trial.append(cost)
            costs=np.array(trial)
            span=np.arange(costs.shape[1])
            transition=.00175*(span[:,None]-span[None,:])**2
            prevs=[]
            for j in range(1,len(costs)):
                step=transition+costs[j-1,None,:]
                prevs.append(step.argmin(1));costs[j]+=step.min(1)
            ii=int(costs[-1].argmin());angles=[ii]
            for prev in reversed(prevs):
                ii=prev[ii];angles.append(ii)
            twist=gaussian_filter1d(np.array(angles[::-1],float)-100,1.2)
            for j,m in enumerate(seq):
                if change[j]==0:continue
                sh=self.point(m,'upperarm'+k)
                r0=self.r(m,'hand'+k)
                if not (kd or up):r0=self.r0['hand'+k]
                _,el,wr,hand,_,_=rolls(*records[j],angles=[twist[j]])
                elbow=el[0];wrist=wr[0];rot=hand[0]
                spread=0.
                if (up or kd) and s==1:
                    f=free[j]
                    wrist=mix(wrist,loose[j,:3],f)
                    spread=relax[j]
                    elbow=mix(elbow,sh+V(26,-16,-11),f)
                if kd or up:
                    if s>0:
                        # A free hand need not track the discarded grip or its former elbow.
                        if free[j]>.99:elbow=sh+V(27,-12,-15)
                if change[j]<1:
                    rot=arc(r0,rot,change[j])
                    if s<0 or not (up or kd) or free[j]==0:
                        # Interpolate only the twist around the bore during state blends.
                        axis=records[j][2]@shaft(s)
                        rbase=records[j][2]@self.r0['lever'+k].T@self.r0['hand'+k]
                        amount=R.from_matrix(rot@rbase.T).as_rotvec()@axis
                        rot=R.from_rotvec(axis*amount).as_matrix()@rbase
                        wrist=records[j][1]+rot@(self.h['hand'+k]-self.d['centers'][i])
                    elbow=mix(self.point(m,'lowerarm'+k),elbow,change[j])
                ab=self.h['lowerarm'+k]-self.h['upperarm'+k];bc=self.h['hand'+k]-self.h['lowerarm'+k]
                a=np.linalg.norm(ab);b=np.linalg.norm(bc)
                if np.linalg.norm(wrist-sh)>a+b-.24:wrist=sh+unit(wrist-sh)*(a+b-.24)
                solved=solve2(sh,wrist,a,b,elbow-sh)
                if s>0 and (up or kd) and f>0:
                    # Let the open hand follow the forearm, then put the palm flat on the floor.
                    brace=smooth(25,42,j) if kd else 1-smooth(32,54,j)
                    aim=unit(mix(unit(wrist-solved),unit(V(.34,-.075,1)),brace))
                    back=unit(mix(V(1,.15,0),V(0,1,0),brace))
                    neutral=frame(aim,back)@frame(V(1.7,-13.,3.6),V(1,0,0)).T
                    rot=arc(rot,neutral,f)
                self.arm(m,s,k,solved,wrist,rot,spread)
        return seq
    def chains(self,name,seq):
        # Use gravity in the standing clips, deflect the links outwards at floor contact.
        self.prop(name,seq)
        if name not in ('Knockdown','GetUp'):return
        for n,(s,v) in ANCHORS.items():
            ix=self.idx(n);axis=V(1,-.3,0) if n=='ring_chain' else V(0,-1,0)
            target={'ring_chain':V(-.89,.04,-.71),'tether':V(-.65,.10,.76),'blade_chain':V(.97,.02,.52)}[n]
            for m in seq:
                pos=self.point(m,n);r=self.r(m,n)
                aim=arc(r,shortest(self.r0[n]@axis,target)@self.r0[n],smooth(-55,-88,pos[1]))
                cloud=self.rigid[n]
                for _ in range(5):
                    gap=pos[1]+100.+np.min(cloud@aim[1])
                    if gap>=0:break
                    u=unit(aim@axis)
                    aim=shortest(u,u+V(0,-gap*.095,0))@aim
                self.set(m,n,aim,pos)
    def action(self,name):
        if name in ('Knockdown','GetUp'):seq=self.aside(name)
        else:seq=self.ready(name)
        seq=self.arms(name,seq)
        self.chains(name,seq)
        if name=='Knockdown':
            seq[:4]=self.d[name][:4]
            seq[-6:]=seq[-6]
        elif name=='GetUp':
            seq[-5:]=self.d[name][-5:]
        else:
            for j in range(3):
                seq[j]=self.blend(self.idle,seq[j],smooth(0,2,j))
                seq[-1-j]=self.blend(self.idle,seq[-1-j],smooth(0,2,j))
        if name=='AttackRush':seq[:,:,2,3]+=rush_travel(np.arange(len(seq)))[:,None]
        return seq

def build(base,target):
    data=dict(np.load(base/'Master/BriarHood.npz'))
    rig=Combat(data)
    made={}
    for name in CLIP4:
        made[name]=rig.action(name)
        print('Authored',name,len(made[name]),flush=True)
    for j in range(9):
        made['GetUp'][j]=rig.blend(made['Knockdown'][-1],made['GetUp'][j],smooth(0,8,j))
    data.update(made)
    np.savez(target,**data)
if __name__=='__main__':build(*map(Path,sys.argv[1:3]))
