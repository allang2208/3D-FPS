"""R2, isolated adjustment for the 48-frame Run loop. Centimetres in glTF axes.
Regenerate directly from the R1 master. Other actions, skin, fingers, hinge and gait are fixed.
"""
import sys, json, os
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
from motion import *
from scipy.optimize import least_squares
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation as Rot
def axis_ang(axis,val):
    return Rot.from_rotvec(unit(axis)*np.radians(val)).as_matrix()

class Relieve:
    def __init__(self,d):
        self.d=d;self.names=list(d['keys'])
        self.id=self.names.index
        self.h=d['heads']
        self.digit_root=['thumb','index','middle','ring','pinky']
    def loc(self,m,n):
        idx=self.id(n)
        return m[idx,:,:3]@self.h[idx]+m[idx,:,3]
    def rot(self,m,n):
        return m[self.id(n),:,:3]
    def solve(self,m,x,s,k,swivel=I,at=None,shift=zero):
        idx=self.id
        grip=self.loc(m,'socket'+k);clav=self.loc(m,'upperarm'+k)
        original=self.loc(m,'hand'+k);lower=self.loc(m,'lowerarm'+k)
        ax=self.rot(m,'socket'+k)@shaft(s)
        # Revolute adjustment about the actual leather grip line. Do not slide along it.
        dr=swivel@axis_ang(ax,x[0])
        hand=dr@self.rot(m,'hand'+k)
        grip2=grip if at is None else at+swivel@(grip-at)+shift
        wrist=grip2+dr@(original-grip)
        u=self.h[idx('lowerarm'+k)]-self.h[idx('upperarm'+k)]
        f=self.h[idx('hand'+k)]-self.h[idx('lowerarm'+k)]
        pole=axis_ang(wrist-clav,x[1])@(lower-clav)
        e=solve2(clav,wrist,np.linalg.norm(u),np.linalg.norm(f),pole)
        axis=unit(wrist-e)
        # Measure alignment of the deforming forearm and palm plus anatomical wrist bend.
        ph=unit(self.d['tails'][idx('hand'+k)]-self.h[idx('hand'+k)])
        error1=hand@unit(f)-axis
        error2=hand@ph-axis
        residual=np.r_[error1,.67*error2,x[0]*.007,x[1]*.010,(wrist-original)*.021,(e-lower)*.026,
                    max(0,27-e[0]*s)*.25, max(0,np.linalg.norm(wrist-clav)-np.linalg.norm(u)-np.linalg.norm(f)+.9)]
        return residual,(clav,e,wrist,hand,dr,grip,grip2)
    def combined(self,m,x):
        at=.5*(self.loc(m,'socket_l')+self.loc(m,'socket_r'))
        rot=Rot.from_rotvec(np.radians(x[4:7])).as_matrix()
        out=[self.solve(m,x[i*2:i*2+2],s,k,rot,at,x[7:10]) for i,(s,k) in enumerate(SIDES)]
        return np.r_[out[0][0],out[1][0],x[4:7]*[.039,.056,.053],x[7:10]*[.093,.078,.12]],out,rot,at
    def optimize(self,bounds):
        mlist=self.d['Run'][:-1]
        values=[]
        for m in mlist:
            def fun(x):return self.combined(m,x)[0]
            values.append(least_squares(fun,np.zeros(10),bounds=(-np.array(bounds),bounds),max_nfev=18,ftol=1.e-6).x)
        vals=gaussian_filter1d(values,2.4,axis=0,mode='wrap')
        vals[:,[0,2]]=mix(vals[:,[0,2]].mean(0),vals[:,[0,2]],.37)
        vals[:,4:]=mix(vals[:,4:].mean(0),vals[:,4:],.38)
        return vals

    def revisited(self):
        vals=self.optimize([32,18,32,18,7.5,3,4,1.5,3,1.5])
        orig=self.d['Run']
        take=orig.copy()
        def set_transform(n,rotation,new_head):
            j=self.id(n)
            frame[j]=np.column_stack((rotation,new_head-rotation@self.h[j]))
        for m,frame,x in zip(orig,take,vals):
            _,arms,swivel,at=self.combined(m,x)
            for n in ('shears','lever_l','lever_r','socket_l','socket_r',*ANCHORS):
                q=at+x[7:]+swivel@(self.loc(m,n)-at)
                # Links keep their original gravity response about the relocated ring.
                orientation=self.rot(m,n) if n in ANCHORS else swivel@self.rot(m,n)
                set_transform(n,orientation,q)
            for i,(s,k) in enumerate(SIDES):
                shoulder,elbow,wrist,hand,dr,g,gnew=arms[i][1]
                arm=self.h[self.id('lowerarm'+k)]-self.h[self.id('upperarm'+k)]
                fore=self.h[self.id('hand'+k)]-self.h[self.id('lowerarm'+k)]
                axis=unit(wrist-elbow)
                ru=shortest(arm,elbow-shoulder)
                rf=shortest(fore,axis)
                # Resolve swing and twist separately, with the axial rotation distributed
                # from the sleeve through the distal cuff instead of a wrist discontinuity.
                q=Rot.from_matrix(hand@rf.T).as_quat()
                if q[3]<0:q=-q
                roll=2*np.arctan2(q[:3]@axis,q[3])
                set_transform('upperarm'+k,ru,shoulder)
                set_transform('lowerarm'+k,Rot.from_rotvec(axis*roll*.24).as_matrix()@rf,elbow)
                set_transform('lowerarm_twist'+k,Rot.from_rotvec(axis*roll*.89).as_matrix()@rf,(elbow+wrist)*.5)
                set_transform('hand'+k,hand,wrist)
                for n in self.names:
                    if n.endswith(k) and n.startswith(tuple(self.digit_root)):
                        set_transform(n,dr@self.rot(m,n),gnew+dr@(self.loc(m,n)-g))
        take[-1]=take[0]
        return take,vals

    def metrics(self,take):
        reference=self.d['Run']
        rows={}
        idx=self.id
        def point(m,n):return self.loc(m,n)
        def angle(mat):
            return float(np.degrees(Rot.from_matrix(mat).magnitude()))
        for i,(s,k) in enumerate(SIDES):
            mlist=[]
            for j,(m,old) in enumerate(zip(take[:-1],reference[:-1])):
                fore,hand,sock='lowerarm_twist'+k,'hand'+k,'socket'+k
                rh=self.rot(m,hand);rt=self.rot(m,fore)
                joint=angle(rt.T@rh)
                def center(n):
                    return self.rot(n,hand)@self.d['centers'][i]+n[idx(hand),:,3]
                distance=np.linalg.norm(center(m)-point(m,sock))
                axiserr=np.degrees(np.arccos(np.clip((rh@glove_axis(s,k))@(self.rot(m,sock)@shaft(s)),-1.,1.)))
                arm_length_err=max(abs(np.linalg.norm(point(m,a+k)-point(m,b+k))-
                    np.linalg.norm(self.h[idx(a+k)]-self.h[idx(b+k)])) for a,b in [('upperarm','lowerarm'),('lowerarm','hand')])
                nextm=take[j+1]
                local=rt.T@rh
                nextlocal=self.rot(nextm,fore).T@self.rot(nextm,hand)
                diff=angle(local.T@nextlocal)
                mlist.append([joint,diff,distance,axiserr,arm_length_err])
            a=np.array(mlist)
            rows[k[1:]]=dict(peak_frame=int(a[:,0].argmax()+1),peak_joint_deg=float(a[:,0].max()),
                avg_joint_deg=float(a[:,0].mean()),peak_change_deg_per_frame=float(a[:,1].max()),
                max_socket_center_error_cm=float(a[:,2].max()),max_grip_axis_error_deg=float(a[:,3].max()),
                max_length_error_cm=float(a[:,4].max()),joint_degrees=a[:,0].round(3).tolist())
        return rows
