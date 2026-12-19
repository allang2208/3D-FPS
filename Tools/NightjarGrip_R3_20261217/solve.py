"""N9 R3 pose-space correctives. Actions, props, visibility, camera and hand mesh are read from R2."""
from library import *
from scipy.ndimage import gaussian_filter1d
from functools import lru_cache
import math
def bone_set(name,side):
    return [index[f'{name}_0{j}_{side}'] for j in (1,2,3)]
def interpolate(a,b,x):
    return a+(b-a)*x
def blend_R(a,b,x):
    return turn(a,b,x)
def window(f,a,b,c,d):
    return smooth(a,b,f)*(1.-smooth(c,d,f))
def swing(M,direction):
    return between(M[:,:,1],direction)@M
def rel(frame,b):
    return inv(frame)[:,None]@b
@lru_cache(None)
def sand():
    # The accepted DE-50X R12 idle is retained from R7. Both V9 rigs share this neutral reference.
    take=np.load(work.parent/'DE50X_Set_R7_20261217/idle/motion.npz')
    de=inv(take['m'][0,0])@take['bones'][0]
    de[:,:3,3]-=np.array([-.11,38.95,-10.08])
    a=oldclip('idle')
    idle=inv(a['actors'][0,0])@a['bones'][0]
    return de,idle
def support(a):
    # Transfer the support arm's inward offset in the weapon frame, with independent elbow falloff.
    b=a['bones'];gun=a['actors'][:,0];de,base=sand()
    g=np.clip(a['grip'][:,0].astype('d'),0.,1.)
    wrist=index['hand_l']
    x=inv(gun)@b[:,wrist]
    weight=smooth(.03,.96,g)*(1.-smooth(.50,3.75,norm(x[:,:3,3]-base[wrist,:3,3])))
    # Interpolate on planted contact rather than applying a new pose at a hard action cut.
    weight=gaussian_filter1d(weight,1.35,mode='nearest')
    active=weight>1.e-6
    if not active.any():return
    s=weight[active]
    R=gun[active,:3,:3]
    delta=de[:,:3,3]-base[:,:3,3]
    off=delta[wrist]*[.92,.47,.68]
    for k,j in index.items():
        if not k.endswith('_l') or k.startswith('clavicle'):continue
        if k=='lowerarm_l':adjust=delta[j]*[.235,.092,.105]
        elif k=='lowerarm_twist_02_l':adjust=delta[j]*[.224,.115,.12]
        elif k=='lowerarm_twist_01_l':adjust=delta[j]*[.236,.13,.13]
        elif k.startswith('upperarm'):adjust=delta[j]*.055
        elif k=='hand_l':adjust=off
        else:
            # Adopt the fitted R7 finger fans in local space, then return the N9 offsets for the narrower frame.
            ismeta='metacarpal' in k
            correction={'thumb':[-.21,.01,.15],'index':[.045,.76,-.325],'middle':[.025,.77,-.197],'ring':[.025,.68,-.075],'pinky':[.055,.61,-.098]}[k.split('_')[0]]
            adjust=delta[j]+np.array(correction)
            if ismeta:adjust=adjust*.69+off*.31
            rot=de[j,:3,:3]@base[j,:3,:3].T
            partial=blend_R(np.broadcast_to(np.eye(3),R.shape),np.broadcast_to(rot,R.shape),s*(.78 if ismeta else 1.))
            b[active,j,:3,:3]=R@partial@R.transpose(0,2,1)@b[active,j,:3,:3]
        if k=='hand_l':
            aim=de[j,:3,:3]@base[j,:3,:3].T
            b[active,j,:3,:3]=R@blend_R(np.broadcast_to(np.eye(3),R.shape),np.broadcast_to(aim,R.shape),s*.64)@R.transpose(0,2,1)@b[active,j,:3,:3]
        b[active,j,:3,3]+=mv(R,adjust)*s[:,None]
    for digit in ['index','middle','ring','pinky','thumb']:
        # Propagate only rotations through the phalanges, with the accepted V9 lengths.
        cols=bone_set(digit,'l')
        for v0,v1 in zip(cols,cols[1:]):
            vec=b[active,v1,:3,3]-b[active,v0,:3,3]
            axis=unit(vec)
            target=b[active,v0,:3,3]+axis*norm(bind[v1,:3,3]-bind[v0,:3,3])
            b[active,v1,:3,3]=interpolate(b[active,v1,:3,3],target,s[:,None])
            u=b[active,v0,:3,:3]
            b[active,v0,:3,:3]=blend_R(u,swing(u,axis),s)
    # Wrist motion changes the twist line. Transport the roll from the existing pose.
    for k,dest in [('upperarm_l','lowerarm_l'),('lowerarm_l','hand_l')]:
        j=index[k];goal=unit(b[active,index[dest],:3,3]-b[active,j,:3,3])
        old=b[active,j,:3,:3]
        r=between(old[:,:,1],goal)
        rr=blend_R(np.broadcast_to(np.eye(3),r.shape),r,.42*s)
        b[active,j,:3,:3]=rr@old
        for suf in ('_twist_01_l','_twist_02_l'):
            m=index[k[:-2]+suf];b[active,m,:3,:3]=rr@b[active,m,:3,:3]
