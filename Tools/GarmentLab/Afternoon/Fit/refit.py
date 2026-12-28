"""Fit nested blocks to measured sections. Keep the sewn shear and VBD folds as local offsets."""
import sys,os,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from scipy.spatial import ConvexHull,cKDTree
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter, map_coordinates, gaussian_filter1d
import tailor as cut
from tailor import v,t,w,unit,normals,sample,skin,smoothstep,prune,names,fc,J,a
source=np.load(a/'draped_cm.npz')
rest=np.load(a/'SewnFit.npz')
pieces={};sculpt={};widths={}
def grid(rows,n,open=False):
    return np.meshgrid(np.linspace(0,1,rows),np.linspace(0,1,n,endpoint=open),indexing='ij')
def field(key,r,n):
    closed=key!='Coat'
    p=sample(source[key],r,n,closed)
    q=sample(rest[key],r,n,closed)
    delta=np.sum((p-q)*normals(q,closed),2)
    # Keep the shorter-scale bias and compressive folds from the sewn mesh.
    fine=((q-gaussian_filter(q,(1.6,1.24,0),mode=['nearest','wrap' if closed else 'nearest','nearest']))*normals(q,closed)).sum(2)
    if not closed:fine[:,[0,-1]]=0
    return np.clip(.62*delta+fine,-.77,.77)
def support(xy,directions,allow):
    h=ConvexHull(xy)
    eq=h.equations
    return np.min((allow-eq[:,2])[None,:]/np.maximum(1.e-6,directions@eq[:,:2].T),1)
def flat(q):return q.reshape(-1,3)
def dense(p,closed=True,step=3):return flat(sample(p,(len(p)-1)*step+1,(p.shape[1]-1)*step+1,closed))
def body_area(ids):
    return np.vstack([v[r[3]:r[3]+r[4]]for r in cut.data['sec'] if r[0] in ids])
def center(z):
    return np.interp(z,[28,38,46,55,67,76,84,90,96,101,106,112,116,120,123,128,131,135,139],
                      [-1.2,-1.24,0.,1.88,2.56,2.14,.16,1.,2.49,3.57,3.34,2.56,2.27,2.9,2.65,.8,-.06,-2.54,-1.5])
def radial(z,theta,rr,cy=None,cx=0.):
    if cy is None:cy=center(z)
    return np.stack((cx+rr*np.sin(theta),cy+rr*np.cos(theta),z),-1)
def section(cloud,low,high,margin,cy=center,hem=False,rc=192,span=.82):
    # Dense convex support table. Use the real elliptical and asymmetric contours, including seat and rear knee.
    levels=np.arange(low,high+.26,.45)
    angles=np.arange(rc)*2*np.pi/rc
    rays=np.stack([np.sin(angles),np.cos(angles)],1)
    table=[]
    for z in levels:
        closest=cloud[np.abs(cloud[:,2]-z)<span]
        if len(closest)<6:
            closest=cloud[np.argsort(abs(cloud[:,2]-z))[:45]]
        pts=closest[:,:2]-[0,cy(z)]
        if hem and z<78:
            k=np.interp(z,[27,40,58,70,78],[25.,24.,21.5,20.55,18.])
            depth=np.interp(z,[27,40,58,70,78],[14.7,14.4,13.35,12.5,10.5])
            pts=np.vstack([pts,rays*[k,depth]])
        p=support(pts,rays,margin)
        table.append(p)
    table=np.stack(table)
    clean=gaussian_filter(table,[1.45,1.85],mode=['nearest','wrap'])
    table=gaussian_filter(np.maximum(table-.05,clean),[1.,1.2],mode=['nearest','wrap'])
    def radius(z,theta):
        co=np.broadcast_arrays(np.clip((z-low)/.45,0,len(levels)-1),np.mod(theta/np.pi*.5*rc,rc)+3)
        return map_coordinates(np.pad(table,((0,0),(3,3)),mode='wrap'),co,order=1,mode='nearest')
    return radius
