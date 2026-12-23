"""Positive grip, hinge-limited arm, head and stone clearance, edge-first ground strike."""
from chop import *
from scipy.spatial import ConvexHull
from scipy.sparse import diags,eye,kron,vstack
from scipy.optimize import least_squares
from scipy.ndimage import gaussian_filter1d
raw=np.load(out/'axe.npz')['v']
rest=np.load(out/'rest.npy')
blade=axe[raw[:,1]>56.]
tail=axe[raw[:,1]<-37.]
cut=blade[ConvexHull(blade).vertices]
butt=tail[ConvexHull(tail).vertices]
def minimum(V,r):
    return (V@r[:,2,:].T).min(0)
def optimize():
    shoulder=position(m,'upperarm_r')
    cl=direction(m,'clavicle_r')
    head=position(m,'head')
    mask=head+mv(direction(m,'head'),[0,-17,-7])
    crown=position(m,'crown')
    stone=position(m,'stele')
    guide=guides()
    def penalty(q):
        u,v,s,e,w,h,g,R,axis,N=model(q)
        neutral=aim(mv(cl,u0),u)@cl
        twistU=np.degrees(twist(u,mv(neutral,N0),N))
        twistF=np.degrees(twist(v,N,mv(aim(mv(h,v0),v)@h,N0)))
        elbow=angle(u,v)
        bend=angle(v,mv(h,palm))
        dev=angle(s,v)-90
        gripEdge=R@rest[:,0]
        edge=g+axis*108+gripEdge*61
        hub=g+axis*108
        low=minimum(cut,R)+g[:,2]
        pommel=minimum(butt,R)+g[:,2]
        air=pulse(6,18,165,182)
        overhead=pulse(54,72,83,92)
        landing=pulse(89,95,105,116)
        rest_hold=pulse(96,98,106,110)
        turn=pulse(10,16,28,34)+pulse(149,155,167,173)
        extend=pulse(85,96,99,116)
        if heavy:
            overhead=pulse(58,71,80,86)
            landing=pulse(83,89,103,116)
            rest_hold=pulse(88,90,101,107)
            turn=pulse(6,14,33,42)+pulse(145,154,173,182)
            extend=pulse(78,87,90,104)
            air=pulse(3,10,174,189)
            # Support the heavy edge as the grip rolls; take its weight progressively.
            air*=1.-.94*turn

        clip=lambda x:np.maximum(x,0.)
        def gap(p,a,b):
            ab=b-a
            value=(dot(p-a,ab)/dot(ab,ab)).clip(0,1)
            return norm(p-a-value[:,None]*ab)
        return np.column_stack([
            (q-guide)/[13.,9.,14.,10.,8.,7.,8.],
            twistU/55.,clip(abs(twistU)-43.)/3.,
            twistF/89.,clip(abs(twistF)-99.)/3.,
            clip(40.-elbow)/3.,clip(elbow-111.)/2.,
            bend/35.,clip(bend-24.)/1.15,clip(np.abs(dev)-23.)/1.8,
            clip(air*7.-.28-low)*.50*(1-rest_hold),clip(air*6.-.28-pommel)*.79,
            (low-.15)*rest_hold*1.24,
            (edge[:,0]+2.)*landing/5.,(edge[:,1]+241.)*landing/17.,
            (hub[:,0]+5.)*landing/13.,q[:,5]*rest_hold/4.,
            clip(abs(gripEdge[:,0])-.19)*landing*15.,
            (g[:,1]+132.)*rest_hold/4.,(g[:,0]+59.)*rest_hold/6.,
            (elbow-57.)*extend/6.,(elbow-(70. if heavy else 86.))*overhead/8.,
            (e[:,1]-shoulder[:,1]+36.)*extend/12.,
            (e[:,2]-shoulder[:,2]-(56. if heavy else 18.))*overhead/8.,
            (e[:,2]-shoulder[:,2]+31.)*extend/9.,
            clip((418. if heavy else 345.)-g[:,2])*overhead/(6. if heavy else 15.),
            clip((512. if heavy else 404.)-hub[:,2])*overhead/(6. if heavy else 12.),
            clip(g[:,0]+(139. if heavy else 201.))*turn/4.,
            clip((63. if heavy else 90.)-g[:,2])*turn/5.,
            *(((low-1.35)*turn/3.,(hub[:,0]+247.)*turn/22.,
               clip(hub[:,2]-67.)*turn/6.,clip(np.abs(hub[:,0])-100.)*overhead/9.,
               clip(74.-gap(hub-axis*150.,mask,head))/2.,
               (e[:,1]-shoulder[:,1]+25.)*overhead/9.,
               (elbow-63.)*overhead/3.1,
               clip(abs(twistU)-41.)*pulse(60,67,87,90)/1.45,
               clip(abs(twistF)-96.)*pulse(60,67,87,90)/1.4,
               (edge[:,1]+232.)*rest_hold/3.,
               (edge[:,0]+4.)*rest_hold/3.,
               (low-29.)*(F==89)/2.5,
               (low-86.)*(F==88)/7.) if heavy else ()),
            clip(71.-norm(head-e))/1.5,clip(71.-gap(mask,e,w))/1.5,
            clip(66.-gap(mask,g-axis*70.,g+axis*125.))/1.5,
            clip(83.-gap(hub,stone,crown))/2.,
            clip(68.-gap(edge,stone,crown))/2.,
            clip(114.-norm(g[:,:2]))/4.,
            clip(65.-gap(g-axis*57.,position(m,'pelvis'),position(m,'chest')))/2.,
            clip(75.-gap(hub,position(m,'pelvis'),position(m,'chest')))/3.])
    size=guide.size
    d1=diags([-1.,1.],[0,7],shape=(size-7,size))
    d2=diags([1.,-2.,1.],[0,7,14],shape=(size-14,size))
    d3=diags([-1.,3.,-3.,1.],[0,7,14,21],shape=(size-21,size))
    jac=vstack([kron(eye(n),np.ones((penalty(guide).shape[1],7))),abs(d1),abs(d2),abs(d3)],format='csr')
    def residual(z):
        q=guide.ravel()+z
        return np.r_[penalty(q.reshape(n,7)).ravel(),.28*(d1@z),1.3*(d2@q),2.35*(d3@q)]
    result=least_squares(residual,np.zeros(size),jac_sparsity=jac,max_nfev=55,ftol=1.e-6,diff_step=1.e-5)
    q=gaussian_filter1d(result.x.reshape(n,7)+guide,.54,axis=0,mode='nearest')
    # Seat the edge via shoulder elevation. Preserve shaft angle, forearm, and wrist during the stop.
    u,_,_,_,_,_,g,R,_,_=model(q)
    height=g[:,2]-extent(R)
    correction=np.maximum(0.,.16-height)*pulse(8,14,168,178)
    correction+=np.minimum(0.,.16-height)*(pulse(89,90,101,106) if heavy else pulse(96,98,106,110))
    q[:,1]=np.degrees(np.arcsin((u[:,2]+correction/norm(L-U)).clip(-1.,1.)))
    return q
