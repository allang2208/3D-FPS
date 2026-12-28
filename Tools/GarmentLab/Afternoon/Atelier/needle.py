"""Surface-locked tailored details and component hardware shared between the two costumes."""
import sys,json,os,math
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates
from scipy.spatial.transform import Rotation
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here.parent),str(here.parent/'Fit')]
import assemble as M
import finish as basis
from assemble import unit,swatch,thin_tube,surface,hardware,sheet,grid,doc,solid,charts,joints,loop
from weave import extras,patches
from finish import mix,smooth
tau=math.pi*2
up=np.array([0.,0.,1.])
def norm(p):return unit(np.cross(np.gradient(p,axis=1),np.gradient(p,axis=0)))
def faceframe(direction):
    D=unit(direction)
    X=unit(np.cross(D,up if abs(D[2])<.96 else [0,1,0]))
    return np.stack([X,D,np.cross(X,D)],1)
def point(Q,R,offset):return np.asarray(Q)+np.asarray(offset)@R.T
def square(r,c):
    y,x=np.meshgrid(np.linspace(0,1,r),np.linspace(0,1,c),indexing='ij');return x,y
def chart(key,x,y):
    u,v,du,dv=(extras|patches)[key]
    return np.stack([u+.5+x*(du-1),v+.5+y*(dv-1)],-1)/2048
def stitch(label,path,weight,rad=.042,mat='Book',pitch=.5):
    # Slightly arched saddle stitches with two buried ends.
    p=np.asarray(path);w=np.array(weight)
    dist=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=-1))]
    if dist[-1]<pitch:return
    u=np.arange(.1,dist[-1]-.25,pitch)
    def loc(t):return np.stack([np.interp(t,dist,q)for q in p.T],-1)
    for start,end,ix in zip(loc(u),loc(u+.68*pitch),np.searchsorted(dist,u)):
        if np.linalg.norm(start-end)>.001:thin_tube(label,[start,end],rad,w[ix]if w.ndim==3 else w,mat,4)
