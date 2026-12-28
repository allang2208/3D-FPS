"""Evaluate 60 Hz candidate keys, with 8 load integration steps for every skeletal sample."""
import numpy as np
from direct import *
from scipy.spatial.transform import RotationSpline
from scipy.ndimage import gaussian_filter1d as filt
root=dst/'Candidates'
review=Path(os.environ['TIDE_REVIEW'])
human=['pelvis','thigh_l','thigh_r','spine_01','calf_l','calf_r','spine_03','foot_l','foot_r','spine_05','ball_l','ball_r',
    'neck_01','clavicle_l','clavicle_r','head','upperarm_l','upperarm_r','lowerarm_l','lowerarm_r','hand_l','hand_r']
joints=[index[k]for k in human]
def detail(path):
    # Residual motion through the interior of each generated segment, not scalar noise.
    clip=np.load(path)
    knots=clip['target_frames']
    result=np.zeros((144,22,3))
    for (start,count),a,b in zip(clip['segments'],knots,knots[1:]):
        gen=clip['joints3d'][start:start+count,:22,:][:,:,[0,2,1]]*100.
        t=np.linspace(0.,1.,b-a+1)
        seq=CubicSpline(np.linspace(0,1,count),gen,axis=0)(t)
        chord=seq[:1]+(seq[-1:]-seq[:1])*t[:,None,None]
        delta=(seq-chord)*np.sin(t*np.pi)[:,None,None]
        result[a:b+1]=delta
    return filt(result,1.7,axis=0,mode='nearest')
def applied(R,P):
    return np.concatenate([R,(P-np.einsum('fbjk,bk->fbj',R,rest))[:,:,:,None]],3)
def inertia(T):
    # The live solver is in the UE plugin. Use the same measured tabs, support
    # points and hero idle offset here in an independent offline preview solver.
    cfg=json.loads((garment/'Author/Carry.json').read_bytes())
    origin=np.array(cfg['centre']);tabs=np.array(cfg['rings'])-origin
    hip=T[:,index['pelvis']];rot=hip[:,:,:3]
    mid=rot@origin+hip[:,:,3]
    mount=[]
    for a in cfg['supports']:
        mount.append(sum((T[:,index[k],:,:3]@np.asarray(a['point'])+T[:,index[k],:,3])*weight for k,weight in a['weights']))
    mount=np.stack(mount,1);local=np.einsum('fji,fkj->fki',rot,mount-mid[:,None])
    restq=Rot.from_rotvec(np.deg2rad(case0[3:])).as_matrix()
    initial=(restq@tabs.T).T
    fixed=np.linalg.norm(local[0]-case0[:3]-initial,axis=1)
    cs=case0[:3].copy();angle=np.deg2rad(case0[3:]);vel=cs*0;spin=cs*0
    motion=[];values=[]
    prev=local[0];step=1./480.
    acceleration=filt(np.gradient(np.gradient(mid,axis=0),axis=0)*3600.,2.2,axis=0)
    for frame in range(len(T)):
        inertia=-rot[frame].T@acceleration[frame]
        base=case0[:3]+np.clip((local[frame]-local[0]).mean(0),-4.,4.)*.26
        gravity=rot[frame].T@np.array([0.,0.,-980.])
        for k in range(8):
            anchors=prev+(local[frame]-prev)*((k+1)/8.)
            # Damped rigid back support plus tension-only pulling at the two gates.
            lever=initial+np.cross((angle-np.deg2rad(case0[3:])),initial)
            pull=anchors-(lever+cs)
            length=np.linalg.norm(pull,axis=-1)
            forces=pull*(np.maximum(0.,length-fixed)*1300./np.maximum(.01,length))[:,None]
            force=forces.sum(0)+gravity+np.clip(inertia,-800.,800.)*.51
            inward=max(0.,-np.dot(cs-base,[.89879,.43837,0.]))
            force+=np.array([.89879,.43837,0.])*inward*2800.
            vel+=step*(force-421.*(cs-base)-43.*vel)
            cs+=vel*step
            cs=base+np.clip(cs-base,-2.45,2.45)
            torque=np.cross(lever,forces).sum(0)/65.
            spin+=step*(torque-(angle-np.deg2rad(case0[3:]))*640.-51.*spin)
            angle=np.clip(angle+spin*step,-.22,.22)
        prev=local[frame]
        A=rot[frame]@Rot.from_rotvec(angle).as_matrix()@rot[frame].T-np.eye(3)
        motion.append(np.c_[A,rot[frame]@cs-A@mid[frame]])
        values.append([*cs,*np.degrees(angle)])
    return np.asarray(motion),np.asarray(values)