def build(source,target,log):
    d=dict(np.load(source))
    solve=Relieve(d)
    take,vals=solve.revisited()
    before=solve.metrics(d['Run']);after=solve.metrics(take)
    unchanged=[n for i,n in enumerate(solve.names) if np.array_equal(d['Run'][:,i],take[:,i])]
    logdata=dict(clip='Run',frame_rate=60,frame_count=len(take)-1,units='cm',first_frame=1,
        definition='Magnitude of local rotation relative to bind between lowerarm_twist and hand. All 48 unique frames.',
        original=before,adjusted=after,untouched_bones=unchanged,
        pitch_delta_range_deg=[float(vals[:,4].min()),float(vals[:,4].max())],
        hinge_delta_deg=max(float(np.degrees(Rot.from_matrix(
            (solve.rot(old,'lever_l').T@solve.rot(old,'lever_r')).T@(solve.rot(new,'lever_l').T@solve.rot(new,'lever_r'))).magnitude())) for old,new in zip(d['Run'],take)),
        identical_loop_ends=bool(np.array_equal(take[0],take[-1])))
    log.write_text(json.dumps(logdata,ensure_ascii=False,indent=2),encoding='utf8')
    for side in after:print(side,{k:v for k,v in after[side].items() if k!='joint_degrees'})
    d['Run']=take
    np.savez(target,**d)
if __name__=='__main__':
    build(*map(Path,sys.argv[1:4]))
