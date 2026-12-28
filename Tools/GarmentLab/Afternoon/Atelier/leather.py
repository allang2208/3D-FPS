"""Hand-finished leather cases, straps, laced boots and finger plates."""
from needle import *
def rounded(name,C,R,rx,ry,rz,wt,kind,b=.54,n=6):
    # Superelliptic sectional leather corners with a turned lip; separate field for each shell.
    points=[];levels=[]
    for i,j,theta in [(1,1,0),(-1,1,np.pi/2),(-1,-1,np.pi),(1,-1,3*np.pi/2)]:
        rr=min(rx,rz)*.28
        for t in np.linspace(theta,theta+np.pi/2,n):
            points.append([i*(rx-rr)+rr*np.cos(t),j*(rz-rr)+rr*np.sin(t)])
    q=np.array(points+[points[0]])
    r=min(b,.88*ry)
    for height,s in [(-ry,.014),(-ry,.88),(-ry,.966),(-ry+r*.27,.987),(-ry+r,1.),(ry-r,1.),(ry-r*.26,.992),(ry,.96),(ry+.052,.77),(ry+.12,.38),(ry+.14,.012)]:
        levels.append(point(C,R,np.stack([q[:,0]*s,np.full(len(q),height),q[:,1]*s],1)))
    arr=np.array(levels)
    uv=(arr-C)@R
    tex=np.stack([uv[:,:,0]/(2*rx)+.5,.5-uv[:,:,2]/(2*rz)],2)
    # Arc-length chart on the gusset, planar on the embossable front.
    surface(name,arr,wt,kind,True,uv=tex)
    return arr
def case():
    W=basis.pack_binding();pivot=np.array([25.32,9.70,84.32])
    D=unit(np.array([.76,.65,.0]));R=np.stack([np.cross(D,up),D,up],1)@Rotation.from_euler('y',-4.,degrees=True).as_matrix()
    def local(x,y,z):return point(pivot,R,[x,y,z])
    rect=rounded('Saddlebag',pivot,R,7.32,2.8,8.26,W,'Boot',1.18)
    for i in (3,6):
        thin_tube('Case_piping',rect[i],.132,W,'Leather',6)
    lid=rounded('Bag_flap',local(0,3.03,3.79),R,7.36,.4,4.53,W,'Leather',.25)
    thin_tube('Burnished_flap',lid[7],.114,W,'Boot',6)
    stitch('Waxed_flap',lid[7]+.113*D,W,.043,'Book',.53)
    # Curved rear hinge. The notebook rises in the open mouth behind the flap.
    for s in [-1,1]:
        rounded('Pouch_ear',local(7.41*s,.12,5.42),R,.68,.48,2.1,W,'Leather',.16,4)
        eye('Sling_ring',local(7.49*s,.44,7.14),R,.84,1.12,.142,W)
        disc('Ear_rivet',local(7.47*s,.69,5.9),D,.245,.13,W)
        loc=local(.36,1.96*s,7.37)
        rounded('Indigo_journal',loc,R,5.19,.147,3.27,W,'Ink',.14,5)
    Q=local(.37,0.,7.76)
    hardware('Deckle',Q,[5.,1.85,2.59],W,'Book',R,.16)
    for i in range(11):
        y=-1.65+i*.312
        path=np.array([local(c,y+.055*np.sin(c+3*y),10.36+.058*np.cos(c*.58+i)) for c in np.linspace(-4.5,5.22,6)])
        thin_tube('Page_leaves',path,.038,W,'Book' if i%4 else 'Leather',3)
    for y in [-1.93,1.93]:
        thin_tube('Bound_edge',[local(-4.52,y,10.57),local(5.27,y,10.57)],.077,W,'Leather',5)
    strip=point(pivot,R,[[[-2.25+d,y,z]for d in (-.4,.4)]for y,z in [(-.17,10.42),(1.65,10.72),(2.01,10.76),(2.27,10.47),(2.46,8.55),(3.63,8.07),(3.82,7.72),(3.78,5.9)]])
    surface('Blue_ribbon',strip,W,'Stitch')
    # Side pencil sleeve with a sharpened wooden octagon, exposed graphite and ferrule.
    rounded('Pencil_pocket',local(-6.62,.36,5.95),R,.935,1.,2.63,W,'Leather',.31)
    theta=np.linspace(0,tau,9)
    for name,stations,kind in [('Pencil',[(8.3,.357),(12.41,.357)],'Brass'),('Unpainted_wood',[(12.41,.356),(13.48,.129)],'Book'),('Graphite',[(13.48,.13),(13.94,.013)],'Sole')]:
        pts=np.stack([point(pivot,R,np.stack([-6.6+.072*(z-8.)+r*np.sin(theta),.3+r*np.cos(theta),np.full_like(theta,z)],1))for z,r in stations])
        surface(name,pts,W,kind,True)
    # A real flap strap anchored at the top, embossed holes, stitched loop and open buckle.
    X,Y=square(15,7)
    x=(X-.5)*2.13*(1.-.33*smooth((Y-.79)/.21))
    shape=point(pivot,R,np.stack([x,3.611+.21*np.sin(np.pi*Y)-.5*smooth((Y-.58)/.2)+.19*np.sin(np.pi*X),6.53-12.67*Y+.96*smooth((Y-.81)/.19)*abs(x)],2))
    surface('Flap_tab',shape,W,'Boot')
    for i in (1,-2):stitch('Flap_tab_thread',shape[:,i]+.042*D,W,.038,'Book',.45)
    disc('Case_stud',local(0,3.93,5.51),D,.325,.16,W)
    clasp_frame('Bridle',local(0,4.21,-.53),R,1.35,1.81,W,.174)
    for z in [3.72,2.74,-3.05,-4.28]:
        disc('Punch',local(0,4.02 if z>0 else 3.55,z),D,.12,.05,W,'Sole',8)
    for s in (-1,1):disc('Flap_rivet',local(5.97*s,3.55,.56),D,.165,.105,W)
    return local(-7.49,.44,7.86),local(7.49,.44,7.86)
