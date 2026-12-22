"""R9. A single vessel carries two solved hands. Exported actions are rooted at the floor."""
from score import *
from perform import position,names,sides
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d
from math import radians
def around(axis,rad):return Rotation.from_rotvec(unit(axis)*rad).as_matrix()
def partial(R,r,u):return blend(R,r,u)
def bind_body(label,t,angles):
    shift,pelvis,back,skull,parts,up,lead=pose(label,t)
    hip=offset+shift
    trunk=xyz(*back);headDelta=xyz(*skull)
    R={'root':I}
    for n,q in [('pelvis',pelvis),('spine_01',blend(pelvis,trunk,.46)),('spine_02',blend(pelvis,trunk,.77)),
            ('spine_03',trunk),('neck_01',blend(trunk,headDelta,.63)),('head',headDelta)]:
        R[n]=q@base_rot[n]
    for s,side in sides.items():
        ankle,tf=feet(label,t,s)
        f='thigh'+side;g='calf'+side;start=position(f,R,hip)
        v=ankle-start
        if np.linalg.norm(v)>norm(f)+norm(g)-1.:
            hip[2]-=np.linalg.norm(v)-norm(f)-norm(g)+1.25
    for s,side in sides.items():
        ankle,tf=feet(label,t,s)
        f='thigh'+side;g='calf'+side;start=position(f,R,hip)
        footdir=tf@np.array([0,-1.,0.]);pole=unit(.25*(pelvis@[.1*s,-1.,0])+footdir*.75)
        knee=ik(start,ankle,pole,norm(f),norm(g))
        R[f]=fk_frame(f,knee-start,pole);R[g]=fk_frame(g,ankle-knee,pole)
        R['knee_flex'+side]=blend(R[f],R[g],.5)
        R['foot'+side]=tf;R['ball'+side]=tf@xyz(-min(20.,max(0.,math.degrees(math.asin(tf[2,1])))))
        R['skirt_01'+side]=blend(R[f],R[g],.72)
        R['skirt_02'+side]=blend(R['skirt_01'+side],I,.55)
        R['clavicle'+side]=trunk@base_rot['clavicle'+side]@xyz(-up*7,-s*up*16,-s*lead*8.)
    # Grip and shoulder centres, not the prop origin, determine the reachable envelope.
    x,reach,height,tilt,bank,yaw=parts
    cr=xyz(tilt,bank,yaw)@held[:,:3]
    chest=position('spine_03',R,hip)
    neutral=held[:,3]-position('spine_03',base_rot,offset)
    cup=chest+xyz(0,0,yaw)@(neutral+[x,-reach,height])
    for j in range(10):
        for side in sides.values():
            ua='upperarm'+side;la='lowerarm'+side
            reachv=cup+cr@grips[side]['position']-position(ua,R,hip)
            cup-=unit(reachv)*max(0.,np.linalg.norm(reachv)-(norm(ua)+norm(la)-13.))
    for s,side in sides.items():
        ua='upperarm'+side;la='lowerarm'+side;ha='hand'+side
        shoulder=position(ua,R,hip);gr=grips[side]
        wrist=cup+cr@gr['position']
        pole=xyz(0.,0.,.65*back[2]+.35*yaw)@[s*(.60+.38*up+.13*lead),.14+.34*up,-.94+.18*up]
        elbow=ik(shoulder,wrist,pole,norm(ua),norm(la))
        U=elbow-shoulder;L=wrist-elbow
        R[ua]=fk_frame(ua,U,L);hand=cr@gr['rotation'];R[ha]=hand
        baseplane=fk_frame(la,L,-U);goal=turn(hand@axis(la),L)@hand
        angle=np.dot(Rotation.from_matrix(goal@baseplane.T).as_rotvec(),unit(L))
        if side in angles:angle+=math.tau*round((angles[side]-angle)/math.tau)
        angles[side]=angle
        angle=np.clip(angle,-2.92,2.92)
        R[la]=around(L,.40*angle)@baseplane
        R['elbow_flex'+side]=blend(R[ua],R[la],.5)
        R['lowerarm_twist_01'+side]=around(L,.64*angle)@baseplane
        R['lowerarm_twist_02'+side]=around(L,.91*angle)@baseplane
        for key,m in gr['digits'].items():R[key]=cr@m
    return (R,hip,0.,(up,back[2],lead)),np.column_stack([cr,cup])