def guard(a,k):
    # Both inspections have the same flourish, offset by 10 native samples.
    # Use each take's own stable hand poses bracketing the release. No locked world-space frames.
    b=a['bones'];gun=a['actors'][:,0]
    f=np.arange(len(b));off=-20 if 'empty' in k else 0
    u=f-off
    env=window(u,88,108,156,177)
    qa,qb=90+off,180+off
    for digit,limit in [('ring',.075),('pinky',.060)]:
        bones3=bone_set(digit,'r');meta_j=index[digit+'_metacarpal_r']
        X=rel(gun,b[:,[meta_j]+bones3]);Y=X.copy()
        q=smooth(qa,qb,f);fac=env*(1.-limit)
        for j in range(4):
            lo=np.broadcast_to(X[qa,j,:3,:3],(len(f),3,3));hi=np.broadcast_to(X[qb,j,:3,:3],lo.shape)
            dst=blend_R(lo,hi,q)
            Y[:,j,:3,:3]=blend_R(X[:,j,:3,:3],dst,fac)
            p=interpolate(X[qa,j,:3,3],X[qb,j,:3,3],q[:,None])
            Y[:,j,:3,3]=interpolate(X[:,j,:3,3],p,fac[:,None])
        for j in [1,2]:
            # No interpolation of lengths. Roll is interpolated along the shortest arc.
            e=X[:,j+1,:3,3]-X[:,j,:3,3]
            edge=unit(Y[:,j+1,:3,3]-Y[:,j,:3,3])
            length=interpolate(norm(e),norm(bind[bones3[j],:3,3]-bind[bones3[j-1],:3,3]),env)
            Y[:,j+1,:3,3]=Y[:,j,:3,3]+edge*length[:,None]
            Y[:,j,:3,:3]=blend_R(Y[:,j,:3,:3],swing(Y[:,j,:3,:3],edge),env)
        ids=[meta_j]+bones3
        on=np.where(env>0)[0]
        b[np.ix_(on,ids)]=gun[on,None]@Y[on]
    # Preserve clearance in the curved position. Move the whole chain rather than one joint.
    spacing=window(u,68,82,202,222)
    for name,h in [('middle',.145),('ring',-.19),('pinky',-.177)]:
        for segment,j in enumerate(bone_set(name,'r')):
            b[:,j,:3,3]+=gun[:,:3,2]*(spacing*h)[:,None]
            if name=='ring':b[:,j,:3,3]-=gun[:,:3,0]*(spacing*.136)[:,None]
            if name=='pinky':b[:,j,:3,3]+=gun[:,:3,1]*(spacing*.102)[:,None]