def sling(front,back,combat,reseat=None):
    # Use R4 shoulder and gait offsets. Trim at the real cape edge, bury the top in the shadow of its overlap.
    start=len(M.parts);basis.bandolier(front,back,combat);original=M.parts[start:];del M.parts[start:]
    for P,W,U,T,slot,tag in original:
        if tag not in ('Strap_front','Strap_back'):continue
        q=P.reshape(-1,8,3).copy();ww=W.reshape(-1,8,6,2)
        sg=1 if tag.endswith('front') else -1
        edge=123.8 if sg==1 else 120.65
        k=np.argmin(abs(q[:,3,2]-edge));q=q[k-6:];ww=ww[k-6:]
        axis=unit(q[:,0]-q[:,6])
        top=q[:,3]
        outward=unit(q[:,3]-(q[:,0]+q[:,6])*.5)
        # Seat the upper strap between canvas and wool instead of laying it across the brooch.
        bury=smooth((top[:,2]-edge+1.6)/4.25)
        q[:,:,1]-=(sg*3.0*bury[:,None])
        if sg==1:
            # The belt passes under the packed skirt scales, the shoulder strap goes over them.
            q[:,:,1]+=(1.72 if combat else .32)*np.exp(-((top[:,2]-96.7)/4.7)**2)[:,None]
        q+=.11*axis[:,None]*np.linspace(1,-1,8)[None,:,None]
        if reseat is not None:
            q=reseat(q,sg)
            axis=unit(q[:,0]-q[:,6])
            top=q[:,3]
            outward=unit(q[:,3]-(q[:,0]+q[:,6])*.5)
        surface(tag,q,ww,'Leather')
        for i in [2,4]:
            seam=q[:,i]+outward*.059
            stitch('Sling_thread',seam,ww[:,i],.044,'Book',.58)
        i=len(q)-2
        for j in [i,i-2]:disc('Sling_rivet',q[j,3]+.028*outward[j],outward[j],.18,.105,ww[j,3])
        if sg>0:
            j=int(np.argmin(abs(top[:,2]-114.36)))
            x=axis[j];f=unit(outward[j]-x*(x@outward[j]));h=unit(np.cross(x,f))
            R=np.stack([x,f,h],1);C=q[j,3]+.19*f
            clasp_frame('Sling_adjuster',C,R,1.59,1.92,ww[j,3],.142)
            for l in [j+6,j+8,j+10]:
                disc('Sling_punch',q[l,3]+.015*outward[l],outward[l],.143,.048,ww[l,3],'Boot',9)
def belt(combat):
    if not combat:return
    start=len(M.parts);b=basis.belts()
    M.parts[start:]=[q for q in M.parts[start:] if q[-1]=='Waist']
    # A weathered cinch angles beneath the lowest scales.
    P,W,U,T,slot,tag=M.parts[-1]
    centre=P.reshape(b.shape);wt=W.reshape(*b.shape[:2],6,2)
    z=centre[:,:,2];centre[:,:,2]-=1.47+centre[:,:,0]*.095
    centre[:,:,2]=104.5+(centre[:,:,2]-104.5)*.8
    for j in (2,5):stitch('Waist_thread',centre[j],wt[j],.045,'Book',.62)
    i=len(b[0])-7
    C=centre[3,i];D=unit(C-[0,3.1,C[2]])
    clasp_frame('Waist',C+D*.17,faceframe(D),2.27,1.88,wt[3,i],.145)
    for i in [4,7,10,13]:
        C=centre[3,i];D=unit(C-[0,3.1,C[2]]);disc('Sizing_hole',C+.01*D,D,.13,.069,wt[3,i],'Sole',8)