def secondary(label,seq,travel):
    # Integrate the trailing chains in stage space, moving pins with the body. Foot motion and
    # the preview's ground sweep are inputs to the inertial solve, but do not enter the FBX root.
    chainset=[
     (['veil_01','veil_02','veil_03'],'veil',15.,.78,74.),
     (['mantle_01','mantle_02'],'mantle',19.,.90,64.),
     (['train_01','train_02','train_03'],'train',12.5,.83,26.),
     (['sleeve_01_l','sleeve_02_l','sleeve_03_l'],'sleeve',17.5,.71,61.),
     (['sleeve_01_r','sleeve_02_r','sleeve_03_r'],'sleeve',17.5,.71,61.),
     (['skirt_01_l','skirt_02_l'],'skirt',21.,.91,61.),(['skirt_01_r','skirt_02_r'],'skirt',21.,.91,61.),
     (['bail','reliquary'],'pendant',29.,.72,36.),(['cord_01'],'pendant',23.,.77,31.),(['cord_02'],'pendant',24.,.75,31.)]
    cyclic=label=='Stun';samples=len(seq);pre=1 if cyclic else 0
    for chain,cat,omega,damping,floor in chainset:
        # Undeformed segment vectors and pose-space tethers.
        dirs=np.array([np.array(sk[n]['tail'])-head(n) for n in chain]);length=np.linalg.norm(dirs,axis=1)
        targets=[];pins=[]
        for i,(R,hip,loss,sway) in enumerate(seq):
            pins.append(position(chain[0],R,hip)+travel[i])
            raise_up,angle,lead=sway
            M=[]
            for j,n in enumerate(chain):
                if cat=='skirt':q=R[n]
                elif cat=='sleeve':
                    side=1 if n.endswith('_l') else -1
                    q=xyz(4.*lead+6.*raise_up,-side*raise_up*10.,angle*(.87-.09*j))@base_rot[n]
                elif cat=='train':
                    q=xyz(0,0,angle*(.29-.11*j))@base_rot[n]
                elif cat=='pendant':
                    parent='spine_03' if n in ('bail','reliquary') else 'spine_02'
                    q=R[parent]@base_rot[parent].T@base_rot[n]
                else:
                    q=blend(base_rot[n],R['spine_03']@base_rot['spine_03'].T@base_rot[n],.82-.12*j)
                M.append(q)
            targets.append(np.array(M))
        pins=np.array(pins);targets=np.array(targets)
        goal=np.einsum('tnij,nj->tni',targets,dirs)
        pos=pins[0]+np.cumsum(goal[0],axis=0);vel=np.zeros_like(pos)
        def advance(i,prior):
            nonlocal pos,vel
            # XPBD-style length projection and a frictional water/ground plane at 480 Hz.
            for step in range(1,9):
                k=step*.125
                pin=pins[prior]*(1.-k)+pins[i]*k
                desired=goal[prior]*(1-k)+goal[i]*k
                old=pos.copy()
                parent=pin.copy()
                for j in range(len(chain)):
                    H=omega*(1.-.108*j)
                    drive=(parent+desired[j]-pos[j])*H*H-vel[j]*(2.*damping*H)
                    drive[2]-=9810.*(.5 if cat!='pendant' else .28)
                    vel[j]+=drive/480.
                    q=pos[j]+vel[j]/480.-parent
                    # Constrain departure from the attachment direction to avoid flips on sudden impacts.
                    den=max(1.e-7,np.linalg.norm(q));q*=length[j]/den
                    dot=np.dot(q,desired[j])/length[j]**2
                    bound=.94 if cat in ('skirt','pendant') else .77 if cat=='train' else .55
                    if dot<bound:
                        tangent=q-dot*desired[j]
                        q=bound*desired[j]+unit(tangent)*(length[j]*np.sqrt(1-bound**2))
                    contact_z=floor
                    if cat=='train' and j==1:contact_z=104.
                    if cat=='train' and j==2:contact_z=91.
                    minZ=min(length[j]-.1,contact_z-parent[2])
                    if q[2]<minZ and cat!='pendant':
                        q[:2]=unit(q[:2])*math.sqrt(max(0.,length[j]**2-minZ**2))
                        q[2]=minZ
                    pos[j]=parent+q;parent=pos[j]
                vel=(pos-old)*480.
                vel[pos[:,2]<=floor+.2,:2]*=.65
        if cyclic:
            for i in range(1,samples):advance(i,i-1)
        for i,(R,hip,loss,sway) in enumerate(seq):
            if i:advance(i,i-1)
            parent=pins[i]
            if not cyclic and label!='Death':
                mix=ease(0,4,i)*(1.-ease(samples-19,samples-1,i))
            else:mix=1. if cyclic else ease(0,10,i)
            for j,n in enumerate(chain):
                r=turn(goal[i,j],pos[j]-parent)@targets[i,j]
                if cat=='train' and j==2:
                    a=math.degrees(math.atan2(pos[j][0]-parent[0],pos[j][1]-parent[1]))
                    sway=np.clip(-a-20.,-17.,17.)
                    r=xyz(1.8,0.,sway)
                R[n]=blend(targets[i,j],r,mix);parent=pos[j]
        if cyclic:
            for n in chain:seq[-1][0][n]=seq[0][0][n].copy()


