"""Bind Oden R1 to ASH-12. Distances in cm until the final UE hierarchy conversion."""
from common import *

TGT=OUT/'Tracks'
TGT.mkdir(exist_ok=True)
CAM_ORIGIN=take('OT','idle')['actors'][0,7,:3,3].astype('d')
LEFT=[i for i,n in enumerate(m.bones) if n.endswith('_l')]

def grip(v):
    take0=take(v,'idle')
    neutral=m.inv(take0['actors'][0,0].astype('d'))@take0['bones'][0].astype('d')
    params=json.loads((OUT/(v+'_fit.json')).read_text())['correction']
    return change(neutral,np.array(params))

def to_local(pose,parents):
    out=pose.copy()
    for j,p in enumerate(parents):
        if p>=0:out[:,j]=np.linalg.inv(pose[:,p])@pose[:,j]
    return out
def transplant(dst,k,goal,weight):
    # Exact component-space wrist, two-bone reach and local interpolation
    # of the finger joints. Palm/finger links never interpolate in world space.
    if not np.any(weight):return dst
    base=m.inv(dst[:,H])[:,None]@dst
    dst=solve_arm_ik_bl(dst,'l',goal[:,H,:3,3],goal[:,H,:3,:3],weight)
    for i in F:
        j=m.bind_parents[i]
        rel=m.inv(base[:,j])@base[:,i]
        tgt=m.inv(goal[:,j])@goal[:,i]
        dst[:,i]=dst[:,j]@blend_mat4_seq(rel,tgt,weight)
    return dst

def place_hand(v,key,track,hold):
    pose=track['bones'].astype('d')
    body=track['actors'][:,0].astype('d')
    target=body[:,None]@hold
    L=len(pose); t=np.arange(L,dtype='d')
    # All three donor clips are taken from the installed game, including the
    # return stroke. No change to Oden's gun, right arm, camera or timebase.
    if key.startswith('super_sprint_'):
        d=PROBE['donors']['M4A1_'+key]
        data=np.array(d['poses'])
        assert len(data)==L and d['fps']==60
        for j in LEFT:
            s=data[:,d['names'].index(m.bones[j])]
            tf=F_FLIP@m.mat(R.from_quat(s[:,3:]).as_matrix(),s[:,:3])@F_FLIP
            tf[:,:3,3]+=CAM_ORIGIN
            tf[:,:3,:3]=tf[:,:3,:3]@R_CONV[j]
            pose[:,j]=tf
        if key=='super_sprint_loop':return pose
        # Ease off the new contact before the swing. Ease onto it only
        # during the last part of the donor's recatch.
        a=1.-quintic(t/14.) if key.endswith('_in') else quintic((t-25.)/16.)
        return transplant(pose,key,target,a)
    if key.startswith('grip_'):return pose
    if key=='inspect' or key.startswith('melee_'):
        # Keep the source hand free throughout inspection and regrasp.
        w=track['grip'][:,0].astype('d')
        w=quintic(np.clip((w-.05)/.85,0.,1.))
    else:
        w=np.ones(L)
    return transplant(pose,key,target,w)

def pack(local):
    pos=local[:,:,:3,3].astype('f')
    axes=local[:,:,:3,:3]
    scl=np.linalg.norm(axes,axis=2)
    q=R.from_matrix((axes/scl[:,:,None,:]).reshape(-1,3,3)).as_quat().reshape(*axes.shape[:2],4)
    q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(-1)<0.,-1.,1.),axis=0)[:,:,None]
    return pos,q.astype('f'),scl.astype('f')

def convert(v,key,rig,hold):
    names,idx,parents,Lref,Gref,_=rig
    track=take(v,key)
    h=place_hand(v,key,track,hold)
    a=track['actors'].astype('d')
    n=len(a)
    h[:,:,:3,3]-=CAM_ORIGIN
    a[:,:,:3,3]-=CAM_ORIGIN
    G=np.broadcast_to(Gref,(n,*Gref.shape)).copy()
    for j,bone in enumerate(m.bones):
        tf=h[:,j].copy()
        tf[:,:3,:3]=tf[:,:3,:3]@R_CONV_T[j]*100.
        G[:,idx[bone]]=F_FLIP@tf@F_FLIP
    # The source body is seated at its rear sight, not at WPN_root.
    # Use the same front/up basis as the actual modular mesh assembly.
    rear=Gref[idx['WPN_RearSight']]
    fwd=m.unit(Gref[idx['WPN_FrontSight']][:3,3]-rear[:3,3])
    right=m.unit(np.cross(rear[:3,2],fwd))
    up=m.unit(np.cross(fwd,right))
    rail=m.mat(np.stack([right,fwd,up],axis=1),rear[:3,3])
    # Reuse the real magazine socket. Both props have the same seated
    # transform; the switch occurs below the frame, also for longer shells.
    mag=a[:,5].copy()
    if key.startswith('reload'):
        vis=track['vis_mag']
        first_in=np.flatnonzero(vis[:,1])[0]
        last_out=np.flatnonzero(vis[:,0])[-1]
        mag[first_in:]=a[first_in:,6]
        if first_in>last_out+1:
            # Keep travel between the two stowed poses behind the near plane.
            mag[last_out+1:first_in,:3,3]=[0.,160.,-195.]
    parts={'WPN_root':a[:,0],'WPN_SOCKET_Magazine':mag,
           'WPN_ChargingHandle':a[:,1],'WPN_bolt':a[:,2],'WPN_Trigger':a[:,4]}
    for k in WPN_CHILD_BONES:
        if k in idx and k not in parts:parts[k]=a[:,0]
    for k,xf in parts.items():
        i=idx[k]
        G[:,i]=F_FLIP@xf@m.inv(rail)@Gref[i]
    # Keep donor roll for the swinging left arm, re-solving twist on the
    # two transition ends and on the newly fitted support pose.
    if key!='super_sprint_loop':
        relax_left_wrist_swivel_ue(G,idx,np.ones(n) if not key.startswith('super_sprint') else np.zeros(n))
        enforce_ue_arm_twist(G,idx,Gref,'l')
    enforce_ue_arm_twist(G,idx,Gref,'r')
    out=to_local(G,parents)
    return out

def save(folder,k,tracks):
    np.savez_compressed(folder/(k+'.npz'),pos=tracks[0],rot=tracks[1],scl=tracks[2],fps=np.array([60],dtype='i'))
if __name__=='__main__':
    catalog={}
    for v in ('OT','EX','RL'):
        folder=TGT/v;folder.mkdir(exist_ok=True)
        hold=grip(v);rig=load_skel_ref(v)
        records=json.loads((SOURCE/v/'Library.json').read_text('utf8'))['library']
        keys=[]
        for row in records:
            k=row['name']
            local=convert(v,k,rig,hold)
            if k=='idle':idle=local[0]
            save(folder,k,pack(local))
            keys.append(k)
        for fam in ('angled','vertical','canted','prism'):
            k='ref_'+fam
            save(folder,k,build_foregrip_ref_clip(v,fam,idle,rig))
            keys.append(k)
        catalog[v]=dict(mesh=PROBE['meshes'][v]['mesh'],bones=rig[0],clips=keys)
        print('ODEN_CONVERT',v,len(keys),flush=True)
    (OUT/'catalog.json').write_text(json.dumps(catalog,indent=2),'utf8')
    export_camera_inl()
