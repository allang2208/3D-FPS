"""Drive the fitted contact meshes on the revised entry rather than independent action clips."""
from measure import *
from skin import meshdata
dest=root/'Geometry';dest.mkdir(exist_ok=True)
_,_,ref,_,_=meshdata('skin')
l0=ref[5,:3,3]-ref[2,:3,3]
f0=m.unit(l0)
def finger_local(v,k,t):
    if data:
        a=np.array(data['data'][v][k])
        b=m.mat(m.mats(a[...,3:]),a[...,:3])
        y=b[:,10:].copy()
        for j in range(19):
            parent=3 if j in [0,4,8,11,15] else j+9
            y[:,j]=m.inv(b[:,parent])@y[:,j]
        q,p,hz=m.quat(y[:,:,:3,:3]),y[:,:,:3,3],120
    else:
        inds=[ix[n] for n in m.bones[6:25]]
        q0,p0=take(v,k);q,p,hz=q0[:,inds],p0[:,inds],60
    f=np.clip(t*hz,0,len(q)-1);a=f.astype(int);b=np.minimum(a+1,len(q)-1)
    return blend(q[a],q[b],f-a),p[a]+(p[b]-p[a])*(f-a)[:,None,None]
def fingers(v,t,stride,phase):
    q,p=finger_local(v,'sprint_loop',(.75+t)*(.70+.12*stride))
    a,b=finger_local(v,'super_sprint_in',t*1.08)
    c,d=finger_local(v,'super_sprint_loop',phase+t*(.62+.10*stride))
    w=m.smooth(0.,.28,t);r=m.smooth(.425,.60,t)
    z=blend(blend(q,a,w),c,r);p=p+(b-p)*w[:,None,None];p=p+(d-p)*r[:,None,None]
    return m.mats(z),p
def place(z,v,f,t,qs,ps):
    wrist=hand(v,f,z,t)
    b=np.zeros((len(t),27,4,4))
    b[:,5]=wrist
    pos=wrist[:,:3,3]
    g=pos-np.array([-19.,-16.,-37.]);g[:,1]=np.minimum(g[:,1],-12.);g=m.unit(g)
    motion=wrist[:,:3,:3]@ref[5,:3,:3].T
    fw=m.mv(motion,f0)
    dir=m.unit(fw+.46*(g-fw*(g*fw).sum(1)[:,None]))
    # Wrist skin underlap uses the distal twist helper.
    align=m.between(fw,dir)@motion
    for j in (2,3,4):
        b[:,j]=m.mat(align@ref[j,:3,:3],pos+m.mv(align,ref[j,:3,3]-ref[5,:3,3]))
    buf=(ROOT/'Source/FPSGAME/Weapons/ASH12SupportContacts.inl').read_text('utf8').split('// '+v+' '+f+'\n')[1]
    q=R.from_quat(np.array([[float(s.strip().rstrip('f'))for s in u.split(',')] for u in re.findall(r'FQuat\((.*?)\)',buf)[:40]])).as_matrix()
    dist=30.*m.smooth(0.,.38,1.08*t)
    for j in range(19):
        p=5 if j in [0,4,8,11,15] else 5+j
        mid=m.turn(q[1+j],q[21+j],m.smooth(.48,6.2,dist))
        b[:,j+6]=b[:,p]@m.mat(m.turn(mid,qs[:,j],m.smooth(10.,30.,dist)),ps[:,j])
    return b
for v in variants:
    raw,indices=rig(v,'idle')
    basis=m.inv(raw[0,indices['WPN_root']])@rail(raw[:1],indices)[0]
    stride,phase,t=[u.ravel() for u in np.meshgrid([.36,1.],[0.,.25],np.unique(np.r_[np.arange(73)/120,np.arange(10*3,29*3)/360]),indexing='ij')]
    z=simulate(v,t,stride,phase,False)
    qs,ps=fingers(v,t,stride,phase)
    for f in families:
        b=place(z,v,f,t,qs,ps)
        pose=m.inv(basis)@m.inv(z[:,8])[:,None]@b
        np.savez(dest/(v+'_'+f+'.npz'),poses=pose,keys=np.arange(len(t)))
    print('Oden contacts',v,flush=True)
