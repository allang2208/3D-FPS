"""Mechanical seating from the actual receiver and grip triangle envelopes.
Local mm: +X out of lens, +Z into host. No change to any gun, hand pose, grip or effect."""
from geometry import *
from scipy.ndimage import minimum_filter,maximum_filter
from routing import issue
import re,time
fitted=batch/'Fitted';fitted.mkdir(exist_ok=True)
stock=dict(np.load(batch/'stock0.npz'))
p0=stock['p'];f0=stock['f']
casting=Ray(p0,f0)
def scale_geometry(geom,s):return (geom[0]/s,geom[1])
def clip(pair):
    v,f=pair
    if not len(f):return pair
    p=v[f]
    mask=np.all((p.min(1)<[32,43,140])&(p.max(1)>[-124,-43,-55]),axis=1)
    return v,f[mask]
def grid(a,b,step):return np.arange(a,b+.0001,step)
def footprint(step):
    x=grid(-88,0,step);y=grid(-16,16,step)
    depth=casting(x[None,:],y[:,None],start=44,sign=-1)
    return x,y,np.where(depth>500,-1000,depth)
# Direct contact is resolved on the clamp edge, not by matching actor bounds.
xs,ys,shoe=footprint(.5)
fineX,fineY,foot=footprint(.125)
def column(ray,x,y):return ray(x[None,:],y[:,None],start=-54)
def pick(host,grip,key):
    # Curved and stepped guards may shift a few mm along a continuous land.
    x=grid(-108,20,.5);y=grid(-28,28,.5)
    h=column(host,x,y)
    g=minimum_filter(column(grip,x,y),size=7)
    barrier=np.minimum(h,g-1.65)
    scores=[]
    dys=range(-8,9,1)
    dxs=range(-15,16,3)
    if 'rsh12' in key or 'm1911' in key or 'pit_viper' in key or 'g18' in key or 'dan_wesson' in key:
        dys=[0];dxs=[0]
    for dx in dxs:
        for dy in dys:
            r=24+dy*2;c=40+dx*2
            section=np.s_[r:r+len(ys),c:c+len(xs)]
            z=float(np.min(barrier[section]-shoe))
            if abs(z)>38:continue
            # Prefer two continuous jaw contacts. Penalize any seating that would rely on a grip as a bearing.
            shell=h[section];seat=shell[19:45,56:122]
            metal=seat[seat<90]
            if len(metal)<seat.size*.45:continue
            gap=metal-z-22.85
            jaw=((shoe>26.2)&(shell-z-shoe<.45))
            purchase=np.count_nonzero(jaw)/max(1,np.count_nonzero(shoe>26.2))
            gclear=float(np.min(g[section]-shoe)-z)
            guard=np.maximum(0,3.0-gclear)
            min_gap=float(np.percentile(gap,5))
            if min_gap<-.15:continue
            score=abs(dx)*.124+abs(dy)*.193+abs(z)*.06+.50*min_gap-3.2*purchase+guard
            if 'svch' in key or 'm16a2' in key:score+=abs(dy)*.15
            scores.append((score,dx,dy,z))
    if not scores:raise RuntimeError('No unobstructed longitudinal seat '+key)
    return min(scores)[1:]
def depth(host,grip,x,y):
    h=column(host,x+fineX,y+fineY);g=minimum_filter(column(grip,x+fineX,y+fineY),size=13)
    a=np.min(h-foot);b=np.min(g-foot)
    z=float(min(a-.045,b-1.65))
    jaw=(foot>=26.25)&((h-foot-z)<.28)
    return z,float(b-z),float(jaw.sum()*.125**2)
