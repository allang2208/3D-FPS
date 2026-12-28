"""Recut the daylight hood against the two R1 elevations, in centimetres."""
import json,os,sys
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator,CubicSpline
from scipy.ndimage import gaussian_filter
kit=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(kit))
from loom import root,a,g,unit
old=Path(os.environ['AF_REST']);six=Path(os.environ['AF_SIX'])
def read(f):return json.loads(f.read_bytes())
def store(f,q):f.write_text(json.dumps(q,separators=(',',':'),ensure_ascii=False),'utf8')
def bell(x):return np.exp(-x*x)
def ease(x):
    x=np.clip(x,0,1);return x*x*(3.-2.*x)
def sections(data):
    cursor=0;t=np.asarray(data['triangles'])
    for k,n in data['sections']:
        f=t[cursor:cursor+n];cursor+=n
        yield k,np.unique(f),f
def gridnorm(q,oldnormal,closed=True):
    tang=np.roll(q,-1,1)-np.roll(q,1,1) if closed else np.gradient(q,axis=1)
    n=unit(np.cross(tang,np.gradient(q,axis=0)))
    if np.median(np.sum(n*oldnormal,axis=-1))<0:n*=-1
    return n
def finish(data,v,n):
    data['positions']=v.round(6).tolist();data['normals']=unit(n).round(7).tolist()
def binding(d,name,points,axis,up,profile,radii,weights,uv0,uv1):
    # A closed textile roll with a buried return. Copy the skin binding of its attached edge.
    u=np.linspace(0.,1.,len(points)+1)
    q=np.arange(profile+1)[:,None]*2.*np.pi/profile
    dx=np.cos(q)[:,:,None]*axis[None,:,:];dy=np.sin(q)[:,:,None]*up[None,:,:]
    W,H=radii
    p=points[None,:,:]+dx*W+dy*H
    tangent=unit(np.roll(p,-1,axis=1)-np.roll(p,1,axis=1))
    N=unit(dx/W+dy/H)
    N=unit(N-np.sum(N*tangent,axis=-1,keepdims=True)*tangent)
    def shell(x):return np.concatenate([x,x[:,:1]],axis=1).reshape(-1,3)
    P=shell(p);N=shell(N)
    i=np.arange(len(P)).reshape(profile+1,-1)[:-1,:-1].ravel();j=i+len(u)
    t=np.vstack([np.stack([i,i+1,j+1],1),np.stack([i,j,j+1],1)])
    F=P[t];reverse=(np.cross(F[:,1]-F[:,0],F[:,2]-F[:,0])*N[t].mean(1)).sum(1)>0
    t[reverse]=t[reverse,::-1]
    d['triangles']+=(t+len(d['positions'])).tolist()
    d['positions']+=P.round(6).tolist();d['normals']+=N.round(7).tolist()
    d['weights']+=(weights+weights[:1])*(profile+1);d['slots']+=[0]*len(t)
    UV=np.stack(np.meshgrid(.012+.976*u,np.linspace(uv0,uv1,profile+1)),axis=-1)
    d['uv']+=UV.reshape(-1,2).round(7).tolist()
    d['sections'].append([name,len(t)])
