"""Bake the moving catch into both clip variants. The pre-contact game rig stays dynamic."""
from catch import *
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'RightCast'))
from carry import tether
L=sum(mount['pitch_cm'])
def suspended(A,body,guard=False):
    P=[];R=[];dt=1./120.
    gap=np.clip(158.+A[0,0],60.,118.)
    cap=A[0]+[-gap,65.,-np.sqrt(166.7**2-gap**2-65**2)]
    center=cap+[0,0,-40];v=np.zeros(3);u=v.copy()
    wrist=loc(body,'hand_r');elbow=loc(body,'lowerarm_r')
    shoulder=loc(body,'upperarm_r')
    knuckle=grip(body)[0]
    def reject(p,beg,end,radius):
        d=end-beg
        vec=p-beg-d*np.clip(dot(p-beg,d)/max(.01,dot(d,d)),0.,1.)
        if norm(vec)>=radius:return np.zeros(3)
        return unit(vec+[-.4,.55,0])*(radius-norm(vec))
    for i in range(len(A)):
        for sub in range(2):
            h=A[max(0,i-1)]+(A[i]-A[max(0,i-1)])*(sub+1)*.5
            a0=cap.copy();p0=center.copy()
            cap+=v*(dt*np.exp(-4.6*dt))+[0.,0.,-980*dt*dt]
            center+=u*(dt*np.exp(-6.*dt))+[0.,0.,-980*dt*dt]
            for k in range(4):
                # A low guide on the outside of the pauldron stops the
                # massive handle from looping up and over the shoulder.
                cap[2]=min(cap[2],h[2]-70.)
                dist=cap-h
                cap=h+unit(dist)*min(norm(dist),166.7)
                clearance=max(60.,min(118.,158.+h[0]))
                cap[0]=min(cap[0],h[0]-clearance)
                cap[0]=max(cap[0],h[0]-150.)
                cap[2]=min(cap[2],h[2]-70.)
                cap[1:]=h[1:]+unit(cap[1:]-h[1:])*min(norm(cap[1:]-h[1:]),np.sqrt(166.7**2-(cap[0]-h[0])**2))
                axis=unit(cap-center)
                if axis[2]<.55:axis=np.r_[unit(axis[:2])*np.sqrt(1-.55**2),.55]
                d=cap-center-axis*40
                if k!=3:cap-=d*.36
                center=cap-axis*40
                center[2]=max(43.,center[2])
                if k<3:
                    for ratio in ((.40,.54,.68,.82) if guard else ()):
                        point=h+ratio*(cap-h)
                        def outside(start,end,r):
                            along=end-start
                            diff=point-start-along*np.clip(dot(point-start,along)/max(.01,dot(along,along)),0.,1.)
                            if norm(diff)>=r:return np.zeros(3)
                            return unit(diff+[-14.,22.,8.])*(r-norm(diff))
                        hit=outside(shoulder[i],elbow[i],45.)
                        fore=outside(elbow[i],wrist[i],37.)
                        cap+=(hit if norm(hit)>norm(fore) else fore)*.79/ratio
                    for factor in (1.,0.,-.84):
                        p=center+factor*(cap-center)
                        impulse=reject(p,elbow[i],wrist[i],36.)+reject(p,wrist[i],knuckle[i],34.)
                        if factor>0:
                            cap+=impulse
                        else:
                            center+=impulse/(1.-factor)
            v=(cap-a0)/dt;u=(center-p0)/dt
            if guard and i==0:v[:]=0;u[:]=0
            v*=min(1,1120/max(.01,norm(v)));u*=min(1,1160/max(.01,norm(u)))
        z=unit(cap-center)
        x=unit(np.cross([0.,-1.,0.],z))
        P.append(center.copy());R.append(np.stack([x,np.cross(z,x),z],1))
    return np.array(P),np.array(R)