def bake(i):
    name='Tide_v%02d'%(i+1)
    feedback=detail(root/(name+'_source.npz'))
    result=[actor(i,t,feedback) for t in range(144)]
    R,P,pinP,pad=map(np.array,zip(*result))
    # Filter in a local tangent frame to remove the wrist-speed spike when the
    # palm turns over the hood. Preserve fingertip registration on the clasp.
    for side in ('r','l'):
        j=index['hand_'+side];kids=descendants(j)
        key=Rot.from_matrix(R[:,j]).as_quat()
        for k in range(1,144):
            if key[k]@key[k-1]<0:key[k]*=-1.
        blurred=Rot.from_quat(filt(key,2.15,axis=0,mode='nearest')).as_matrix()
        weight=smooth(np.minimum(np.arange(144),np.arange(143,-1,-1))/7.)
        if side=='r':weight*=smooth((np.abs(np.arange(144)-42.)-2.)/6.)
        m=Rot.from_rotvec(Rot.from_matrix(blurred@R[:,j].transpose(0,2,1)).as_rotvec()*weight[:,None]).as_matrix()
        R[:,kids]=m[:,None]@R[:,kids]
        P[:,kids]=P[:,j,None,:]+(P[:,kids]-P[:,j,None,:])@m.transpose(0,2,1)
    pad=P[:,index['index_03_r']]+R[:,index['index_03_r']]@(tip-rest[index['index_03_r']])
    T=applied(R,P)
    sling,values=inertia(T)
    # One local key per bone, with continuous quaternion signs for the next stage.
    A=R@Rot.from_quat(np.array([q['tf'][3:7]for q in rig])).as_matrix()[None,:,:,:]
    ids=np.maximum(0,np.array(parent));pr=A[:,ids].transpose(0,1,3,2)
    rel=pr@A
    pos=np.einsum('fbjk,fbk->fbj',pr,P-P[:,ids])
    pos[:,0]=P[:,0];rel[:,0]=A[:,0]
    xyzw=Rot.from_matrix(rel.reshape(-1,3,3)).as_quat().reshape(144,-1,4)
    for k in range(1,144):
        bad=np.sum(xyzw[k]*xyzw[k-1],axis=1)<0
        xyzw[k,bad]*=-1.
    # Native UE axis order is preserved. Markers are fingertip pad, brooch and two sling gates.
    cfg=json.loads((garment/'Author/Carry.json').read_bytes())
    gate=np.array(cfg['rings'])
    rings=np.einsum('tij,kj->tki',T[:,index['pelvis']],np.c_[gate,np.ones(2)])
    rings+=np.einsum('tij,tkj->tki',sling[:,:,:3],rings)+sling[:,None,:,3]
    J=P[:,joints]
    markers=np.concatenate([J,pinP[:,None,:],pad[:,None,:],rings],axis=1)
    np.savez_compressed(root/(name+'.npz'),matrices=T.astype('f'),carry=sling.astype('f'),carry_params=values.astype('f'),
             positions=P.astype('f'),marker=markers.astype('f'),local_rotations_xyzw=xyzw.astype('f'),local_positions=pos.astype('f'),
             joint_names=names,parents=parent,fps=60,native_cm=True)
    a,b,*_=STEPS[i]
    planted=np.ones((144,2),bool);planted[a+1:b,0]=False
    feet=J[:,[7,8]]
    speed=np.linalg.norm(np.diff(feet[:,:,[0,1]],axis=0),axis=2)*60.
    stay=speed[planted[1:]&planted[:-1]]
    jerk=np.linalg.norm(np.diff(J,axis=0,n=3),axis=2)*60.**3*.01
    moves=np.linalg.norm(np.diff(J,axis=0),axis=2)
    measure=dict(id=i+1,name=NAMES[i],summary=STYLES[i],frames=144,fps=60,step_interval=[a,b],end_shift_cm=round(float(np.linalg.norm(J[-1,0,:2]-J[0,0,:2])),2),
           left_step_cm=round(float(np.linalg.norm(feet[-1,0,:2]-feet[0,0,:2])),1),contact_percent=round(float(planted.mean())*100.,1),
           held_slide_cm_s=round(float(stay.mean()),4),mean_jerk_m_s3=round(float(jerk.mean()),2),brooch_gap_mm=round(float(np.linalg.norm(pinP[42]-pad[42]))*10.,2),
           lowest_cm=round(float(J[0,0,2]-J[:,0,2].min()),2),wrist_peak_cm=round(float(J[:,21,2].max()),1),
           max_step_cm=round(float(moves.max()),2),peak_frame=int(moves.max(1).argmax()))
    print(measure,flush=True)
    return measure
if __name__=='__main__':
    metrics=[bake(i) for i in range(4)]
    for location in (review,dst):
        (location/'metrics.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2),'utf8')
        (location/'markers.json').write_text(json.dumps([np.load(root/('Tide_v%02d.npz'%i))['marker'].astype(float).round(3).tolist()for i in range(1,5)],separators=(',',':')),'utf8')