def apparel(key,p,weight_fn=None):
    closed=key!='Coat'
    r,n=p.shape[:2];T=fc(r,n,closed)
    b=skin(key,p,normals(p,closed),T)
    if weight_fn:b=weight_fn(p,b)
    pieces[key]=p;pieces[key+'_w']=b
    h=sample(p,4*(r-1)+1,4*n if closed else 4*(n-1)+1,closed)
    H,S=grid(*h.shape[:2],not closed)
    seam=np.abs((S*({'Mantle':8,'Coat':8,'Tunic':6}.get(key,4))+.5)%1-.5)
    relief=.052*np.exp(-(seam/.018)**2)+.022*np.cos(113*H+2*np.sin(9*S))+.021*np.cos(58*np.pi*S+8*H)
    sculpt[key]=(h+normals(h,closed)*relief[:,:,None]).astype('f')
    print(key,cut.stats[key],flush=True)
    return p
def unpack(b):
    block=np.zeros((*b.shape[:2],len(names)))
    np.put_along_axis(block,b[...,0].astype(int),b[...,1],axis=-1);return block
def simplex(pairs):
    return np.stack([[names.index(b),w]for b,w in pairs]+[[0,0.]]*(6-len(pairs)))
def align_weights(p,W):
    # Limit lateral cross-influence. Below the waist both layers follow the nearer leg.
    u=unpack(W);x,y,z=p.transpose(2,0,1)
    for side,mul in [('r',-1),('l',1)]:
        leg=[i for i,name in enumerate(names) if name.endswith('_'+side) and name.startswith(('calf','thigh'))]
        alpha=smoothstep((x*mul+1.8)/3.6)
        u[:,:,1]+=(u[:,:,leg]*(1-alpha[...,None])).sum(-1)
        u[:,:,leg]*=alpha[...,None]
    # A raised thigh folds the front of the skirt but stretches its back.
    # Ease the bend over a broad bias band to prevent a sharp pleat crossing itself.
    low=smoothstep((101.-z)/24.5)
    leg=np.zeros_like(u)
    knee=smoothstep((59-z)/24)*.85
    w=smoothstep((x+4.1)/8.2)
    leg[:,:,1]=.035
    for side,alpha in [('l',w),('r',1-w)]:
        leg[:,:,names.index('thigh_'+side)]=alpha*(1-knee)*.965
        leg[:,:,names.index('calf_'+side)]=alpha*knee*.965
    u=u*(1-low[...,None])+leg*low[...,None]
    # Use common hip stations across both layers. The inner coat must not bind
    # to a different leg merely because its vertices sit further aft.
    bl=smoothstep((103-z)/5)
    mix=np.zeros_like(u);mix[:,:,1]=1.
    u=(1-bl[...,None])*u+bl[...,None]*(low[...,None]*leg+(1-low[...,None])*mix)
    return prune(gaussian_filter(u,[.52,.53,0],mode=['nearest','nearest','nearest']))
def limb_weights(side):
    def inner(p,b):
        m=unpack(b);axis=unit(J['hand_'+side]-J['lowerarm_'+side])
        z=(p-J['hand_'+side])@axis
        mix=smoothstep((z+5.)/6.)*.47
        m*=1-mix[...,None];m[:,:,names.index('hand_'+side)]+=mix
        return prune(gaussian_filter(m,[.49,.63,0],mode=['nearest','wrap','nearest']))
    return inner
def sleeves(side):
    r,n=42,40;key='Sleeve_'+side
    H,S=grid(r,n);phi=2*np.pi*S
    shoulder,elbow,hand=[J[q+'_'+side] for q in ['upperarm','lowerarm','hand']]
    u,b=unit(elbow-shoulder),unit(hand-elbow)
    l=np.linalg.norm(elbow-shoulder);m=np.linalg.norm(hand-elbow)
    f=field(key,r,n)
    z=-3.0+H*(l+m+3.95)
    axis=unit(u+smoothstep((z-l+7.)/14.)[:,:,None]*(b-u))
    right=unit(np.cross(axis,[0,1,0]));front=unit(np.cross(right,axis))
    rad=right*np.sin(phi[...,None])+front*np.cos(phi[...,None])
    pivot=shoulder+np.minimum(l,z)[...,None]*u+np.maximum(z-l,0)[...,None]*b
    q=body_area([0,1,2])
    q=q[(q[:,0]*(1 if side=='l' else -1))>10.]
    rr=[];base=[]
    for i,dist in enumerate(z[:,0]):
        row=q-pivot[i,0];U,V=right[i,0],front[i,0]
        row=row[np.abs(row@axis[i,0])<1.27];row=row[np.linalg.norm(row,axis=1)<8.35]
        rr0=np.interp(dist,[-3.,0,4,8,15,22,26,32,39,44,50],[3.88,5.35,5.85,5.8,5.26,4.76,4.67,4.96,4.41,3.72,3.31])
        t=np.stack([np.sin(phi[i]),np.cos(phi[i])],1)
        ref=t*(rr0-.64)
        pts=np.vstack([np.stack([row@U,row@V],1),ref])
        rr.append(support(pts,t,.49));base.append(rr0)
    radius=gaussian_filter(np.stack(rr),(1.1,1.2),mode=['nearest','wrap'])
    blend=smoothstep((z+.5)/8)
    radius=radius*blend+np.array(base)[:,None]*(1-blend)
    elbow_folds=(.24*np.cos(1.71*z+1.3*np.cos(phi)+np.sin(2*phi))+.1*np.sin(3.2*z+3*phi))*np.exp(-((z-l)/6.)**2)
    wrist=.17*np.sin(z*2+1.2*np.sin(4*phi))*np.exp(-((z-40)/5.)**2)
    radius=radius+.09+elbow_folds+wrist+.24*f
    return apparel(key,pivot+radius[...,None]*rad,limb_weights(side))