def thread(d,edge):
    # Each saddle stitch rises out of the turned edge and returns into the wool.
    path=CubicSpline(np.arange(len(edge)+1)/len(edge),np.vstack([edge,edge[0]]),bc_type='periodic')
    length=np.linalg.norm(np.diff(path(np.linspace(0,1,641)),axis=0),axis=1).cumsum()
    count=int(round(length[-1]/.462))
    t=np.interp((np.arange(count)[:,None]+np.array([.12,.27,.48,.71,.85])[None,:])/count,
                np.r_[0,length]/length[-1],np.linspace(0,1,641))
    p=path(t);rad=np.stack([np.sin(2*np.pi*t),np.zeros_like(t),np.cos(2*np.pi*t)],axis=-1)
    p[:,:,1]+=np.array([-.064,.012,.034,.012,-.064])[None,:]
    p+=rad*(t*count%1-.5)[:,:,None]*.084
    A=unit(np.gradient(p,axis=1))
    B=unit(np.cross(A,rad));C=unit(np.cross(A,B))
    u=np.arange(4)[None,None,:,None]*np.pi*.5
    N=np.cos(u)*B[:,:,None,:]+np.sin(u)*C[:,:,None,:]
    V=p[:,:,None,:]+N*.025
    row=np.arange(count*20).reshape(count,5,4)
    lo=row[:,:-1].ravel();hi=np.roll(row[:,:-1],-1,axis=2).ravel()
    T=np.vstack([np.stack([lo,hi,hi+4],1),np.stack([lo,hi+4,lo+4],1)])
    V=V.reshape(-1,3);N=N.reshape(-1,3);F=V[T]
    flip=np.sum(np.cross(F[:,1]-F[:,0],F[:,2]-F[:,0])*N[T].mean(1),axis=1)>0
    T[flip]=T[flip,::-1]
    d['triangles']+=(T+len(d['positions'])).tolist()
    d['positions']+=V.round(6).tolist();d['normals']+=N.round(6).tolist()
    d['slots']+=[0]*len(T);d['weights']+=[[[d['bones'].index('head'),1.]] for _ in V]
    d['uv']+=np.tile([[.055,.630],[.058,.630],[.058,.637],[.055,.637]],(len(V)//4,1)).tolist()
    d['sections'].append(['Waxed_linen_stitches',len(T)])
def garment(target=g):
    d=read(six/'Game/Traveler.json')
    v=np.array(d['positions']);N=np.array(d['normals'])
    for k,ids,f in sections(d):
        p=v[ids];x,y,z=p.T
        # Clear the actual placket under the chest opening, including its piping and facing.
        mask=bell((x-5.7)/3.6)*bell((z-126.)/3.25)*ease((y-8.)/5.)
        if k in ('Coat','Coat_fold','Button_stand','Tunic','Tunic_fold','Button_stitch','Button_eye'):
            factor=.42
            p[:,1]-=factor*mask
        elif k in ('Mantle','Mantle_fold'):
            factor=-.55
            p[:,1]-=factor*mask
        elif k in ('Strap_front','Sling_thread'):
            # Turn the leather down under the cape hem. Follow the same curve
            # for both thread rails. Avoid loading the adjuster or the back strap.
            def retreat(z):
                return 2.16*bell((z-122.54)/3.36)*ease((128.5-z)/2.75)*ease((z-117.)/2.9)*ease((y-9.)/4.)
            slope=(retreat(z+.005)-retreat(z-.005))/.01
            p[:,1]-=retreat(z)
            n=N[ids].copy();n[:,2]+=slope*n[:,1]
            N[ids]=unit(n);v[ids]=p
            continue
        else: continue
        # Transport the old shading normals with the local displacement Jacobian.
        q=N[ids].copy();q[:,0]-=q[:,1]*factor*mask*2.*(x-5.7)/3.6**2
        q[:,2]-=q[:,1]*factor*mask*2.*(z-126.)/3.25**2
        if k in ('Mantle','Mantle_fold'):
            allowance=.48*bell((x+3.8)/3.21)*bell((z-124.75)/3.16)*ease((y-10.)/4.)
            p[:,1]+=allowance
            q[:,0]+=q[:,1]*2.*allowance*(x+3.8)/3.21**2
            q[:,2]+=q[:,1]*2.*allowance*(z-124.75)/3.16**2
        N[ids]=unit(q);v[ids]=p
    finish(d,v,N)
    store(target/'Traveler.json',d)
def crown(src):
    # Longitudinal cut at the peak, temples and chin. The opening dips behind the
    # bezel at each temple. Crown and nape share a rounded back, without a box corner.
    q=np.arange(52)[:,None];angle=2.*np.pi*np.arange(104)[None,:]/104
    s=np.sin(angle);c=np.cos(angle);side=np.abs(s)
    guide=np.array([
        # row   y     upper    lower    half width
        [0, 11.67, 169.95,143.88, 11.08],
        [3, 10.09,169.72,143.61, 11.19],
        [8,  7.69,169.88,143.32, 11.33],
        [12, 5.66,170.91,142.78, 11.65],
        [17, 2.71,172.62,142.14, 11.73],
        [22,-.58,173.39,141.98, 11.68],
        [25,-2.28,173.49,142.00, 11.58],
        [29,-4.61,173.14,142.24, 11.26],
        [33,-6.90,172.04,142.90, 10.59],
        [37,-9.03,170.36,144.12, 9.26],
        [41,-10.92,167.90,145.99, 7.88],
        [44,-12.07,165.55,147.91, 6.46],
        [47,-12.95,162.65,150.14, 4.72],
        [49,-13.39,160.34,152.42, 3.08],
        [51,-13.69,158.23,154.62, 1.51]])
    rail=PchipInterpolator(guide[:,0],guide[:,1:])(q[:,0])
    y,upper,lower,width=[rail[:,j,None]for j in range(4)]
    As=ease(1-q/24.)
    hood=bell(q/11.)
    # Thicker at the temples and below the cheek, diagonal tension pulled into the fold.
    crest=bell((c+.53-.016*q+.075*s)/.205)
    valley=bell((c+.32-.017*q+.065*s)/.125)
    lowerfold=bell((c+.84-.008*q+.052*s)/.090)
    fan=bell((q-11.)/23.)*ease((50.-q)/9.)
    flex=fan*(.52*crest-.445*valley+.39*lowerfold+.135*np.sin(.42*q+9*c+.65*s)*ease(.8-c))
    extra=np.maximum(c,0.)
    Y=y+As*(3.28*extra**2.3+1.20*extra**9+1.64*np.minimum(c,0.)**2+.17*s+.41*crest)
    Y+=hood*(.24*np.sin(4*angle-.6)+.2*s*bell((c+.51)/.44))
    Y+=.14*fan*np.sin(5*angle+.29*q)
    Y+=.64*As*side**3+.23*As*extra-.20*hood*crest
    Y-=1.07*As*ease((-c-.76)/.21)
    X=width*s*(1.-.065*extra**3)+flex*s
    X+=.34*As*extra**4+.17*fan*np.sin(.20*q+.58)*c
    X+=.48*As*s*bell((c+.74)/.185)
    Z=.5*(upper+lower)+.5*(upper-lower)*c
    Z+=flex*c+.21*fan*np.sin(.21*q+3*angle)
    Z-=.31*As*s*extra+.20*hood*np.minimum(1.,abs(s)*8.)*extra**7
    # A slightly fuller lower front opening and a pair of descending folds.
    X+=.61*As*s*ease(-2.*c)
    Z-=.34*As*side**3
    # Drape a continuous diagonal fan from the jaw to the back of the crown.
    # The folds are diffuse at their ends, with a narrow tension channel between.
    jaw=bell((Y-3.)/11.)*ease((49-q)/8.)*ease((side-.30)/.46)
    u=Z-(147.8+.533*(11.-Y)+.91*s+.46*np.sin(.41*Y))
    v=Z-(151.5+.825*(11.-Y)+1.12*s+.4*np.sin(.23*Y))
    t=Z-(144.05+.18*(10.-Y)-.68*s+.78*np.cos(.36*Y))
    drape=jaw*(1.13*bell((u+.91)/1.56)-1.1*bell((u-1.10)/1.17)
               +.93*bell(v/2.)-.68*bell((v-2.55)/1.31)
               +.73*bell(t/1.1)-.67*bell((t-1.34)/1.12))
    X+=drape*s
    Z+=.77*drape*c
    # Drop the bias-cut cheeks and carry the surplus cloth into the cowl.
    band=bell((q-3.)/9.)*ease((-.22-c)/.54)
    X+=band*(1.25*s+.44*np.sin(3*angle+.20*q))
    Z-=band*(.69+.66*np.abs(s)+.19*s)
    pinch=As*ease((-c-.80)/.184)
    Z-=pinch*(1.24*bell((s-.045)/.205)+.61*bell((s+.15)/.07))
    Y-=pinch*(1.42*bell((s-.045)/.16)+.28*np.cos(12.*s))
    X-=pinch*.55
    # One off-centre break in the brow, pulled forward at the peak.
    Y+=.26*As*extra**4*(.6+.5*s)
    Z+=.45*As*extra**4*(1.-bell(q/3.5))
    Z+=.37*As*extra**6*s+.25*fan*extra**3*np.sin(2.*angle+q*.28)
    fold=bell((c+.18-.015*q-.18*s)/.132)*As
    X-=.56*fold*s
    Y-=.34*fold
    # Pin the return near each temple and let the lower edge turn back out again.
    tuck=As*bell((c+.42+.122*s)/.224)
    Y+=.98*tuck+.39*As*bell((c+.85)/.13)
    X+=.58*As*s*bell((c+.51)/.27)
    Z+=.37*As*s*bell((c+.95)/.085)
    X+=.64*As*bell((s+.09)/.18)*ease((-c-.86)/.12)
    # Retain the irregularities of the original drape at a much smaller amplitude.
    wrinkle=src-gaussian_filter(src,(2.1,1.8,0),mode=('nearest','wrap','nearest'))
    p=np.stack([X,Y,Z],axis=2)+wrinkle*(.28*ease(q/6.)*ease((49.-q)/16.))[:,:,None]
    return p
def hood():
    d=read(old/'Game/Hood.json');design=read(old/'Author/design.json')
    v=np.asarray(d['positions']);n=np.asarray(d['normals']);uv=np.asarray(d['uv'])
    pieces={k:ids for k,ids,f in sections(d)}
    shapes={}
    def put(key,q):
        ids=pieces[key]
        old=n[ids].reshape(len(q),q.shape[1]+1,3)[:,:-1]
        norm=gridnorm(q,old)
        v[ids]=np.concatenate([q,q[:,:1]],axis=1).reshape(-1,3)
        n[ids]=np.concatenate([norm,norm[:,:1]],axis=1).reshape(-1,3)
        shapes[key]=q
    top=crown(v[pieces['Crown']].reshape(52,105,3)[:,:104])
    put('Crown',top)
    tip=top[-1]
    centre=np.array([0.,-13.793,156.39])
    cap=np.array([tip,tip*.66+centre*.34-[0,.038,0],tip*.295+centre*.705-[0,.020,0]])
    put('Crown_dart',cap)
    v[pieces['Blind_cap']]=np.vstack([cap[-1],centre])
    n[pieces['Blind_cap']]=np.tile([0.,-1.,0.],(105,1))
    # Tailored reveal. Round over the exposed edge then turn inward under the cap ring.
    a0=np.arange(104)*2.*np.pi/104
    s,c=np.sin(a0),np.cos(a0)
    edge=top[0]
    radial=np.stack([s,0*s,c],axis=1)
    dr=np.array([0,1.,0])
    zc=156.44;rw=8.87;rh=10.97
    rc=np.stack([(rw+.155)*s,12.38+0*c,zc+(rh+.15)*c],axis=1)
    high=ease((c-.1)/.87)
    facing=np.stack([edge,edge+.12*dr-.058*radial,edge+.192*dr-.20*radial,
                      edge+.106*dr-.37*radial,
                      .86*edge+.14*rc-.43*radial-(.24+.45*high[:,None])*dr,
                      .44*edge+.56*rc-.22*radial-.33*dr,
                      rc-.27*dr,rc+.22*dr])
    put('Turned_indigo_facing',facing)
    # Gather the narrow neck into a soft, doubled roll. Keep the end buried in the scarf.
    tube=v[pieces['Gorget']].reshape(26,73,3)[:,:72].copy()
    th=np.arange(72)[None,:]*2*np.pi/72
    r=np.arange(26)[:,None]/25.
    h=r+.029*np.sin(2*th+r*4.)+.018*np.cos(3.*th-3.*r)
    R=np.stack([np.sin(th[0]),np.cos(th[0]),0*th[0]],axis=1)
    fullness=(.73*bell((h-.645)/.10)+.74*bell((h-.835)/.076)+.65*bell((h-.958)/.059)-.28*bell((h-.748)/.055))
    tube+=fullness[:,:,None]*R[None,:,:]
    tube[:,:,2]+=ease((r-.46)*2.9)*(1.58*np.cos(th)-.20*np.sin(th)+.64)
    tube[:,:,2]+=.36*ease((r-.65)*5.0)*np.sin(th*2.+r*4.)
    tube[:,:,1]+=.86*ease((r-.30)*1.7)*np.maximum(0.,np.cos(th))**2
    for i in [0,-1]:
        key='Neck_return_'+str(i)
        rr=v[pieces[key]].reshape(4,73,3)[:,:72]
        put(key,rr+tube[i]-rr[0])
    put('Gorget',tube)
    # Turn the oval into the plane of the new opening. Brass is crimped just
    # outside the glass and left proud of the cloth at the two visible temples.
    for k in ('Spun_brass_bezel','Weather_sea','Polished_glass','Folded_paper_boat'):
        ids=pieces[k];v[ids,2]+=zc-156.83
    ids=pieces['Spun_brass_bezel']
    ring=v[ids].reshape(25,145,3)
    angle=np.linspace(0.,2*np.pi,145)
    r0=(ring[:,36,0]-rw)[:,None]
    r0=np.where(r0>0,r0*1.066,r0)
    ring[:,:,0]=(rw+r0)*np.sin(angle)
    ring[:,:,2]=zc+(rh+r0)*np.cos(angle)
    ring[:,:,1]+=np.minimum(ring[:,:,1]-13.0,0.)*.40
    v[ids]=ring.reshape(-1,3)
    # Close some of the air gap to reduce the exposed clear crescent in profile.
    # Lift both the emissive plate and the folded paper without moving the glass.
    v[pieces['Weather_sea'],1]+=.164
    v[pieces['Folded_paper_boat'],1]+=.164
    design['screen']['seat_cm']+=.164
    # Preserve the horizon in projection. Move the sail off its own reflection.
    ids=pieces['Folded_paper_boat']
    p=v[ids].reshape(-1,3,3)
    def depth(x,z):
        g=design['screen'];k=g['conic']
        return 13.06+g['seat_cm']+g['sag_cm']*(np.sqrt(1-k*((x/rw)**2+((z-zc)/rh)**2))-np.sqrt(1-k))/(1-np.sqrt(1-k))
    relief=p[:,:,1]-depth(p[:,:,0],p[:,:,2])
    p[:,:,0]=(p[:,:,0]-3.08)*1.013+3.18
    p[:,:,2]+=0.095
    p[:,:,1]=depth(p[:,:,0],p[:,:,2])+.048+(relief-.054)*1.06
    v[ids]=p.reshape(-1,3)
    norm=unit(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
    norm*=np.where(np.sum(n[ids].reshape(-1,3,3)[:,0]*norm,axis=1)>0,1.,-1.)[:,None]
    n[ids]=np.repeat(norm,3,axis=0)
    shade=np.array([.25,.96,.39,.66,1.,.26,.82,.20,.67,.88,.33,.30,.61,.29,.75,.46,.5,.55,.52,.45])
    uv[ids,1]=np.repeat(shade,3)
    d['uv']=uv.round(6).tolist()
    finish(d,v,n)
    # Reinforce the rolled front, and turn the soft hem around the neck.
    roll=.54+.46*ease(-c/.85)
    front=top[0]-.15*radial+.103*dr
    binding(d,'Turned_wool_piping',front,radial,np.broadcast_to(dr,radial.shape),12,
            ((.18+.14*roll)[None,:,None],(.19+.15*roll)[None,:,None]),
            [[[d['bones'].index('head'),1.]] for _ in front],.122,.153)
    thread(d,front+(.19+.15*roll)[:,None]*dr)
    shift=R*(.23+.28*np.sin(th[0]+.4))[:,None]
    base=tube[-1]+shift+[0.,0.,.33]
    ang=th[0]
    base[:,2]=140.43+.27*np.sin(2*ang+.38)-.21*np.cos(ang)+.10*np.cos(5*ang+.55)
    base+=R*(.12*np.sin(6.*ang+.45)+.074*np.sin(9.*ang))[:,None]
    axis=np.broadcast_to(np.array([0.,0.,1.]),R.shape)
    neck_weights=[d['weights'][i]for i in pieces['Gorget'][-73:-1]]
    binding(d,'Folded_neck_welt',base,R,axis,14,(.55,.65),neck_weights,.70,.875)
    bias=base+[0.,0.,.81]+R*(.225+.24*np.sin(3.*ang-.42))[:,None]
    bias[:,2]+=.22*np.sin(ang+.4)+.12*np.cos(4.*ang)
    binding(d,'Folded_neck_bias',bias,R,axis,12,(.49,.56),neck_weights,.72,.865)
    store(g/'Hood.json',d)
    design['centre_z_cm']=zc;design['boat'].update(x_cm=3.18,z_cm=-6.285)
    store(a/'design.json',design)
    store(a/'Hood_binding.json',dict(sections=d['sections'],triangles=len(d['triangles']),vertices=len(d['positions']),
                                   source='Heads/R12',channels=d['bones'],weather_slot=2))
    np.savez_compressed(a/'tailored.npz',**shapes)
def shader():
    base=(kit/'Sky/Weather.ush').read_text('utf8')
    patch=(kit/'Lantern/wake.ush').read_text('utf8')
    (a/'Weather.ush').write_text(base.replace('// Scan lines',patch+'\n// Scan lines'),'utf8')
if __name__=='__main__':
    hood();garment();shader()
