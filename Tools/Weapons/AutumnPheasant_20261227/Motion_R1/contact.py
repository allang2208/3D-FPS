"""Left-hand contact pass on the project's V10 skin. Keep finger lengths; rotate individual joint chains."""
from takes import *
from scipy.ndimage import gaussian_filter1d
verts=np.load(WORK/'draw.npy')
verts=verts[verts[:,20]==3]
v=verts[np.unique(verts[:,:3],axis=0,return_index=True)[1]]
skin=np.c_[v[:,:3],np.ones(len(v))]
joint=v[:,12:16].astype('i')
weight=v[:,16:20]
tips=['index','middle','ring','pinky','thumb']
piv=np.stack([P_REF[UE_IDX[k]]*[.01,-.01,.01] for k in V9_BONES])
def deform(h):
    return ((h[joint]@skin[:,None,:,None])*weight[:,:,None,None]).sum(axis=1)[:,:3,0]
subset=joint[:,0]<27
skin=skin[subset];joint=joint[subset];weight=weight[subset]
def distances(points,bullet):
    local=(points-bullet[:3,3])@bullet[:3,:3]*1000
    along=local[:,0]
    radial=np.linalg.norm(local[:,1:],axis=1)
    d=radial-np.where(along< -14.6,10.,9.25)
    cap=np.maximum(-17.5-along,along-40.)
    return np.maximum(d,cap),local,d>cap
def adjustment(mat,target,idx,coef):
    return mat[:3,:3]@piv[idx]+mat[:3,3]
def turn(h,js,delta):
    for j,id in enumerate(js):
        a=h[id,:3,:3]@piv[id]+h[id,:3,3]
        r=Rotation.from_rotvec(delta[j]).as_matrix()
        h[js[j:],:3,:3]=r@h[js[j:],:3,:3]
        h[js[j:],:3,3]=(h[js[j:],:3,3]-a)@r.T+a
def point_cloud(world,x):
    return world[:3,:3]@x+world[:3,3]
