"""NIGHTJAR N9 R4. Use the original project's R2 wrist line and the take's own joint endpoints."""
from sourcefit import *
from scipy.ndimage import gaussian_filter1d
from functools import lru_cache
def chain(digit,side):
    return [index[digit+'_0%d_'%j+side] for j in range(1,4)]
def win(f,u,v,w,x):
    return smooth(u,v,f)*(1.-smooth(w,x,f))
def lerp(a,b,t):
    return a+(b-a)*t
def pivot(r,axis):
    return between(r[:,:,1],unit(axis))@r
def blend(a,b,t):
    r=a.copy()
    for j in range(a.shape[1]):
        r[:,j,:3,:3]=turn(a[:,j,:3,:3],b[:,j,:3,:3],t)
        r[:,j,:3,3]=lerp(a[:,j,:3,3],b[:,j,:3,3],t[:,None])
    return r
leftids=[j for j,k in enumerate(bones) if k.endswith('_l')]
def hold(a):
    # Preserve R2 arm, palm heel, thumb and outer contour. Only ease the two buried finger contacts.
    b=a['bones'];gun=a['actors'][:,0]
    amt=gaussian_filter1d(smooth(.45,.98,a['grip'][:,0].astype('d')),1.2,mode='nearest')
    for typ,delta in [('thumb',[-.094,-.03,.012]),('index',[.031,.012,.149]),('middle',[.04,.14,-.036]),('ring',[.04,.135,-.068]),('pinky',[.04,.120,-.075])]:
        ids=chain(typ,'l')
        shift=mv(gun[:,:3,:3],np.array(delta))
        for j in ids:b[:,j,:3,3]+=shift*amt[:,None]
def aligned(data,digit,side,raw,damp=.18):
    # Use the distal *point*, not just the last bone axis. Preserve the two segment lengths.
    keys=chain(digit,side);d=data.copy()
    for z,j in enumerate(keys):
        if z<2:
            delta=data[:,z+1,:3,3]-data[:,z,:3,3]
            length=norm(delta)
            olddir=unit(delta)
        else:olddir=data[:,z,:3,1]
        direct=unit((1.-damp)*raw[:,z]+damp*olddir)
        d[:,z,:3,:3]=pivot(data[:,z,:3,:3],direct)
        if z<2:d[:,z+1,:3,3]=d[:,z,:3,3]+direct*length[:,None]
    return d
def enforce(a,b,t):
    # FK projection removes length changes during the blend.
    result=blend(a,b,t)
    for j in range(2):
        D=a[:,j+1,:3,3]-a[:,j,:3,3]
        D0=b[:,j+1,:3,3]-b[:,j,:3,3]
        edge=unit(lerp(unit(D),unit(D0),t[:,None]))
        result[:,j+1,:3,3]=result[:,j,:3,3]+edge*norm(D)[:,None]
        r=result[:,j,:3,:3]
        result[:,j,:3,:3]=turn(r,pivot(r,edge),t)
    return result
def trigger(a,key,src,dy=.19,dz=.77,curl=.29,tip=.17,drop=.146):
    # R3 correction on the other digits stays intact. Read the first two ray directions and the tip chord.
    F=np.arange(len(a['t']))
    env=win(F+(20 if 'empty' in key else 0),70,90,201,224)
    idx=np.where(env>0)[0];w=env[idx]
    js=chain('index','r');x=a['bones'];p=a['actors'][idx,0]
    b=inv(p)[:,None]@x[np.ix_(idx,js)]
    pt=np.stack([src['j_index_ri_'+str(i)][idx] for i in range(1,5)],1)
    pt=(inv(p)[:,None]@pt)[:,:,:3,3]
    traces=unit(np.diff(pt,axis=1))
    q=traces.copy()
    # The custom frame has a shallower shelf. Let the middle hinge lead and soften the end joint.
    q[:,0]=unit(traces[:,0]+[dy*.3,0,dz*.25])
    q[:,1]=unit(traces[:,1]+[.07,-.06,-drop])
    q[:,2]=unit(traces[:,2]*curl+unit(pt[:,3]-pt[:,1])*(1-curl)*.24+
                  (inv(p)@src['j_index_ri_3'][idx])[:,:3,0]*(.76-curl*.76)+[tip,0,-.18])
    result=aligned(b,'index','r',q,.12)
    out=enforce(b,result,w)
    x[np.ix_(idx,js)]=p[:,None]@out