def take(key):
    old,source,A,S=pre(key)
    body,X=solve(source,A)
    palmP,palmR=grip(body)
    f=np.arange(len(A))
    # Intercept the outgoing swing. Converge to a common clock before the
    # fingers wrap; the grip rotates into the same basis on the two throws.
    pos,rot=suspended(A[:199],body)
    gripP=palmP.copy();gripR=palmR.copy()
    i=f[:199];pin=A[i]
    h=pos+40*rot[:,:,2]-pin
    contact=palmP[198]+40.*palmR[198,:,2]-A[198]
    sweep=curve(i,[(167,-131,-54,-92),(178,-128,-85,-67),(185,-124,-93,-72),
        (188,-129,-91,-65),(191,-121,-102,-58),(195,-92,-119,-66),(198,*contact)])
    # Approach and contact occur on the same side of the stone. Match the
    # palm velocity on entry to the grip instead of freezing at the key.
    meet=palmP[i]+40.*palmR[i,:,2]-pin
    free=blend(h,unit(sweep)*166.,ramp(i,168,191))
    phase=ramp(i,194,198)
    v=blend(free,meet,phase)
    limit=(1.-phase)*166.5+phase*np.minimum(norm(meet),167.8)
    v=unit(v)*np.minimum(norm(v),limit)[:,None]
    first=np.repeat(palmR[198,None],len(i),axis=0)
    face=mix(first,palmR[i],ramp(i,192,198))
    gripR[i]=mix(rot,face,ramp(i,173,198))
    gripP[i]=pin+v-40*gripR[i,:,2]
    gripP[198:]=palmP[198:];gripR[198:]=palmR[198:]
    out={k:old[k].copy() for k in old.files}
    out.update(poses=collect(body),gripP=gripP,gripR=gripR)
    # Re-solve the mounted rings up to the established pull. The rigid
    # stone and all samples past the detachment remain untouched.
    _,_,links=tether(out['stoneP'][:236],out['stoneR'][:236],gripP[:236],gripR[:236],mount,235,0)
    fade=1-ramp(f[:236],228,235)
    for j in range(8):
        dst=out['links'][:236,j]
        dst[:,:3,3]=blend(dst[:,:3,3],links[:,j,:3,3],fade)
        dst[:,:3,:3]=mix(dst[:,:3,:3],links[:,j,:3,:3],fade)
    name='Cast' if key=='Change' else 'CastNear'
    dist=norm(gripP+40*gripR[:,:,2]-A)
    gap=norm(gripP-palmP)
    print(key,'frame / handle / eye span / palm offset')
    for i in (0,139,166,171,178,182,185,189,192,194,196,198,201,205,211,220,229,235):
        print(i,gripP[i].round().astype(int),round(dist[i],2),round(gap[i],2))
    np.save(b/(name+'.npy'),out['poses'])
    np.savez_compressed(b/(key+'.npz'),**out)
    if name=='Cast':
        tail=np.load(inputs/'Recovery.npz')
        np.savez_compressed(b/'Recovery.npz',**{k:np.concatenate((v,tail[k][len(v):])) for k,v in out.items()})
    return out,dict(max_center_error_cm=float(max(gap[198:235])),max_span_before_tear_cm=float(max(dist[:235])),
        pickup=198,grip=205,tear=235,grip_at_205_cm=palmP[205].tolist(),old_at_205_cm=old['gripP'][205].tolist())

def main():
    normal,stats=take('Change');near,other=take('Near')
    frame=range(173,206)
    C=np.array([[0.,-1.,0.],[-1.,0.,0.],[0.,0.,1.]])
    rows=['// V26. Local cm at 60 Hz, keyed only during the intercept.',
          'constexpr double CatchStart=173.;','constexpr double CatchContact=198.;']
    for key,take0 in [('Catch',normal),('CatchNear',near)]:
        rows.append('static const FTransform '+key+'Track[]={')
        for i in frame:
            p=C@take0['gripP'][i]-[0.,0.,124.15]
            q=Rot.from_matrix(C@take0['gripR'][i]@np.diag([1.,-1.,1.])).as_quat()
            rows.append('    FTransform(FQuat(%.9f,%.9f,%.9f,%.9f),FVector(%.6f,%.6f,%.6f)),'%tuple(np.r_[q,p]))
        rows.append('};')
    (b/'LoadbearerCatch.inl').write_text('\n'.join(rows)+'\n')
    (root/'Receipts/catch.json').write_text(json.dumps(dict(normal=stats,near=other),indent=2))
    timing=json.loads((b/'timing.json').read_text(encoding='utf8'))
    timing['tracks']=sorted([a for a in timing['tracks'] if not 178<=a[0]<216]+
        [[181,'右肩下沉'],[191,'迎向摆柄'],[198,'掌心接触'],[205,'拇指锁握'],[212,'承重提链']])
    (b/'timing.json').write_text(json.dumps(timing,indent=2,ensure_ascii=False),encoding='utf8')
if __name__=='__main__':main()