def thumb(a,k,spot=(-1.32,-6.22,-5.24),bias=(-.25,-1.,1.),slack=.15,saddle=(0.,-.43,.44)):
    # Work in the moving magazine frame. Only the opposition phase is corrected, leaving the toss free.
    b=a['bones'];mag=a['actors'][:,9];allframes=np.arange(len(b))
    w=window(allframes,293,312,345,361);ids=np.where(w>0)[0]
    w=w[ids];j=bone_set('thumb','l');q=rel(mag[ids],b[np.ix_(ids,j)])
    base=q[:,0,:3,3];lens=norm(np.diff(q[:,:,:3,3],axis=1))
    L=np.column_stack([lens,np.full(len(ids),1.79)])
    zoff=-2.05 if 'xmag' in k else 0.
    target=np.broadcast_to(np.array([spot[0],spot[1]+.248*zoff,spot[2]+zoff]),base.shape).copy()
    # Keep both joints in a single opposition arc. Use the proximal pivot before straightening the chain.
    heel=np.broadcast_to(saddle,base.shape)
    vec=target-base-heel;u=unit(vec)
    shift=np.clip(norm(vec)-L.sum(1)+slack,0.,.78)
    anchor=base+heel+u*shift[:,None]
    dist=norm(target-anchor)
    pole=np.broadcast_to(np.array(bias),anchor.shape)
    v=unit(pole-u*np.sum(pole*u,axis=1)[:,None])
    lo=np.zeros(len(ids));hi=np.ones(len(ids))*1.36
    for step in range(22):
        ang=((lo+hi)/2)[:,None]*np.array([0.,.53,1.])
        r=(np.exp(1j*ang)*L).sum(1)
        ok=abs(r)>dist
        lo[ok]=ang[ok,-1];hi[~ok]=ang[~ok,-1]
    g=np.angle(r)[:,None]-ang
    goal=u[:,None]*np.cos(g)[:,:,None]+v[:,None]*np.sin(g)[:,:,None]
    res=q.copy();res[:,0,:3,3]+=w[:,None]*(heel+shift[:,None]*u)
    for s in range(3):
        start=q[:,s,:3,:3]
        R=swing(start,goal[:,s])
        res[:,s,:3,:3]=blend_R(start,R,w)
        if s<2:
            edge=unit(q[:,s+1,:3,3]-q[:,s,:3,3])
            axis=unit(interpolate(edge,goal[:,s],w[:,None]))
            res[:,s+1,:3,3]=res[:,s,:3,3]+axis*L[:,s,None]
    b[np.ix_(ids,j)]=mag[ids,None]@res
def pressure(a,k):
    # Solve the pad against the actual N9 left wall and sloped rear bevel.
    # Rotate the remaining chain around each hinge. Finger lengths are preserved.
    frames=np.arange(259,361)
    J=bone_set('thumb','l')
    mag=a['actors'][frames,9];b=a['bones'];X=rel(mag,b[frames])
    mask=wts[:,J].sum(1)>.23
    ids=np.flatnonzero(mask)
    local=np.full(len(mask),-1,int);local[ids]=np.arange(len(ids))
    tri=local[faces[mask[faces].all(1)]]
    edge=np.unique(np.sort(np.vstack([tri[:,[0,1]],tri[:,[1,2]],tri[:,[0,2]]]),axis=1),axis=0)
    points=ref[mask];weights=wts[mask];invbind=inv(bind)
    n=len(X);ii=np.arange(n)
    intensity=window(frames,259,272,355,360)
    press=window(frames,304,312,345,350)
    for it in range(7):
        matrix=(weights@(X@invbind)[:,:,:3].reshape(n,-1,12)).reshape(n,-1,3,4)
        v=mv(matrix[:,:,:,:3],points)+matrix[:,:,:,3]
        v=np.concatenate([v,(v[:,edge[:,0]]+v[:,edge[:,1]])*.5,(v[:,tri[:,0]]+v[:,tri[:,1]]+v[:,tri[:,2]])/3.],axis=1)
        a1=-v[:,:,0]-.759;a2=(-v[:,:,1]-4.108+.248*v[:,:,2])*.971
        sep=np.maximum(a1,a2)
        choose=sep.argmin(1);p=v[ii,choose]
        dot=smooth(-.12,.12,(a2-a1)[ii,choose])
        direction=unit(np.stack([dot-1,-dot,.248*dot],1))
        offset=sep[ii,choose]
        aim=.043-.021*press
        if 'xmag' in k and 'xmaglrg' not in k:aim+=.014
        offset=np.minimum(offset,aim)+np.maximum(0.,offset-aim)*press
        magnitude=np.clip(aim-offset,-.031,.194)*intensity
        delta=np.zeros((n,3))
        gradients=np.cross(p[:,None]-X[:,J][:,:,:3,3],direction[:,None])
        energy=np.array([.26,.76,.98])
        gain=magnitude/((np.sum(gradients**2,axis=2)*energy).sum(1)+1.25)
        for ordinal,j in enumerate(J):
            step=gradients[:,ordinal]*gain[:,None]*energy[ordinal]
            step=gaussian_filter1d(step,1.00,axis=0,mode='nearest')
            rot=Rotation.from_rotvec(step).as_matrix()
            pivot=X[:,j,:3,3].copy()
            for m in J[ordinal:]:
                X[:,m,:3,:3]=rot@X[:,m,:3,:3]
                X[:,m,:3,3]=pivot+mv(rot,X[:,m,:3,3]-pivot)
    b[np.ix_(frames,J)]=mag[:,None]@X[:,J]