def leggings(side):
    key='Leg_'+side;r,n=41,36;H,S=grid(r,n);phi=S*2*np.pi
    z=75.45-H*47.75
    sign=1 if side=='l' else -1
    cx=sign*np.interp(z,[27,32,40,46,56,65,73,81],[12.94,12.75,12.25,11.74,10.71,10.58,10.12,9.78])
    cy=np.interp(z,[27,32,40,46,56,65,73,81],[-1.41,-1.46,-.86,1.16,2.31,2.63,2.95,1.05])
    src=body_area([12,15,16,14]);src=src[src[:,0]*sign>0]
    rr=[]
    for j,h in enumerate(z[:,0]):
        q=src[abs(src[:,2]-h)<1.22,:2]-[cx[j,0],cy[j,0]]
        dirs=np.stack([np.sin(phi[j]),np.cos(phi[j])],1)
        rr.append(support(q,dirs,.42))
    r0=gaussian_filter(np.stack(rr),(.82,1.13),mode=['nearest','wrap'])
    r0+=.13+.19*field(key,r,n)+.155*np.cos(2.4*z+1.9*np.cos(phi))*np.exp(-((z-46.)/6)**2)
    p=radial(z,phi,r0,cy,cx)
    p[:,:,0]=sign*np.maximum(.14,p[:,:,0]*sign)
    return apparel(key,p)
legs=np.vstack([dense(leggings(k))for k in 'lr'])
arms=np.vstack([dense(sleeves(k)) for k in 'lr'])
bust=body_area([3,8,9,10,12,14]);bust=bust[bust[:,2]>55]
# The upper body section also contains the triangular shoulder gusset. It is
# covered by the sleeves, and must not flare out the bust in the armpit.
bust=bust[abs(bust[:,0])<=np.interp(bust[:,2],[110,117,125,132,139],[22.,14.6,15.,16.,16.8])]
def trunk_cloud():
    return np.vstack([bust,legs])