def thumb(a,key,src,damp=.08,stem=.08,roll=0.,bias=(.14,.05,-.07),ratio=1.,pad=.15,rootmix=.13):
    # Read the separation from the active mag VTX triangles at every frame.
    tier='xmaglrg' if 'xmaglrg' in key else 'xmag' if 'xmag' in key else 'mag'
    trace=np.load(work/'Reference'/(tier+'_readout.npz'))
    d=trace['dist']
    frame=np.arange(len(d))
    mask=win(frame,285,296,351,362)
    influence=smooth(.18,1.72,d)*mask
    influence=gaussian_filter1d(influence,.83,mode='nearest')
    ids=np.arange(285,363)
    w=influence[ids]
    js=chain('thumb','l')
    mag=a['actors'][ids,9];b=a['bones']
    m0=inv(mag)[:,None]
    local=m0@b[np.ix_(ids,js)]
    full=m0@np.stack([src['j_thumb_le_'+str(i)][ids] for i in range(1,5)],1)
    marker=(full[:,:,:3,3])
    raw=unit(np.diff(marker,axis=1))
    # Local valve glove joints and the terminal marker are not interchangeable axes.
    valve=m0@np.stack([src['valvebiped.bip01_l_finger0'+n][ids] for n in ('','1','2')],1)
    for j in range(2):raw[:,j]=unit(lerp(raw[:,j],unit(valve[:,j+1,:3,3]-valve[:,j,:3,3]),stem))
    raw[:,2]=unit(ratio*raw[:,2]+(1.-ratio)*full[:,2,:3,0]+bias)
    target=aligned(local,'thumb','l',raw,damp)
    # Transfer the signed release of the original distal marker as well as the joint axis.
    target[:,:,:3,3]+=rootmix*(marker[:,0,:3]-local[:,0,:3,3])[:,None]
    direction=unit(marker[:,3]-target[:,2,:3,3])
    aim=unit(lerp(target[:,2,:3,1],direction,pad))
    target[:,2,:3,:3]=pivot(target[:,2,:3,:3],aim)
    if roll:
        target[:,2,:3,:3]=target[:,2,:3,:3]@Rotation.from_euler('y',roll,degrees=True).as_matrix()
    out=enforce(local,target,w)
    b[np.ix_(ids,js)]=mag[:,None]@out
def corrected(key,tr={},th={}):
    a=oldclip(key)
    for s in ('bones','actors'):a[s]=a[s].astype('d')
    if key.startswith('inspect'):
        src=samples(key)
        r=lastclip(key);z=r['bones'].astype('d')
        # Keep R3's closed grip and the clearance at lift, but drop its fixed contact target for release.
        right=[index[k] for k in bones if k.endswith('_r')]
        a['bones'][:,right]=z[:,right]
        if 'empty' in key:
            f=np.arange(len(a['t']))
            g=win(f,226,241,299,308)
            ii=np.flatnonzero(g>0)
            l=np.ix_(ii,leftids)
            a['bones'][l]=blend(a['bones'][l],z[l],g[ii])
            thumb(a,key,src,**th)
        trigger(a,key,src,**tr)
    hold(a)
    for s in ('bones','actors'):a[s]=a[s].astype('f')
    return a
if __name__=='__main__':
    import shutil
    for f in ['Bind.npz','Library.json','SoundEvents.json']:shutil.copy2(legacy/f,out/f)
    shutil.copytree(legacy/'Audio',out/'Audio',dirs_exist_ok=True)
    for k in (sys.argv[1:] or all_keys):np.savez(clips/(k+'.npz'),**corrected(k))
    print('R4 poses written',len(sys.argv[1:] or all_keys))