def apply(q):
    u,v,s,e,w,h,g,R,axis,N=model(q)
    cl=direction(m,'clavicle_r')
    high=aim(mv(cl,u0),u)@cl
    roll=twist(u,mv(high,N0),N)
    # Share axial roll with the hand; avoid imposing a longitudinal swing on the forearm.
    ru=spin(u,np.clip(.9*roll,-.72,.72))@high
    fore=aim(mv(h,v0),v)@h
    pf=twist(v,N,mv(fore,N0))
    rl=spin(v,-.16*np.clip(pf,-1.48,1.48))@fore
    m['upperarm_r']=put(ru,U,position(m,'upperarm_r'))
    m['lowerarm_r']=put(rl,L,e)
    m['hand_r']=put(h,W,w)
    for i,k in enumerate(fit['keys']):m[k]=m['hand_r']@flex[:,i]
    m['grip_r']=put(R,a['grip_r'],g)
def follow(hip,apron_lag=None,chain_lag=None):
    soft=curve([(0,0,0,0),(19,-1,2,5),(42,-5,-3,7),(65,6,3,4),(81,8,2,1),
        (95,-8,-3,-15),(103,-17,-5,-12),(115,-5,4,4),(142,-4,2,11),(167,1,-3,4),(192,0,0,0)])
    if heavy:soft=soft[np.rint(np.interp(F,[0,75,94,118,192],[0,75,103,120,192])).astype(int)]
    if apron_lag is not None:soft+=apron_lag
    for i,k in enumerate(['apron_01','apron_02']):
        a1=soft*(.45+.1*i)
        a1[:,0]-=np.maximum(0.,-hip[:,2])*(.81+i*.62)
        shift(k,a1)
    for i in range(1,6):
        k=f'chain_0{i}';p=spec[k][0]
        anchor=position(m,p)+mv(direction(m,p),a[k]-a[p])
        swing=curve([(0,0,0,0),(30,1,1,0),(53,-12,2,6),(75,-16,6,5),(90,-8,8,0),
             (103,18,-6,10),(115,-4,4,5),(131,7,9,-4),(160,2,-2,3),(192,0,0,0)])
        if heavy:swing=swing[np.rint(np.interp(F,[0,75,94,118,192],[0,75,103,120,192])).astype(int)]
        if chain_lag is not None:swing+=chain_lag
        orientation=rot(swing*(.44+.1*i))@base[k][:3,:3]
        v=orientation@(np.array(spec[k][2])-a[k])
        dst=v.copy();dst[:,2]=np.maximum(dst[:,2],(6 if i==5 else 10)-anchor[:,2])
        dst[:,:2]=unit(dst[:,:2])*np.sqrt(np.maximum(0,norm(v)**2-dst[:,2]**2))[:,None]
        m[k]=put(aim(v,dst)@orientation,a[k],anchor)