def patch(label,P,W,key,reverse=False,thick=.125):
    # One continuous chart. A turned perimeter gives the opening its thickness.
    h,w=P.shape[:2];T=grid(h,w)
    X,Y=square(h,w)
    uv=chart(key,X,Y)
    sheet(P,W,uv,T[:,::-1] if reverse else T,2,label)
    N=norm(P)*(-1 if reverse else 1)
    if thick:
        q=np.arange(h*w).reshape(h,w)
        ids=np.r_[q[0,:-1],q[:-1,-1],q[-1,::-1][:-1],q[::-1,0][:-1],q[0,0]]
        rim=P.reshape(-1,3)[ids];wr=W.reshape(-1,6,2)[ids];n=N.reshape(-1,3)[ids]
        hidden=np.stack([rim,rim-thick*n,rim-thick*1.4*n+.023*(P[h//2,w//2]-rim)])
        controls=np.repeat(wr[None],3,0)
        colors=uv.reshape(-1,2)[ids]
        rewrap=np.stack([colors,colors+[0,.002],colors+[0,.006]])
        sheet(hidden,controls,rewrap,grid(3,len(ids)),2,label+'_turned')
    return N
def pad(key,I,J,lift):
    p,w,N=M.all_layers[key]
    indices=np.broadcast_arrays(I,J)
    def field(value):
        return np.stack([map_coordinates(q,indices,order=1,mode='nearest')for q in value.transpose(2,0,1)],-1)
    ix=np.rint(indices[0]).astype(int);jx=np.rint(indices[1]).astype(int)
    n=unit(field(N))
    return field(p)+np.asarray(lift)[...,None]*n,w[ix,jx],n
def disc(name,C,D,r,depth,w,mat='Brass',count=12):
    # A solid turned stud with a small shoulder, radius measured at outer wall.
    R=faceframe(D);t=np.linspace(0,tau,count+1)
    Q=[]
    for z,s in [(0,.83),(.23,1),(.68,.96),(.89,.76),(1.,.21)]:
        Q.append(point(C,R,np.column_stack([r*s*np.sin(t),np.full_like(t,depth*z),r*s*np.cos(t)])))
    surface(name,np.array(Q),w,mat,True)
def eye(name,C,R,rx,rz,rad,wt,mat='Brass'):
    t=np.linspace(.0,tau,25)
    q=np.stack([np.cos(t)*rx,np.zeros_like(t),np.sin(t)*rz],-1)
    thin_tube(name,point(C,R,q),rad,wt,mat,6)
def clasp_frame(label,C,R,rx,rz,wt,r=.125):
    points=[]
    for cx,cz,angle in [(1,1,0),(-1,1,np.pi/2),(-1,-1,np.pi),(1,-1,np.pi*1.5)]:
        for theta in np.linspace(angle,angle+np.pi/2,5):
            rr=min(rx,rz)*.32
            points.append([cx*(rx-rr)+rr*np.cos(theta),0,cz*(rz-rr)+rr*np.sin(theta)])
    thin_tube(label+'_hoop',point(C,R,points+points[:1]),r,wt,'Brass',7)
    thin_tube(label+'_tang',point(C,R,[[0,0,-rz],[0,.085,-.51*rz],[.03,.154,.08*rz],[0,-.009,.19*rz]]),.81*r,wt,'Brass',6)
    disc(label+'_pierce',point(C,R,[0,-.087,.21*rz]),R[:,1],.144,.068,wt,'Sole',9)
def brooch():
    # Origami planes share a chased ridge. The pin passes through the gathering, above the strap end.
    p,w,N=M.all_layers['Shawl'];i,j=len(p)-2,len(p[0])-6
    C=p[i,j];D=unit(.39*N[i,j]+.61*np.array([-.11,.77,.59]));R=faceframe(D)
    wt=w[i,j]
    center=C+D*1.05
    pts=np.array([[-3.41,.14,.79],[-1.82,.29,-1.04],[.02,.68,-1.14],[1.78,.25,-1.04],[3.47,.08,.81],[.02,.75,-.13],[-1.44,.22,.15],[-.11,.35,1.92],[1.37,.19,.13],[0,-.05,.19]])
    faces=[[0,1,5],[1,2,5],[5,2,3],[5,3,4],[6,5,7],[5,8,7],[0,6,9],[8,4,9]]
    v=point(center,R,pts)
    for j,f in enumerate(faces):
        polygon=v[f];uv=np.array([[.06,.17],[.37,.93],[.93,.14]])
        sheet(polygon,wt,swatch('Brass',uv),[[0,2,1]],1,'Origami')
    for row in [[0,1,2,3,4,5,0],[6,7,8],[7,5,2]]:
        thin_tube('Gold_leaf',v[row],.062,wt,'Brass',6)
    disc('Boat_stem',C-D*.25,D,.49,1.44,wt)
def fray(name,P,N,W,amount,seed):
    rng=np.random.default_rng(seed)
    for _ in range(amount):
        i=int(rng.integers(0,len(P)-1));s=rng.random()
        top=P[i]*(1.-s)+P[i+1]*s
        axis=unit(P[i+1]-P[i]);facing=N[i]
        r=rng.uniform(.24,1.16);warp=rng.uniform(-.43,.43)
        P0=top+facing*.03
        fiber=np.stack([P0,P0-.29*r*up+.038*facing+.15*warp*axis,P0-.77*r*up+.10*facing+warp*axis,P0-r*up+facing*.085+axis*(warp+.19)])
        thin_tube(name,fiber,rng.uniform(.014,.032),W[i],'Ink' if rng.random()<.85 else 'Book',3)
def wraps():
    for key in extras:
        p=loop(doc[key]);w=loop(doc[key+'_w'])
        r,c=p.shape[:2];x,y=square(r,c);uv=chart(key,x,y)
        N=norm(p);N[:,0]=N[:,-1]=unit(N[:,0]+N[:,-1])
        sheet(p,w,uv,grid(r,c),2,key)
        M.all_layers[key]=(p,w,N)
        for i,sg in [(0,1),(-1,-1)]:
            along=unit(p[i+sg]-p[i]);h=.27 if key=='Shawl' else .22
            rim=np.array([p[i],p[i]-.4*h*N[i]-.09*along,p[i]-h*N[i],p[i]-h*N[i]+.38*along])
            colors=chart(key,np.broadcast_to(x[i],(4,c)),np.broadcast_to(np.linspace(.025,.099,4)[:,None] if i==0 else np.linspace(.976,.886,4)[:,None],(4,c)))
            tri=grid(4,c)
            sheet(rim,np.repeat(w[i][None],4,0),colors,tri if i<0 else tri[:,::-1],2,key+'_return')
        if key=='Shawl':
            thin_tube('Wool_selvage',p[-1]+.021*N[-1],.099,w[-1],'Ink',5)
            fray('Loose_indigo_threads',p[-1],N[-1],w[-1],66,603)
        else:
            # A working tailor's three blue Xs over the turned flax cuff.
            for col in (2,5,8):
                mid=col if key=='Turn_l' else 40-col
                for sign in (-1,1):
                    rows=np.arange(3,9);cols=mid+np.linspace(-1,1,6)*sign
                    s,t,n=pad(key,rows,cols,.075+.048*np.sin(np.linspace(0,np.pi,6)))
                    thin_tube('Cuff_mending',s,.085,t,'Stitch',5)
            stitch('Cuff_stitch',p[1]+N[1]*.085,w[1],.045,'Boot',.55)
            stitch('Cuff_stitch',p[-2]+N[-2]*.085,w[-2],.045,'Leather',.56)
    brooch()
def patchwork(combat,pocket_shift=(0.,0.)):
    p,w,N=M.all_layers['Coat']
    for idx in [0,-1]:
        # Gather the facing and topstitch the loose overlap with the coat weights.
        k=2 if idx==0 else -3
        thin_tube('Canvas_rolled_facing',p[:,idx]+.05*N[:,idx],.127,w[:,idx],'Book',5)
        J=np.linspace(idx,k,5)[None,:]
        if idx==-1:J+=p.shape[1]
        field,wts,nrm=pad('Coat',np.arange(9,len(p))[:,None],J,.108+.115*np.sin(np.linspace(0,np.pi,5)))
        patch('Button_stand',field,wts,'Welt',idx<0,0)
        stitch('Edge_thread',field[:,3]+.052*nrm[:,3],wts[:,3],.037,'Leather',.59)
    for idx in (10,40,-11,-41):
        thin_tube('Felled_seam',p[7:,idx]+.05*N[7:,idx],.052,w[7:,idx],'Leather',4)
    # Offset pocket on the free hip, with an actual box pleat and a shaped flap.
    x,y=square(16,16)
    def pocket(rows,cols,lift,tag,key):
        rows,cols=rows+pocket_shift[0],cols+pocket_shift[1]
        Q,B,V=pad('Coat',rows,cols,lift)
        patch(tag,Q,B,key,False,.144)
        for j in (1,-2):stitch(tag+'_stitch',Q[:,j]+V[:,j]*.047,B[:,j],.038,'Book',.49)
        stitch(tag+'_stitch',Q[-2]+.051*V[-2],B[-2],.038,'Book',.49)
        return Q,B,V
    u=87.5+11.4*x+1.3*y
    inset=np.sin(np.pi*y)*np.sin(np.pi*x)
    Q,B,V=pocket(41.6+13.8*y+1.2*x,u,.27+.73*inset+.16*np.exp(-((x-.48)/.062)**2),'Hip_pocket','Pocket')
    Q,B,V=pocket(40.52+x+.85*np.sin(np.pi*x)*y+4.47*y,87.4+11.81*x,.45+.65*y+.14*np.sin(np.pi*x),'Pocket_flap','Welt')
    disc('Pocket_stud',Q[-4,7],V[-4,7],.38,.19,B[-4,7],'Leather')
    disc('Pocket_rivet',Q[-4,7]+.16*V[-4,7],V[-4,7],.186,.084,B[-4,7])
    for j in [1,14]:disc('Pocket_tack',Q[1,j],V[1,j],.157,.09,B[1,j])
    # Angled canvas reinforcement on the rear panel and lower front quarters.
    x,y=square(13,17)
    for left in (True,False):
        begin=4 if left else 89
        top=71+2.6*(x if left else 1-x)
        q,wts,v=pad('Coat',top+17*y,begin+15*x,.116+.058*np.sin(x*14+2*y))
        patch('Hem_inset',q,wts,'Patch',False,.089)
        stitch('Hem_running',q[1]+v[1]*.042,wts[1],.037,'Leather',.57)
    for begin,slant in [(24,1),(65,-1)]:
        q,wts,v=pad('Coat',68.5+17*y+slant*2*x,begin+18*x,.125+.06*np.cos(12*x+y))
        patch('Back_reinforcement',q,wts,'Welt',False,.095)
        stitch('Seat_running',q[1]+v[1]*.05,wts[1],.039,'Leather',.57)
    # Cloth button loops and stamped leather toggles, all seated on the facing.
    for height in ([98.,90.] if combat else [117.8,108.,98.,88.]):
        i=np.argmin(abs(p[:,0,2]-height))
        L,R=p[i,-1]+N[i,-1]*.29,p[i,0]+N[i,0]*.29
        D=unit(N[i,-1]+[0,.7,0]);F=faceframe(D)
        C=L-.65*F[:,0]+D*.14
        disc('Horn_button',C,D,.85,.33,w[i,-1],'Boot',18)
        disc('Button_face',C+.3*D,D,.57,.11,w[i,-1],'Leather')
        for off in (-.16,.16):disc('Button_hole',C+.393*D+F[:,0]*off,D,.087,.053,w[i,-1],'Sole',7)
        for bias in [-1,1]:
            path=np.linspace(L,R,12);path[:,1]+=.31+.46*np.sin(np.linspace(0,np.pi,12));path[:,2]+=.17*bias
            weights=np.array([mix(w[i,-1],w[i,0],x)for x in np.linspace(0,1,len(path))])
            thin_tube('Waxed_loop',path,.105,weights,'Boot',5)
    for key in ('Tunic','Coat','Mantle'):
        q,b,v=M.all_layers[key]
        thin_tube('Bound_hem',q[-1]+.02*v[-1],.094,b[-1],'Ink' if key!='Coat' else 'Book',5)
        if key=='Mantle':fray('Fraying_wool',q[-1],v[-1],b[-1],89,314)
    # Layered bias fold at the collar. Keep the rolled inner edge inside R4's neck seal.
    q,b,v=M.all_layers['Scarf']
    for i in [7,16,22]:
        thin_tube('Linen_ridge',q[i]+.041*v[i],.111,b[i],'Book',6)