def reservoir(label,poses):
    # Reduced free-surface model. Angular lag and horizontal vessel acceleration
    # deflect the surface. The lowest rim bounds the retained volume under tilt.
    n=len(poses);p=poses[:,:,3]+poses[:,:,:3]@[0,0,286.]
    force=gaussian_filter1d(p,.036*60,order=2,axis=0,mode='nearest')*3.6
    slope=np.zeros(2);vel=np.zeros(2);depth=0.;result=[];extra=0.
    for i in range(n):
        m=poses[i,:,:3]
        local=m.T@(force[i]+[0.,0.,9810.])
        target=-local[:2]/max(4200.,local[2])
        target*=min(1.,.64/max(1.e-6,np.linalg.norm(target)))
        for _ in range(8):
            vel+=((target-slope)*17.8**2-vel*8.6)/480.
            slope+=vel/480.
        tilt=math.acos(np.clip(m[2,2],-1,1))
        excursion=np.linalg.norm(slope)
        if label=='Drive':extra=curve(i,(0,0),(29,1),(36,16),(46,36),(57,30),(82,0))[0]
        if label=='Crescent':extra=curve(i,(0,0),(44,5),(52,38),(64,95),(75,87),(88,70),(105,19),(122,0))[0]
        if label=='Votive':extra=curve(i,(0,0),(14,21),(33,31),(62,0),(96,0),(110,92),(131,101),(162,84),(186,64),(218,6),(233,0))[0]
        required=min(115.,max(extra,115.*min(tilt,.81)))
        depth+=min(1.,(.44 if required>depth else .094))*(required-depth)
        depth=max(depth,extra)
        amp=min(.47,(depth+6.)/151.)
        v=slope*min(1.,amp/max(.0001,excursion))
        radius=np.interp(depth,[0,12,37,62,86,107,124],[1.,.976,.941,.901,.838,.767,.686])
        phi=turn([0.,0.,1.],[-v[0],-v[1],1.])
        result.append((phi,depth,radius,excursion))
    return dict(water_R=np.array([q[0] for q in result]),water=np.array([q[1:] for q in result]))
def build(label):
    end=Clips[label]['length'];angles={};seq=[];cups=[]
    for t in range(end+1):
        pose0,cup=bind_body(label,t,angles)
        seq.append(pose0);cups.append(cup)
    # Use identical endpoints to the approved breathing pose. No transition pop.
    secondary(label,seq,np.zeros((end+1,3)))
    mats=[];offs=[];spaces={n:bonespace(n) for n in names}
    for i,(R,hip,_,__) in enumerate(seq):
        body=[]
        for n in names:
            parent=R.get(sk[n]['parent'],I)
            if n not in R:R[n]=parent
            b=spaces[n];body.append(b.T@parent.T@R[n]@b)
        a=ease(0,5,i)*(1-ease(end-7,end,i))
        if a<1:
            body=[blend(old,new,a) for old,new in zip(idle['body'][0],body)]
        mats.append(body);offs.append(hip)
    cups=np.array(cups);liquid=reservoir(label,cups)
    np.savez_compressed(A/(label+'.npz'),body=mats,offset=offs,names=names,cup=cups,**liquid)
    print(label,'source frames',end,'cup positions at cues (mm)',[cups[t,:,3].round().astype(int).tolist() for t,_ in Clips[label]['stages']],flush=True)
if __name__=='__main__':
    (A/'Attacks.json').write_text(json.dumps(dict(source='Attacks_R8',fps=60,character='DrownedNun',unit='mm',axis='-Y forward, +Z up',root_motion=False,
        timings='zero-based source frames. Contact suggestions only. No game damage events.',motion_table=Clips),indent=2,ensure_ascii=False),encoding='utf-8')
    for label in (sys.argv[1:] or ("Crescent","Votive")):build(label)