def finish():
    blend=np.maximum(smooth((10-F)/10),smooth((F-175)/17))
    if heavy:blend=np.maximum(smooth((6-F)/6),smooth((F-181)/11))
    source={k:v.copy() for k,v in m.items()}
    done=set()
    def one(k):
        if k in done:return
        parent=spec[k][0]
        if parent:
            one(parent)
            local=np.linalg.inv(source[parent])@source[k]
            goal=np.linalg.inv(base[parent])@base[k]
            R=interp(local[:,:3,:3],np.broadcast_to(goal[:3,:3],(n,3,3)),blend)
            p=(mv(local[:,:3,:3],a[k])+local[:,:3,3])*(1-blend[:,None])+(goal[:3,:3]@a[k]+goal[:3,3])*blend[:,None]
            m[k]=m[parent]@put(R,a[k],p)
        done.add(k)
    for k in names:one(k)
    return np.stack([m[k] for k in names],axis=1)
def strike_path(window=None,filename='LoadbearerChopArc.inl'):
    # This time +X is the actual advancing cutting edge. Include the blunt ferrule and edge hook.
    anchors=[]
    for y in [78.,108.,142.]:
        cloud=raw[np.abs(raw[:,1]-y)<5.]
        anchors.append(cloud[cloud[:,0].argmax()])
    local=np.array([[0,-54,0],[0,54,0],[0,108,0],*anchors])@rest.T
    data=[]
    first,last=window or ((85,91) if heavy else (93,99))
    for j in range(first,last+1):
        points=local@direction(m,'grip_r')[j].T+position(m,'grip_r')[j]
        data.append(points[:,[1,0,2]]*[-1,-1,1]-[0,0,124.15])
    lines=['// Generated by Tools/Monsters/Loadbearer/Chop/lower.py. Forehand edge, actor-space centimetres.',
           f'constexpr int32 FirstSample={first};', 'static const FVector Path[][6]={']
    for f in data:lines.append('    {'+', '.join('FVector(%.3f,%.3f,%.3f)'%tuple(pt) for pt in f)+'},')
    (out/filename).write_text('\n'.join(lines+['};','']))
    (out/'arc.json').write_text(json.dumps(np.round(data,3).tolist()))
    return first,last
if __name__=='__main__':
    hip=setup()
    q=optimize()
    np.save(out/'q.npy',q)
    report(q)
    apply(q)
    follow(hip)
    arr=finish()
    np.save(out/'Chop.npy',arr)
    first,last=strike_path()
    (out.parent/'Receipts/motion.json').write_text(json.dumps({'Chop':dict(frames=n,seconds=(n-1)/60,first=first,last=last)},indent=2))