def palm_clearance(a,k):
    # The web is partly weighted to the thumb root. Clear the lip as the taller prop rotates past it.
    if 'xmag' not in k:return
    frames=np.arange(232,315)
    depth=.385 if 'xmaglrg' in k else .23
    w=window(frames,232,243,299,314)
    direction=a['actors'][frames,9,:3,0]
    for name,j in index.items():
        if not name.endswith('_l'):continue
        part=.88 if name=='hand_l' else 1. if 'metacarpal' in name else .45 if 'thumb_' in name else .65 if name=='lowerarm_twist_01_l' else .24 if name=='lowerarm_twist_02_l' else .0
        if part:a['bones'][frames,j,:3,3]-=direction*(depth*part*w[:,None])
def corner(a):
    # During the turn from the side to the back edge the active support plane changes.
    # Sweep the distal pad and take the maximum projection over three samples to clear the corner.
    from scipy.ndimage import maximum_filter1d
    ix=np.arange(231,312)
    mag=a['actors'][ix,9];b=a['bones'];js=bone_set('thumb','l')
    h=rel(mag,b[ix]);n=len(h)
    keep=wts[:,js].sum(1)>.30
    surface=(wts[keep]@(h@inv(bind))[:,:,:3].reshape(n,-1,12)).reshape(n,-1,3,4)
    p=mv(surface[:,:,:,:3],ref[keep])+surface[:,:,:,3]
    overlap=np.where((p[:,:,1]-.248*p[:,:,2])>-4.157,p[:,:,0]+.795,0.)
    amount=gaussian_filter1d(maximum_filter1d(np.maximum(0.,overlap.max(1)),3),1.02)
    amount=np.minimum(amount,.32)*window(ix,231,241,301,311)
    h[:,js,0,3]-=amount[:,None]
    b[np.ix_(ix,js)]=mag[:,None]@h[:,js]
def corrected(key):
    a=oldclip(key)
    for n in ['bones','actors']:a[n]=a[n].astype('d')
    support(a)
    if key.startswith('inspect'):
        guard(a,key)
        if 'empty' in key:
            thumb(a,key)
            palm_clearance(a,key)
            pressure(a,key)
            corner(a)
    for n in ['bones','actors']:a[n]=a[n].astype('f')
    return a
if __name__=='__main__':
    import shutil
    for f in ['Bind.npz','Library.json','SoundEvents.json']:shutil.copy2(oldanim/f,out/f)
    shutil.copytree(oldanim/'Audio',out/'Audio',dirs_exist_ok=True)
    for k in (sys.argv[1:] or all_keys):
        np.savez(clips/(k+'.npz'),**corrected(k))
    print('Saved',len(sys.argv[1:] or all_keys),'pose tracks')