inner=section(trunk_cloud(),65,138,.62,hem=False,span=.89)
def torso(key):
    outer=key=='Coat';rows,cols=(96,109)if outer else (56,80)
    h,s=grid(rows,cols,outer);f=field(key,rows,cols)
    phi=s*np.pi*2
    z=137.7-h*(94.8 if outer else 67.3)
    if outer:
        # Soft V opening, narrower at the belt, long through the back and lifted over the knees.
        z+=h**5*(5.7*np.cos(phi)-1.78*np.sin(phi)+.69*np.sin(5*phi)+1.96)
        gap=.056+.047*smoothstep((z-109)/21)+.191*smoothstep((92.-z)/43)
        phi=2*np.pi*(.5*gap+s*(1-gap))
    z+=.11*f
    rr=outer_section(z,phi) if outer else inner(z,phi)
    # Ease along the grain; leave the waist smooth under its narrow leather girdle.
    fall=smoothstep((85-z)/33)
    waist=1.-.88*np.exp(-((z-106.)/4.3)**2)
    detail=(.085*np.cos(10*phi+.2*z)+.095*np.sin(16*phi+.3*z)+.33*f)*waist
    if outer:
        # A clean panel hangs from the fullest part of the seat. Do not shrink
        # back in behind the thighs then flare out again below the knee.
        s0=outer_section(np.full_like(z,83.),phi)
        s1=outer_section(np.full_like(z,42.),phi)
        smoothline=s0+(s1-s0)*np.clip((83-z)/41.,0,1)**1.4
        rr+=(np.maximum(rr,smoothline+(center(z)-center(83))*-np.cos(phi))-rr)*smoothstep((90-z)/10)
        rr=gaussian_filter(rr,(1.,.64))
        detail+=fall*(.76*np.sin(12*phi+.053*z)+.49*np.cos(18*phi+.034*z)+.42*np.cos(8*phi+.025*z))
        detail+=.195*np.cos(1.4*z+4*phi)*np.exp(-((z-100)/6.)**2)*np.sin(phi)**2
    else:
        detail+=smoothstep((86-z)/16)*.14*np.cos(10*phi+.08*z)
    rr+=.165+detail
    rr+=1.02*np.exp(-((z-76.)/4.9)**2)*np.exp(-np.sin(phi)**2/.072)
    # Shallow compression ridges beneath the sash, fluting down to the side vents.
    if outer:
        rr+=.29*np.sin(9*phi+.025*z)*smoothstep((83-z)/20)
        rr+=.36*np.exp(-((z-96.)/7.1)**2)*np.cos(.94*z+3.25*np.sin(phi)+1.86*np.cos(3.*phi))*(.3+.7*np.sin(phi)**2)
        rr+=.35*np.exp(-((z-87)/4.7)**2)*np.maximum(np.cos(phi),0.)
        rr+=.32*smoothstep((102.-z)/6.)*smoothstep((z-73.)/8.)
    rr=gaussian_filter(rr,(.65,.78))
    return apparel(key,radial(z,phi,rr),align_weights)
tunic=torso('Tunic')
outer_section=section(np.vstack([dense(tunic),trunk_cloud()]),31.,138.1,.77,hem=True,span=.64)
coat=torso('Coat')
# Wrap the entire upper sleeve cap, not just the shoulder joint. Cutting a steeper
# side hem frees the lower arm and keeps the mantle compact from front and rear.
stack=np.vstack([trunk_cloud(),dense(coat,False),dense(tunic),arms,body_area([0,1])])
def cy_top(z):return np.interp(z,[113,121,129,132,136,141],[1.9,2.2,-.37,-1.2,-1.87,-1.55])
def mantle():
    r,n=36,112;H,S=grid(r,n);ang=S*2*np.pi;sa,ca=np.sin(ang),np.cos(ang)
    # A short bias cut at the upper arm and an elongated centre back point.
    edge=128.3-2.92*abs(ca)**2.3-5.6*np.maximum(-ca,0)**8+1.1*sa*ca-.44*np.cos(5*ang)
    z=140.9+(edge-140.9)*H
    shape=section(stack[stack[:,2]>113],113.,140.2,.98,cy=cy_top,span=.7)
    rr=shape(np.minimum(z,137.43),ang)
    # Drape over the top of the deltoids. The neck circle nests beneath the scarf.
    polar=np.hypot(9.2*sa,9.7*ca)
    rr=polar+(rr-polar)*smoothstep((140.9-z)/2.68)
    rr+=.25+.17*field('Mantle',r,n)+(.115+H*.30)*(np.sin(13*ang+H*.96)+.48*np.cos(21*ang-2*H))
    rr+=.66*(np.maximum(ca,0)**4)*H**3
    rr+=1.44*(np.maximum(ca,0)*np.abs(sa)*2)**3*smoothstep((H-.21)/.65)
    rr+=.97*np.exp(-((np.abs(sa)-.81)/.16)**2)*np.maximum(ca,0.)*H**2
    rr=gaussian_filter(rr,[.71,1.21],mode=['nearest','wrap'])
    def join(p,w):
        trunk=unpack(w)
        for side,sg in [('l',1),('r',-1)]:
            idx='Sleeve_'+side
            q=flat(pieces[idx]);dw=unpack(pieces[idx+'_w']).reshape(len(q),-1)
            _,ids=cKDTree(q).query(p,k=6)
            anchors=dw[ids].mean(2)
            alpha=smoothstep((sg*p[:,:,0]-14.5)/7.85)[...,None]
            alpha*=1.-.48*np.exp(-((np.abs(p[:,:,0])-19.7)/3.1)**2)[:,:,None]*smoothstep(p[:,:,1:2]/6.)
            trunk=(1-alpha)*trunk+alpha*anchors
        # Avoid an inner collar pulled out by clavicle rotation.
        neck=np.zeros_like(trunk);neck[:,:,names.index('spine_05')]=1.
        beta=(smoothstep((p[:,:,2]-135.)/4.5)*smoothstep((17.-abs(p[:,:,0]))/5))[...,None]
        return prune(gaussian_filter(trunk*(1-beta)+beta*neck,[.83,.91,0],mode=['nearest','wrap','nearest']))
    yoke=radial(z,ang,rr+.86*sa**4*H**2,cy_top(z))
    # Remove the ledge above the deltoid and preserve a gentle shoulder slope.
    yoke[:,:,2]+=.59*np.sin(np.pi*H)*sa**4
    # The fall-loop sweep takes both collarbones forward. Relieve the lower front
    # edge locally where the upper arm was pushing it through the coat yoke.
    yoke[:,:,2]+=1.58*smoothstep((H-.64)/.36)*np.exp(-((np.abs(sa)-.89)/.135)**2)*smoothstep(ca/.26)
    return apparel('Mantle',yoke,join)