def boots(sign):
    start=len(M.parts);basis.boots(sign)
    keep=[part for part in M.parts[start:]if part[-1]not in ('Cross_lace','Brass_buckle','Strap')]
    M.parts[start:]=keep
    P,W=keep[0][:2];p=P.reshape(-1,41,3);w=W.reshape(-1,41,6,2)
    side='l' if sign==1 else 'r';wt=solid('calf_'+side)
    def field(rows,cols,relief):
        I,J=np.broadcast_arrays(rows,cols)
        padp=np.pad(p[:,:-1],((0,0),(3,3),(0,0)),mode='wrap')
        def interp(r):return np.stack([map_coordinates(q,[I,J+3],order=1,mode='nearest') for q in r.transpose(2,0,1)],2)
        q=interp(padp);nn=unit(interp(norm(padp)))
        return q+nn*np.asarray(relief)[...,None],w[np.rint(I).astype(int),np.rint(J).astype(int)%40],nn
    # Reinforced toe, welt, vamp and heel lip.
    for i in (13,15,16):
        stitch('Boot_welt',p[i]+.12*norm(p)[i],w[i],.061,'Book' if i==15 else 'Leather',.54)
    x,y=square(8,20)
    vamp,vw,vn=field(12.1+.64*np.sin(x*np.pi)+y*3.12,(x-.5)*(13.+y*4),.14+.06*np.sin(y*np.pi))
    surface('Toe_cap',vamp,vw,'Boot')
    thin_tube('Toe_seam',vamp[0],.082,vw[0],'Leather',5)
    stitch('Toe_stitch',vamp[1]+.036*vn[1],vw[1],.045,'Book',.48)
    x,y=square(28,14);tongue,ww,nn=field(1.5+y*9.41,(-.5+x)*5.8,.217+.145*np.sin(x*np.pi))
    surface('Boot_tongue',tongue,ww,'Sole')
    for s in [-1,1]:
        edge,ew,en=field(1.65+y*9.47,s*(2.12+x*2.71),.244+.093*np.sin(x*np.pi))
        surface('Lace_guard',edge,ew,'Leather',s<0)
        stitch('Guard_thread',edge[:,-2]+en[:,-2]*.085,ew[:,-2],.051,'Book',.55)
    stations=np.array([1.88,2.76,3.45,4.15,4.81,5.33,6.27,8.25,10.41])
    rail,ww,nn=field(stations[:,None],np.array([[-2.69,2.69]]),.412)
    for i,row in enumerate(rail):
        for j,anchor in enumerate(row):
            r=faceframe(nn[i,j])
            disc('Eye_hole',anchor,nn[i,j],.247,.041,ww[i,j],'Sole',8)
            eye('Boot_eyelet',anchor+.038*nn[i,j],r,.239,.239,.078,ww[i,j])
            if i:
                b=rail[i-1,1-j]
                t=np.linspace(0.,1.,8);q=(1-t[:,None])*anchor+t[:,None]*b
                q[:,1]+=(.64+.22*j)*np.sin(np.pi*t)
                thin_tube('Lace',q,.119,np.stack([mix(ww[i,j],ww[i-1,1-j],v)for v in t]),'Boot',5)
    centre=rail[0].mean(0)+[0,1.,0]
    for s in [-1,1]:
        arch=np.linspace(0.,2*np.pi,17)
        curve=centre+np.stack([s*1.91*(1-np.cos(arch)),.39*np.sin(arch),.74*np.sin(arch)+.27*(1.-np.cos(arch))],1)
        thin_tube('Tie_loop',curve,.102,wt,'Boot',5)
        tail=centre+np.array([[0,0,0],[.52*s,.27,-.26],[2.16*s,.16,-2.2],[2.62*s,-.24,-4.1],[2.77*s,-.53,-5.3]])
        thin_tube('Tie_tail',tail,.118,wt,'Boot',5)
        thin_tube('Aglet',tail[-2:],.147,wt,'Brass',6)
    for z,cx,cy,rx in [(34.5,12.86,-1.55,7.61),(16.82,13.27,-.83,5.42)]:
        C=np.array([sign*(cx+rx),cy+.58,z])
        clasp_frame('Gaiter',C,faceframe(np.array([sign,0.,0.])),1.58,1.1,wt,.104)
