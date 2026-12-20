from hollow import *
from scipy.interpolate import RBFInterpolator,RectBivariateSpline
from functools import lru_cache
def ctrls(k):
    # Hold the silhouette. Ease the underside turn into the forward lip.
    arcs=[
    [(138.,20.),(142.,27.),(142.6,37.),(144.,45.),(148.7,55.),(153.6,65.),(159.,77.),(165.,90.),(171.,102.),(177.,107.),(192.,110.),(210.,107.),(218.,97.),(223.6,86.),(228.,75.),(232.7,65.),(237.4,55.),(243.,44.),(250.,34.),(250.,22.),(250.,9.)],
    [(230.,16.),(230.,25.),(227.8,30.),(219.,40.),(213.,50.),(208.4,60.),(206.,65.),(204.,68.),(201.,69.3),(198.,69.),(195.,67.),(192.,60.),(186.,50.),(180.,40.),(174.,30.),(171.5,24.),(172.5,17.),(176.5,10.),(182.,8.5)],
    [(154.,26.),(163.,27.),(169.,34.),(179.,53.),(188.,70.),(217.,68.),(222.,49.),(239.,33.)]]
    u=np.array(sum(arcs,[]));t=np.c_[np.zeros(len(u)),u[:,0],-u[:,1]]
    q=fit(t,k)
    v=(q-t)[:,1:]*[1.,-1.]
    v[:len(arcs[0])]=0.
    for i,(y,z) in enumerate(u):
        if 191<y<207 and 63<z<70:
            v[i,1]-=k*.011*(y-200.)**2
    v[np.all(u==[176.5,10.],axis=1)]=[-4.6*k,0.]
    v[np.all(u==[182.,8.5],axis=1)]=[-4*k,0.]
    return u,v
@lru_cache(None)
def mapping(k):
    u,v=ctrls(k)
    # Interpolate the main outline before adding nearly circular recess constraints.
    U=np.array([[y,z] for y in range(130,252,7) for z in [0,3.5]]+[[130,z] for z in range(10,112,10)])
    u=np.vstack((u,U));v=np.vstack((v,np.zeros_like(U)))
    def spline(u,v):return RBFInterpolator(u,v,smoothing=11.,kernel='thin_plate_spline')
    main=spline(u,v)
    anchors=[(157.3,11.6,4.6,.96,[-4.8,.0]),(159.8,40.2,4.55,.72,[-6.2,0.]),(226.6,50.5,4.7,.81,[3.,.3]),(185.,89.,4.8,.83,[-2.1,3.1]),(209.7,88.3,5.,.80,[2.5,3.35])]
    for y,z,r,s,d in anchors:
        dot=np.array([y,z])
        ring=r*np.stack((np.cos(np.arange(12)*np.pi/6),np.sin(np.arange(12)*np.pi/6)),1)
        center=dot+main(dot[None])[0]
        shift=.16*(center-dot)+.84*np.array(d)*k
        u=np.vstack((u,dot,dot+ring));v=np.vstack((v,shift,shift+ring*((s-1)*k)))
    warp=spline(u,v)
    a,b=np.mgrid[100:262:0.72,0:121:0.72]
    Q=warp(np.c_[a.ravel(),b.ravel()]).reshape(*a.shape,2)
    Q=Q*ease((a-129)/12)[:,:,None]*ease(b/6.)[:,:,None]
    deriv=np.gradient(Q,.72,axis=(0,1))
    J=(1+deriv[0][:,:,0])*(1+deriv[1][:,:,1])-deriv[0][:,:,1]*deriv[1][:,:,0]
    print('field k',k,'minimum Jacobian',J.min(),a.ravel()[J.argmin()],b.ravel()[J.argmin()])
    return [RectBivariateSpline(a[:,0],b[0],Q[:,:,i]) for i in range(2)]
def contour(xyz,k):
    dst=xyz.copy();x,y,h=xyz.T;z=-h
    for i,b in enumerate(mapping(k)):dst[:,i+1]+=b.ev(y,z)*[1.,-1.][i]
    return dst
def new(n,k):
    g,t,d=body(n)
    p=contour(g-d,k)+d
    np.savez(w/f'clean_{n}_{int(round(k*100))}.npz',p=p,f=t)
if __name__=='__main__':
    for n in NAMES:
        for k in (.83,.91,.98):new(n,k)