def run(k):
    src=dict(np.load(TRACKS/(k+'.npz')))
    h0=src['hands'].astype('d')
    out=h0.copy();T=len(out)
    shells=src['rounds'].astype('d')
    start,release={'reload':(44,97),'reload_empty':(48,133),'reload_fast':(44,73),'reload_empty_fast':(42,78)}[k]
    cnt=2 if 'empty' in k else 1
    shifts=np.zeros((T,3))
    for f in range(start,release):
        p=deform(h0[f]);palm=np.isin(joint[:,0],[5,6,10,17,21])
        pal=p[palm]
        for _ in range(7):
            worst=0.;push=np.zeros(3)
            for bullet in shells[f,:cnt]:
                d,q,side=distances(pal+shifts[f],bullet)
                i=int(d.argmin())
                if d[i]<worst:
                    worst=d[i]
                    g=np.r_[0,q[i,1:]] if side[i] else np.r_[np.sign(q[i,0]-11.),0.,0.]
                    if d[i]<-3. and side[i]:
                        g[1:]=q[d<1.8,1:].mean(0)+q[:,1:].mean(0)*.28
                    push=bullet[:3,:3]@unit1(g)*min(4.,.30-d[i])*.001
            if worst==0.:break
            shifts[f]+=push
            shifts[f]*=min(1.,.012/(norm(shifts[f])+1.e-10))
    shifts[start-5:start]=shifts[start]
    shifts=gaussian_filter1d(shifts,1.25,axis=0)
    # Move palm with the lower arm's natural swivel, without rescaling the fingers.
    for f in range(T):
        h=out[f]
        ell=h[2,:3,:3]@piv[2]+h[2,:3,3]
        wrist=h[5,:3,:3]@piv[5]+h[5,:3,3]
        up=h[1,:3,:3]@piv[1]+h[1,:3,3]
        dst=wrist+shifts[f];u=unit1(dst-up)
        d=min(norm(dst-up),norm(ell-up)+norm(wrist-ell)-.00001)
        dst=up+u*d
        along=(norm(ell-up)**2-norm(wrist-ell)**2+d*d)/(2.*d)
        en=up+u*along+unit1(ell-up-np.dot(ell-up,u)*u)*math.sqrt(max(0.,norm(ell-up)**2-along**2))
        def change(indices,R,src,dest):
            h[indices,:3,:3]=R@h[indices,:3,:3]
            h[indices,:3,3]=(h[indices,:3,3]-src)@R.T+dest
        change([1,25,26],_turn(ell-up,en-up),up,up)
        change([2,3,4],_turn(wrist-ell,dst-en),ell,en)
        change(list(range(5,25)),np.eye(3),wrist,dst)
    pre=out.copy()
    stats={}
    xyz={f:deform(pre[f]) for f in range(start,release)}
    for key in tips:
        js=[V9_BIDX[f'{key}_0{i}_l'] for i in (1,2,3)]
        sel=[np.where(joint[:,0]==j)[0] for j in js]
        motions=np.zeros((T,3,3))
        for f in range(start,release):
            h=pre[f];parts=[xyz[f][q].copy() for q in sel]
            axes=np.stack([point_cloud(h[j],piv[j]) for j in js])
            turns=np.zeros((3,3))
            fingers=shells[f,:cnt]
            min0=min(distances(parts[-1],g)[0].min() for g in fingers)
            involved=min(distances(np.vstack(parts),g)[0].min() for g in fingers)
            if involved>5. and not (key=='thumb' and involved<16):continue
            for iteration in range(17):
                A=[];b=[]
                for q,targ in enumerate(fingers):
                    for seg,cloud in enumerate(parts):
                        d,lateral,side=distances(cloud,targ);z=int(np.argmin(d));gap=d[z]
                        # Hard exterior constraint, then light contact on the nearest finger pad.
                        pull=seg==2 and min0<6 and d.min()<5 and iteration<6
                        if key=='thumb' and seg==2 and min0<17 and q==cnt-1 and iteration<10:pull=True
                        if gap>.21 and not pull:continue
                        direction=lateral[z].copy()
                        if side[z]:
                            direction[0]=0
                            approx=lateral[:,1:].mean(0)
                            if gap< -4.5 and np.linalg.norm(approx)>1.8:direction[1:]=approx
                        else:direction=np.array([np.sign(direction[0]-11.),0.,0.])
                        normal=targ[:3,:3]@unit1(direction)
                        jac=np.cross((cloud[z]-axes)*1.e3,normal)
                        jac[seg+1:]=0
                        A.append(jac.flatten());b.append(np.clip(.4-gap,-1.9,2.85))
                if not A:break
                a=np.stack(A)
                scale=np.repeat([.85,1.,.78],3)
                u=(a*scale)
                change=(u.T@np.linalg.solve(u@u.T+np.eye(len(a))*15,np.array(b))*scale).reshape(3,3)*.82
                for m in range(3):
                    lim=(.32,.49,.43)[m]
                    v=turns[m]+change[m];v*=min(1.,lim/(np.linalg.norm(v)+1.e-9))
                    diff=v-turns[m];turns[m]=v
                    rr=Rotation.from_rotvec(diff).as_matrix();o=axes[m]
                    for n in range(m,3):parts[n]=(parts[n]-o)@rr.T+o
                    axes[m:]=(axes[m:]-o)@rr.T+o
            motions[f]=turns
        motions[start-5:start]=motions[start]
        motions=gaussian_filter1d(motions,1.40,axis=0)
        for f in range(T):
            if np.any(motions[f]):turn(out[f],js,motions[f])
    if k=='reload':
        # Pass the middle fingertip around the rim on one consistent side, avoiding a normal sign flip.
        from scipy.interpolate import PchipInterpolator
        js=[V9_BIDX[f'middle_0{i}_l'] for i in (1,2,3)]
        sel=joint[:,0]==js[-1]
        arc=PchipInterpolator([75,77,79,81,83,85,86,88],
            [[-18,15,19],[-19,16,18],[-23,5,24],[-23,-13,20],[-25,-22,11],[-21,-46,22],[-12,-53,37],[-11,-49,7]])
        for f in range(76,88):
            bullet=shells[f,0]
            target=point_cloud(bullet,arc(f)*.001)
            for attempt in range(6):
                h=out[f]
                tip=deform(h)[sel].mean(0)
                axes=np.stack([point_cloud(h[j],piv[j]) for j in js])
                jac=np.stack([np.cross((tip-axes)*1.e3,u).ravel() for u in np.eye(3)])
                d=(jac.T@np.linalg.solve(jac@jac.T+np.eye(3)*120,(target-tip)*1000)).reshape(3,3)
                turn(out[f],js,np.clip(d,-.095,.095))
    # Temporal correction in hand-local space for short residual intersections.
    for loop in range(3):
        pts={f:deform(out[f]) for f in range(start,release)}
        for digit in tips:
            js=[V9_BIDX[f'{digit}_0{i}_l'] for i in (1,2,3)]
            sel=[np.where(joint[:,0]==j)[0] for j in js]
            changes=np.zeros((T,3,3))
            for f in range(start,release):
                axes=np.stack([point_cloud(out[f,j],piv[j]) for j in js])
                rows=[];vals=[]
                for bullet in shells[f,:cnt]:
                    for idx,ix in enumerate(sel):
                        d,y,side=distances(pts[f][ix],bullet)
                        v=int(d.argmin())
                        if d[v]>-.32:continue
                        normal=np.r_[np.sign(y[v,0]-11.),0.,0.]
                        if side[v]:
                            direction=y[v,1:]
                            if d[v]<-6. and np.linalg.norm(y[:,1:].mean(0))>4:direction=y[:,1:].mean(0)
                            normal=np.r_[0.,direction]
                        jac=np.cross((pts[f][ix[v]]-axes)*1000,bullet[:3,:3]@unit1(normal))
                        jac[idx+1:]=0;rows.append(jac.ravel());vals.append(min(4.25,.1-d[v]))
                if rows:
                    mat=np.array(rows)
                    shift=(mat.T@np.linalg.solve(mat@mat.T+np.eye(len(rows))*36,vals)).reshape(3,3)
                    changes[f]=np.clip(shift,-.098,.098)
            changes[start-4:start]=changes[start]
            changes=gaussian_filter1d(changes,1.15,axis=0)
            for f in range(start-7,release+3):
                if np.any(changes[f]):turn(out[f],js,changes[f])
    for which,arr in [('start',h0),('corrected',out)]:
        depths=[]
        for f in range(start,release):
            pts=deform(arr[f]);finger=pts[(joint[:,0]>=5)&(joint[:,0]<25)]
            d=np.min([distances(finger,g)[0].min() for g in shells[f,:cnt]])
            depths.append(round(float(max(0,-d)),2))
        stats[which]=dict(average_mm=round(float(np.mean(depths)),3),peak_mm=max(depths))
    print(k,stats)
    src['hands']=out.astype('f')
    np.savez(TRACKS/(k+'.npz'),**src)
    return stats
def _turn(a,b):
    a=unit1(a);b=unit1(b);rot=np.cross(a,b);return Rotation.from_rotvec(unit1(rot)*np.arctan2(np.linalg.norm(rot),a@b)).as_matrix() if np.linalg.norm(rot)>1.e-9 else np.eye(3)
if __name__=='__main__':
    summary={k:run(k) for k in ('reload','reload_empty','reload_fast','reload_empty_fast')}
    (FINAL/'Grip.json').write_text(json.dumps(summary,indent=2))