def pad(host,grip,offset,jaw):
    # A matching flat crest accepts both existing jaw tips. Do not add an extra block.
    if jaw>=28:return None
    dx,dy,dz=offset
    xs=grid(-60,-28,1.);ys=grid(-6,6,1.)
    X,Y=np.meshgrid(xs,ys)
    # Match local surface crests conservatively over the supporting land. Do not fill rail slots.
    hx=grid(-60.75,-27.25,.125);hy=grid(-6.75,6.75,.125)
    h=column(host,hx+dx,hy+dy)-dz;g=column(grip,hx+dx,hy+dy)-dz
    hh=minimum_filter(h,size=13)[6::8,6::8][:len(ys),:len(xs)]
    gg=minimum_filter(g,size=17)[6::8,6::8][:len(ys),:len(xs)]
    limit=np.minimum(hh-.024,gg-1.12)
    # Bridge slots at the land height. A chamfered perimeter leaves the rail edges visible.
    low=limit.min()
    if low<22.99:return None
    trim=min(np.percentile(limit,20),low+1.9)
    if trim>48:raise RuntimeError('Seat offset exceeds normal guard depth')
    top=np.minimum(limit,trim)
    top=minimum_filter(top,size=3)
    frame=np.minimum(np.minimum(X+60,-28-X),np.minimum(Y+6,6-Y))
    top-=np.where(frame<.01,min(.26,(low-22.93)*.5),0.)
    P=np.stack([X,Y,top],-1).reshape(-1,3)
    W=len(xs);H=len(ys)
    ring=list(range(W))+[i*W+W-1 for i in range(1,H)]+list(range(W*H-2,W*(H-1)-1,-1))+[i*W for i in range(H-2,0,-1)]
    T=[]
    for j in range(H-1):
        for i in range(W-1):
            a=j*W+i
            T.extend([(a,a+1,a+1+W),(a,a+1+W,a+W)])
    n=len(P);m=len(ring)
    base=P[ring].copy();base[:,2]=22.57
    base[:,:2]=([-44.,0]+(base[:,:2]-[-44.,0])*[1.03,1.045])
    P=np.vstack([P,base,[-44.,0.,22.57]])
    for i,a in enumerate(ring):
        j=(i+1)%m
        T.extend([(a,n+i,n+j),(a,n+j,ring[j]),(n+m,n+j,n+i)])
    return P,np.array(T,'i')
def keyname(job,part,key):
    d=job['definition'][3:].replace('pkm_lowpoly','pkm')
    if d=='dan_wesson715':return 'DanWesson715'
    body=job['body']
    suffix='' if body=='false' else '_'+body.replace('_system','').removeprefix(d+'_')
    return d.upper()+suffix+'_'+key[-1]
def plan(key):
    job,part,T,s,bore,B,G=read_job(key)
    # The AKM uses a removable exterior. Its geometry is in chassis.bin.
    if job['definition']=='ue_akm' and not (rails/key/'chassis.bin').is_file():raise RuntimeError('AKM needs the outer rail')
    bb=clip(scale_geometry(B,s));gg=clip(scale_geometry(G,s))
    host=Ray(*bb);grip=Ray(*gg)
    x,y,_=pick(host,grip,key)
    z,g,jaw=depth(host,grip,x,y)
    trans=np.array([x,y,z])
    extra=pad(host,grip,trans,jaw)
    label=keyname(job,part,key)
    if extra is not None:np.savez(fitted/(label+'.npz'),p=extra[0],f=extra[1])
    T[:3,3]+=T[:3,:3]@(trans*s)
    prev=manifest['variants'][part]
    length=np.linalg.norm(np.subtract(prev['sockets_blender_mm']['Emitter'],prev['sockets_blender_mm']['AimGuide']))
    sockets={tag:((T[:3,3]+T[:3,0]*dist)*[.1,-.1,.1]).tolist() for tag,dist in [('Emitter',0),('AimGuide',length)]}
    datum=dict(job=key,ref=part,frame=T.tolist(),scale=s,sockets_ue_cm=sockets,insert=extra is not None,shift_mm=(trans*s).tolist(),jaw_mm2=jaw*s*s,
               clearance_along_mount_mm=min(g*s,200.),grips=len(list((rails/key).glob('*foregrip*.bin')))+len(list((rails/key).glob('*handstop*.bin'))),
               direction_in_original=bore.tolist())
    print(key,label,'delta',np.round(trans*s,2),'grip',round(min(99,g*s),1),'jaw',round(jaw*s*s,2),'insert',extra is not None,flush=True)
    return label,datum
if __name__=='__main__':
    data={};outputs={}
    for p in sorted(rails.glob('*/sources.txt')):
        k=p.parent.name;label,d=plan(k)
        data[label]=d;outputs[k]=label
        (fitted/'seats.json').write_text(json.dumps(data,indent=2))
    issue(outputs)