cape=mantle()
def scarf():
    r,n=28,80;H,S=grid(r,n);ang=2*np.pi*S;ca,sa=np.cos(ang),np.sin(ang)
    z=144.48-6.1*H-(2.3+.94*H)*ca-.67*sa+.25*np.cos(3*ang+H*2.4)
    # Drape diagonally over the yoke, with a double turnover and generous space
    # for the nape of the Meshy head. Match both ends to the existing head form.
    rr=8.02+3.14*H+1.14*np.sin(H*2.8)+.41*np.sin(H*17.2+sa*2)+.25*field('Scarf',r,n)
    rr+=.7*ca*ca+.59*np.maximum(-ca,0)
    # The wrapping descends over the sternum but sits above the shoulder, so
    # the bottom of the collar doesn't spread to the full shoulder width.
    z+=H*2.95*(1.-np.maximum(ca,0)**3)
    z-=.47*H*np.maximum(-ca,0)
    z+=1.03*sa**2*H
    rr+=.54*ca**2
    p=radial(z,ang,rr,cy_top(z)+2.45*np.maximum(ca,0)**2)
    # A scarf laid on the yoke needs a real underside. Ease the lower turn back
    # against the specific supporting point of the cape at each meridian.
    reach=.063+.457*np.maximum(ca[0],0)**3+.137*np.maximum(-ca[0],0)**4
    idx=[reach*(len(cape)-1),S[0]*cape.shape[1]]
    contact=np.stack([map_coordinates(cape[:,:,i],idx,order=1,mode='grid-wrap')for i in range(3)],1)
    nrm=np.stack([map_coordinates(normals(cape,True)[:,:,i],idx,order=1,mode='grid-wrap')for i in range(3)],1)
    start=p[0].copy();start[:,0]*=.92;start[:,1]=start[:,1]*.82-.43
    start[:,2]-=.38+.64*np.maximum(-ca[0],0)**2
    p=(1.-H[...,None])*start+H[...,None]*(contact+.42*nrm)
    fold=np.sin(H*np.pi)*(.83+.48*np.cos(16.2*H+np.sin(ang)*2.6)+.18*field('Scarf',r,n))
    p+=np.stack([sa*fold,ca*fold,.42*fold],-1)
    p[:,:,1]+=np.maximum(ca,0)**2*np.sin(np.pi*H)*2.48
    p[:,:,1]+=.89*np.maximum(ca,0.)**2*np.exp(-((H-.21)/.17)**2)
    p[:,:,2]+=1.07*(1.-smoothstep(H/.35))*np.maximum(ca,0.)
    p[:,:,2]+=.47*np.sin(np.pi*H)**2
    def neck_bind(p,b):
        x=unpack(b)
        target=np.zeros_like(x);target[:,:,names.index('spine_05')]=.88;target[:,:,names.index('neck_01')]=.12
        mat=x*(.62-.51*H[...,None])+target*(.38+.51*H[...,None])
        attachment=unpack(pieces['Mantle_w'])[np.rint(idx[0]).astype(int),np.rint(idx[1]).astype(int)]
        edge=smoothstep((H-.57)/.43)[...,None]
        return prune(mat*(1.-edge)+attachment*edge)
    return apparel('Scarf',p,neck_bind)
neck=scarf()
np.savez_compressed(a/'tailored.npz',**pieces)
np.savez_compressed(a/'high.npz',**sculpt)
(a/'weight_transfer.json').write_text(json.dumps(cut.stats,indent=2))
