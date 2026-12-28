"""Contour lasts from horizontal sections of the actual feet and trousers. Units are cm."""
from needle import *
from scipy.spatial import ConvexHull
from scipy.ndimage import gaussian_filter1d
def steps(q):return np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=-1))]
def clip(z,lo,hi):return smooth((z-lo)/(hi-lo))
def boot(sign):
    side='l' if sign>0 else 'r'
    rows=M.body['sec'];v=M.body['v']
    tri=np.vstack([M.body['t'][r[1]//3:r[1]//3+r[2]] for r in rows if r[0] in (4,11,12,13,15,16)])
    tri=tri[(sign*v[tri[:,0],0]>0)&(np.min(v[tri,2],axis=1)<41)]
    e=np.unique(np.sort(np.vstack([tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]]),axis=1),axis=0)
    f,g=v[e[:,0]],v[e[:,1]]
    pants=M.all_layers['Leg_'+side][0]
    mid=pants[:,:,2].mean(1)
    def cut(z):
        ok=(f[:,2]>=z)!=(g[:,2]>=z)
        L=f[ok];R=g[ok]
        return L[:,:2]+(R[:,:2]-L[:,:2])*((z-L[:,2])/(R[:,2]-L[:,2]))[:,None]
    # Soft minimum support at the ankle, and a rounded almond toe outside the real forefoot.
    count=64
    a=np.linspace(0,tau,count+1)
    rays=np.stack([np.sin(a),np.cos(a)],1)
    def last(z):
        sample=cut(max(1.32,z))
        if z<6.38:
            sole=np.vstack([cut(k) for k in (.62,1.18,1.75,2.21,2.56)])
            apex=clip(z,2.64,6.38)
            sole[:,0]=sign*14.+(sole[:,0]-sign*14.)*(1.-.46*apex)
            sole[:,1]=1.6+(sole[:,1]-1.6)*(1.-.67*apex)
            length=np.interp(z,[0.,2.51,3.05,3.61,4.12,4.65,5.55,6.38],[20.25,20.12,19.79,18.73,17.29,15.60,11.98,8.58])
            shape=np.stack([sign*(16.18-1.82*apex+(3.26-.85*apex)*rays[:,0]),length-3.71+3.71*rays[:,1]],1)
            sample=np.vstack([sample,shape,sole])
        if z<6.0:
            sample=np.vstack([sample,np.stack([sign*(13.61+2.78*rays[:,0]),-2.08+2.91*rays[:,1]],1)])
        if z>26.5:
            i=np.interp(z,mid[::-1],np.arange(len(mid))[::-1])
            j=int(i);t=i-j
            sample=np.vstack([sample,(pants[j,:,:2]*(1-t)+pants[min(j+1,len(mid)-1),:,:2]*t)])
        hull=ConvexHull(sample)
        origin=sample[hull.vertices].mean(0)
        eq=hull.equations
        margin=np.interp(z,[1.,4.,7.,11.,14.,21.,27.,32.,38.],[.424,.48,.51,.50,.39,.4,.44,.397,.449])
        r=np.min(((margin-eq[:,2]-eq[:,:2]@origin)[None,:])/np.maximum(1.e-8,rays@eq[:,:2].T),axis=1)
        q=origin+r[:,None]*rays
        d=steps(q)
        # Put the chart join behind the heel, the long panel axis along the shin.
        q=np.stack([np.interp(np.linspace(0,d[-1],count+1),d,curve) for curve in q.T],1)
        q=gaussian_filter1d(q[:-1],.85,axis=0,mode='wrap')
        return np.vstack([q,q[:1]])
    zz=np.r_[np.linspace(36.35,9.0,36),np.linspace(8.66,5.15,12),np.linspace(4.9,1.16,15)]
    # A smooth arch at the instep. The tread is only proud of the vamp by a few millimetres.
    P=np.stack([last(z) for z in zz])
    P=gaussian_filter1d(P,.91,axis=0,mode='nearest')
    p=np.concatenate([P,np.broadcast_to(zz[:,None,None],(*P.shape[:2],1))],axis=2)
    N=norm(p);N[:,0]=N[:,-1]=unit(N[:,0]+N[:,-1])
    angular=a[None,:]
    h=zz[:,None]
    boot_edge=.84*np.cos(angular-.36*sign)+.35*sign*np.sin(angular)
    p[:,:,2]+=boot_edge*clip(h,31.,36.35)
    # The cuff lip sits on an oblique plane. Constrain it to the local trouser
    # cross-section at that height rather than the centre plane of the boot.
    for ring in p[:9]:
        indices=np.interp(ring[:,2],mid[::-1],np.arange(len(mid))[::-1])
        source=pants[:,:-1]
        for k,i in enumerate(indices):
            j=min(int(i),len(mid)-2)
            sec=source[j,:,:2]*(j+1-i)+source[j+1,:,:2]*(i-j)
            cen=sec.mean(axis=0)
            d=ring[k,:2]-cen;r=np.linalg.norm(d)
            halfspace=ConvexHull(sec).equations
            bound=np.min((.478-halfspace[:,2]-halfspace[:,:2]@cen)/np.maximum(halfspace[:,:2]@(d/r),1.e-6))
            ring[k,:2]+=(d/r)*max(0,bound-r)*clip(ring[k,2],31.,34.5)
    p+=N*(.10*np.sin(3.4*h+2.3*np.cos(angular)+.65*np.sin(4*angular))*np.exp(-((h-12.45)/2.68)**2))[...,None]
    p[:,:,2]+=(.31*clip(p[:,:,1],15.3,21.)+.047*clip(-p[:,:,1],3,6))*clip(4-h,0,2.9)
    N=norm(p);N[:,0]=N[:,-1]=unit(N[:,0]+N[:,-1])
    # Preserve ankle tilt and ball roll from the real same-side skin, including the boot's edge detailing.
    b=M.body['w'];subset=np.unique(tri)
    ids=np.full(len(v),-1);ids[subset]=np.arange(len(subset))
    use=ids[b['v']]>=0
    indices,channels=np.unique(b['b'][use],return_inverse=True)
    source=np.zeros((len(subset),len(indices)))
    np.add.at(source,(ids[b['v'][use]],channels),b['w'][use])
    tree=cKDTree(v[subset])
    def weights(q):
        distances,k=tree.query(q.reshape(-1,3),k=5)
        mw=1./(.067+distances**2)
        ww=np.einsum('ik,ikj->ij',mw,source[k])
        order=np.argsort(-ww,axis=1)[:,:6]
        binding=np.zeros((len(ww),6,2))
        binding[:,:order.shape[1],0]=indices[order]
        binding[:,:order.shape[1],1]=np.take_along_axis(ww,order,axis=1)
        binding[:,:,1]/=np.maximum(1e-8,binding[:,:,1].sum(axis=1,keepdims=True))
        return binding.reshape(q.shape[:-1]+(6,2))
    W=weights(p)
    def calf(label,q,w,reverse=False):
        length=np.mean([steps(col) for col in q.transpose(1,0,2)],axis=0)
        arcs=np.stack([steps(row) for row in q])
        uv=np.stack([(arcs-arcs[:,arcs.shape[1]//2,None])/15.,np.broadcast_to(length[:,None]/15.,arcs.shape)],-1)
        faces=grid(*q.shape[:2])
        sheet(q,w,uv,faces[:,::-1] if reverse else faces,5,label)
    def rotate(arr):return np.concatenate([arr[:,32:],arr[:,1:33]],1)
    calf('Boot_'+side,rotate(p),rotate(W))
    # A narrow slant cuff with a rolled return to the trouser surface.
    rim=np.array([p[0]+N[0]*.075,p[0]+[0,0,.105]-.065*N[0],p[0]-.158*N[0],p[0]-.179*N[0]-[0,0,.29]])
    calf('Boot_turn_'+side,rim,np.repeat(W[:1],4,axis=0),True)
    thin_tube('Fine_welt',p[0]+N[0]*.047,.093,W[0],'Leather',6)
    stitch('Cuff_prick',p[1]+N[1]*.038,W[1],.029,'Book',.425)
    def field(z,col,lift):
        z,col=np.broadcast_arrays(z,col)
        idx=np.interp(z,zz[::-1],np.arange(len(zz))[::-1])
        coord=[idx,col%count]
        def interp(q):return np.stack([map_coordinates(chan,coord,order=1,mode='nearest') for chan in q.transpose(2,0,1)],axis=-1)
        n=unit(interp(N))
        return interp(p)+n*np.asarray(lift)[...,None],W[np.rint(idx).astype(int),np.rint(col).astype(int)%count],n
    # Slim raised seam and a curved throat, with waxed thread over small brass eyelets.
    u,t=square(39,8)
    for s in (-1,1):
        z=35.67-24.01*t-.72*u
        col=s*(1.58+1.45*u+.91*t)+sign*(.42+.58*t)
        q,w,n=field(z,col,.088+.075*np.sin(u*np.pi))
        calf('Eye_stay',q,w,reverse=s<0)
        stitch('Quarter_thread',q[:,-2]+.036*n[:,-2],w[:,-2],.03,'Book',.441)
        thin_tube('Quarter_lip',q[:,0],.054,w[:,0],'Leather',5)
    for s in (-1,1):
        col=s*(15.9+2.12*t+1.04*np.sin(t*5)+u*1.6)
        q,w,n=field(35.88-29.7*t,col,.065+.077*np.sin(u*np.pi))
        calf('Boot_quarter',q,w,reverse=s<0)
        stitch('Quarter_seam',q[:,1]+.032*n[:,1],w[:,1],.03,'Leather',.457)
    stations=np.linspace(33.48,13.52,8)
    def eye_col(z,s):return s*(2.15+(35.6-z)/26)+sign*(.42+.58*(35.6-z)/24)
    for s in (-1,1):
        for i,z in enumerate(stations):
            q,w,n=field(np.array([z]),np.array([eye_col(z,s)]),.175)
            loop=np.linspace(0,tau,13)
            torus=np.stack([.155*np.cos(loop),np.zeros_like(loop),.152*np.sin(loop)],axis=-1)
            thin_tube('Bronze_eye',point(q[0],faceframe(n[0]),torus),.042,w[0],'Brass',5)
            if i==len(stations)-1:break
            f=np.linspace(0,1,11)
            rail,rw,_=field(z*(1-f)+stations[i+1]*f,eye_col(z,s)*(1-f)+eye_col(stations[i+1],-s)*f,
                          .216+(.12 if s==1 else .01)*np.sin(np.pi*f))
            thin_tube('Waxed_round_lace',rail,.066,rw,'Boot',5)
    # Curved vamp stitching and a low-profile stitched outsole.
    k=np.linspace(-12,12,45)
    seam,sw,_=field(4.87-1.08*(k/12)**2,k,.063)
    stitch('Vamp_thread',seam,sw,.031,'Book',.379)
    # Single low keeper at the ankle, a tapered facing and matching heel counter.
    u,t=square(7,65)
    k=(u-.5)*64.
    rise=14.02+.91*np.cos(k*tau/64.)+.49*np.sin(k*tau/64.)*sign
    strap,w,n=field(rise-.99*t,k,.165+.091*np.sin(t*np.pi)+.173*np.exp(-(k/4.6)**2))
    calf('Ankle_keeper',strap,w)
    for j in (0,-1):thin_tube('Keeper_edge',strap[j],.049,w[j],'Boot',5)
    q,w,n=field(np.array([13.87]),np.array([sign*12.6]),.333)
    clasp_frame('Side_keeper',q[0],faceframe(n[0]),.92,.65,w[0],.081)
    u,t=square(15,41)
    k=18.4+u*27.2
    rise=3.27+3.76*np.maximum(np.sin(np.pi*u),0.)**1.68
    q,w,n=field(rise*(1-t)+1.36*t,k,.103+.03*np.sin(t*np.pi))
    calf('Heel_counter',q,w)
    thin_tube('Heel_binding',q[0],.067,w[0],'Leather',6)
    stitch('Heel_thread',q[1]+n[1]*.046,w[1],.03,'Book',.48)
    ref=p[-1].copy()
    tangent=unit(np.roll(ref[:-1],-1,axis=0)-np.roll(ref[:-1],1,axis=0))
    D=unit(np.cross(up,tangent));D=np.vstack([D,D[:1]])
    outsole=[]
    for thickness,width in [(1.23,-.062),(1.24,.115),(1.06,.222),(.78,.222),(.145,.154),(.0,-.046)]:
        q=ref.copy()+D*width
        q[:,2]=thickness-.054+.176*clip(q[:,1],16.3,20.94)+.045*clip(-q[:,1],2.7,5.)+.083*np.exp(-((q[:,1]-4.82)/2.52)**2)*(1.-thickness/1.24)
        outsole.append(q)
    q=np.array(outsole);w=weights(q)
    # Join the raised almond toe to the outsole with a skived return. Both sides
    # reuse their exact native edge weights, even during toe roll.
    flange=np.stack([p[-1],q[0]])
    calf('Boot_flange_'+side,flange,np.stack([W[-1],w[0]]))
    surface('Welt_'+side,q,w,'Sole')
    thin_tube('Welt_seal',q[1],.062,w[1],'Leather',6)
    stitch('Welt_stitch',q[2]+.031*D,w[2],.028,'Book',.427)
    # Bridge left and right edges in strips so the sole follows the toe bend rather than fanning to a rigid hub.
    base=q[-1,:-1]
    cap=np.array([[j,j+1,(-j-1)%count] for j in range(32)]+[[j,(-j-1)%count,(-j)%count] for j in range(1,32)])
    cap=cap[np.array([len(set(f))==3 for f in cap])]
    sheet(base,w[-1,:-1],swatch('Sole',(base[:,:2]-base[:,:2].min(0))/np.ptp(base[:,:2],axis=0)),cap,1,'Sole_tread')
