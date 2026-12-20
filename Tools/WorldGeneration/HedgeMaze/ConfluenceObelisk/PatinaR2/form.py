"""Confluence Court. All dimensions cm. The entrance looks along +Y in the drafting frame."""
import sys,math,json,bpy,numpy as np
from math import pi,tau,sqrt,cos,sin,exp,radians,atan2
from mathutils import Vector as V,Matrix
from mathutils.bvhtree import BVHTree
from pathlib import Path
from random import Random
cache=Path(sys.argv[-1])
rng=Random(12202026)
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
def unit(v):return v.normalized()
def mix(a,b,t):return (1-t)*a+b*t
def arc(a):return V((cos(a),0,sin(a)))
def plane(a):return V((cos(a),sin(a),0))
def seq(n):return [j/n for j in range(n+1)]
def rot(p,t):return Matrix.Rotation(t,3,'Z')@p
def bez(a,b,c,d,n):
    return [a*(1-t)**3+b*3*t*(1-t)**2+c*3*t*t*(1-t)+d*t**3 for t in seq(n)]
def bevelpath(points,r=.12,n=3):
    q=[points[0]]
    for a,b,c in zip(points,points[1:],points[2:]):
        p=b.lerp(a,r);s=b.lerp(c,r)
        q.extend([p*(1-t)**2+b*2*t*(1-t)+s*t*t for t in seq(n)])
    return q+[points[-1]]
# Atlas chart = a ruled surface with metric coordinates, never an overlapping trim.
charts=[];xyz=[];params=[];faces=[]
groups={}
def part(name,sheet,pivot=(0,0,0),mat=None):
    global group
    group=name
    groups[name]=dict(sheet=sheet,mat=mat or sheet,pivot=list(pivot))
def grid(rows,k,target=None,wear=None,density=1.,soft=False,periodic=False,phase=None):
    a=np.array(rows,dtype=np.float64)
    nv,nu,_=a.shape
    # Average arclength per column and row. Tiny bevel charts keep a usable filtering footprint.
    def spacing(axis):
        d=np.linalg.norm(np.diff(a,axis=axis),axis=2).mean(axis=1-axis)
        return np.r_[0,np.cumsum(np.maximum(.005,d))]
    u,w=spacing(1),spacing(0)
    vv,uu=np.meshgrid(w/w[-1],u/u[-1],indexing='ij')
    p=len(xyz)
    xyz.extend(a.reshape(-1,3).tolist())
    wear=np.broadcast_to(np.array(.45 if wear is None else wear,dtype=np.float32),(nv,nu))
    params.extend(np.column_stack([uu.flatten(),vv.flatten(),wear.flatten()]).tolist())
    idx=np.arange(nu*nv).reshape(nv,nu)+p
    quads=np.stack((idx[:-1,:-1],idx[:-1,1:],idx[1:,1:],idx[1:,:-1]),axis=-1).reshape(-1,4)
    flip=target is True
    if target is not None and not isinstance(target,bool):
        n=np.cross(a[:-1,1:]-a[:-1,:-1],a[1:,:-1]-a[:-1,:-1])
        vec=np.asarray(target)
        if vec.ndim>1:vec=vec[:nv-1,:nu-1,:]
        flip=np.sum(n*vec)<0
    if flip:quads=quads[:,::-1]
    charts.append(dict(group=group,k=k,p=p,n=nu*nv,nu=nu,nv=nv,f=len(faces),count=len(quads),
        a=float(u[-1]*density),b=float(w[-1]*density),soft=soft,periodic=periodic,
        seed=rng.random() if phase is None else phase))
    faces.extend(quads.tolist())
def pipe(path,r,k,sides=8,flat=1.,normal=None,ends=True,density=1.,soft=True,wear=.65):
    # Parallel transport rather than independent Frenet normals, so narrow curled metal never twists.
    path=[V(q) for q in path];N=len(path)
    rad=[r]*N if isinstance(r,(float,int)) else r
    rows=[];axis=None;wl=[]
    for i,p in enumerate(path):
        t=unit(path[min(i+1,N-1)]-path[max(0,i-1)])
        if axis is None or normal is not None:axis=V(normal) if normal is not None else t.orthogonal()
        axis=unit(axis-axis.dot(t)*t)
        if axis.length<.3:axis=unit(t.orthogonal())
        b=t.cross(axis)
        row=[p+rad[i]*(flat*cos(tau*f)*axis+sin(tau*f)*b) for f in seq(sides)]
        if ends and i==0:
            rows.append([p]*(sides+1));wl.append(.33)
        rows.append(row);wl.append(wear)
        if ends and i==N-1:
            rows.append([p]*(sides+1));wl.append(.33)
    grid(rows,k,False,np.array(wl)[:,None],density,soft,True)
def loft(center,profile,count,k,phi=0,density=1.,axis=Z,aspect=1.,soft=False,seal=True):
    axis=unit(axis)
    a=X if abs(X.dot(axis))<.9 else Y
    a=unit(a-a.dot(axis)*axis);b=axis.cross(a)
    rows=[];wl=[]
    profile=list(profile)
    if seal:profile=[(0,profile[0][1],.17)]+profile+[(0,profile[-1][1],.48)]
    for radius,z,wear in profile:
        rows.append([center+z*axis+radius*(a*cos(phi+t*tau)+b*sin(phi+t*tau)*aspect) for t in seq(count)])
        wl.append(wear)
    grid(rows,k,False,np.array(wl)[:,None],density,soft,True)
def stud(pos,axis,r,kind=25):
    loft(pos,[(.97*r,-.24*r,.4),(r,.11*r,.66),(.79*r,.34*r,.96),(.5*r,.52*r,.7)],8,kind,pi/8,.84,axis)
def strap(path,normal,profile,k,scale=1.,soft=False):
    rows=[];N=len(path)
    for i,p in enumerate(path):
        t=unit(path[min(i+1,N-1)]-path[max(0,i-1)])
        axis=unit(normal-t*normal.dot(t))
        side=t.cross(axis)
        rows.append([p+side*s+axis*d for s,d,w in profile])
    # u=side, v=tangent. Their cross product points out of the front.
    grid(rows,k,False,[w for s,d,w in profile],scale,soft)
# The pyramid is chamfered on four arrises. There is no stone inside the pointed passage.
def width(z):return 98.-.148*(z-66.)
def bevel(z):return 1.6+width(z)*.128
def depth(z):return width(z)*.815
def lip(z):return width(z)-bevel(z)
def opening(z):
    if z<=420.:return mix(28.3,22.2,(z-145.)/275.)
    t=min(1.,(z-420.)/68.)
    return 22.2*(1-.08*t-.92*t*t)
def inner(z):return opening(z)+4.25
def rough(x,z):
    return (.25*sin(x*1.77+z*.63)+.24*sin(.36*x-.15*z)+.17*cos(x*2.62-z*.18))
def chipping(side,z):
    return max(0.,rough(side*18,z)+.42)**2+sum(a*exp(-((z-b)/d)**2) for a,b,d in
        [(1.7,159+side*26,4.),(1.2,252+side*58,9.),(1.8,404+side*47,3.6)])
def facepoint(x,z,sg,d=0):
    return V((x,sg*(depth(z)+d),z))
def zs(a,b,h):return [mix(a,b,u) for u in seq(math.ceil((b-a)/h))]
part('01 · Tapered ashlar  |  Shaft','Shaft')
scaleU=[0,.027,.085,.19,.36,.53,.71,.86,.942,.982,1.]
def field(lo,hi,side,sx,hasOpening):
    levels=zs(lo,hi,3.0 if lo<440. else 4.2)
    rows=[];wear=[]
    for z in levels:
        start=inner(z) if hasOpening else 0.
        top=lip(z)
        layer=[];ww=[]
        for t in scaleU:
            x=sx*mix(start,top,t)
            bite=(t**17+(1-t)**17*int(hasOpening))*chipping(sx+side*.44,z)
            off=-bite*.73+rough(x,z)*.105*sin(pi*t)
            layer.append(facepoint(x,z,side,off));ww.append(.49+(.28-.18*bite)*(t**13+(1.-t)**13*int(hasOpening)))
        rows.append(layer);wear.append(ww)
    grid(rows,1,Y*side,wear,1.,True)
for side in (-1,1):
    for sx in (-1,1):
        field(63.,140.75,side,sx,False)
        field(140.75,420.,side,sx,True)
        field(420.,488.,side,sx,True)
        field(488.,588.,side,sx,False)
# Inner opening: beveled sill, narrow fluted jambs and continued pointed arch under the crown.
part('02 · Lancet  |  jambs, soffit and drip sill','Shaft')
for sx in (-1,1):
    for side in (-1,1):
        rows=[];wear=[]
        for z in zs(140.75,420,2.)+zs(420.,488.,1.75)[1:]:
            tip=max(0.,(z-420.)/68.)
            damage=chipping(sx+side*.44,z)*.73
            cross=[(5.14,-1.5-damage,.26),(4.25,.13-damage,.74),(3.68,.49,.89),(2.51,.15,.59),
                   (2.15,-.44,.28),(1.79,-.39,.28),(1.33,-.04,.79),(.83,-.24,.82),
                   (0.,-1.78,.61),(-.12,-2.78,.37),(-.12,-3.74,.45)]
            rows.append([facepoint(sx*(max(0.,opening(z)+dx)),z,side,dy) for dx,dy,w in cross])
            wear.append([w for dx,dy,w in cross])
        grid(rows,2,Y*side,wear,1.28)
    for start,stop in [(140.75,420.),(420.,488.)]:
        rows=[];ww=[]
        for z in zs(start,stop,2. if start<400. else 1.75):
            rows.append([V((sx*max(0.,opening(z)-.12),(2*t-1)*(depth(z)-3.74),z)) for t in seq(14)])
            ww.append([.29+.19*abs(2*t-1)**8 for t in seq(14)])
        grid(rows,3,-sx*X,ww,.81,True)
# Close over the apex between the left and right rebates. No facade or backplate in the void.
for side in (-1,1):
    grid([[facepoint(mix(-4.32,4.32,t),z,side,-1.26) for t in seq(5)] for z in [487.9,489.]],3,side*Y,density=.75)
    grid([[facepoint(mix(-inner(z),inner(z),t),z,side) for t in seq(16)] for z in [140.75,142.,144.8]],2,Y*side,density=.9)
grid([[V((mix(-29,29,u),mix(-66,66,v),144.76+.6*sin(v*pi))) for u in seq(12)] for v in seq(16)],2,Z,density=1.)
# Moulded sill on both faces.
for side in (-1,1):
    rows=[]
    for z,d in [(138.,-.8),(139.,.39),(140.2,2.1),(143.3,2.1),(144.3,1.6),(144.76,-1.5)]:
        rows.append([facepoint(mix(-32.6,32.6,t),z,side,d) for t in seq(32)])
    grid(rows,2,Y*side,np.array([.22,.67,.96,.53,.84,.42])[:,None])
# Long flanks and forty-five-degree arrises, cut to exactly the same section as the front.
part('03 · Tapered ashlar  |  flanks','Shaft')
for sx in (-1,1):
    for lower,upper in [(63.,344.),(344.,588.)]:
        rows=[];ww=[]
        for z in zs(lower,upper,4.):
            line=[];w=[]
            for t in seq(21):
                y=(2*t-1)*(depth(z)-bevel(z))
                bite=abs(2*t-1)**16*chipping(sx+.44,z)
                line.append(V((sx*(width(z)-bite*.47+rough(y,z)*.18),y,z)))
                w.append(.48+abs(2*t-1)**12*.36)
            rows.append(line);ww.append(w)
        grid(rows,1,X*sx,ww,.93,True)
        for side in (-1,1):
            rows=[]
            for z in zs(lower,upper,3.):
                c=bevel(z)
                rows.append([V((sx*(lip(z)+c*t-.94*t**9),side*(depth(z)-c*t-1.95*(1.-t)**10),z)) for t in [-.14,0,.14,.84,1.,1.15]])
            grid(rows,2,V((sx,side,0)),[.3,.72,.69,.76,.68,.26],.96)
# A caulk bed under the transition at the head and foot of the taper.
def square_course(profile,k,scale=1.):
    rows=[];ww=[]
    for w,h,z,d,g in profile:
        rows.append([V((x,y,z)) for x,y in [(-w+d,-h),(w-d,-h),(w,-h+d),(w,h-d),(w-d,h),(-w+d,h),(-w,h-d),(-w,-h+d),(-w+d,-h)]])
        ww.append(g)
    grid(rows,k,False,np.array(ww)[:,None],scale,False,True)
square_course([(98,80,62,15,.27),(100,82,63,15,.48),(100,82,65,15,.81),(98,80,66.5,14,.76),(96,78,66.9,14,.28)],2)
square_course([(20,16,582.6,4,.32),(22.3,18.5,584,3.9,.73),(22.6,18.7,587,4,.83),(21.7,17.8,589.,4,.71)],2)

# Faceted foot, three visible courses. The serpentine bedding extends 3 cm below the paving.
part('04 · Octagon  |  foundation and coping','Plinth')
def edge(k,r,t):return plane((k-.5)*pi/4).lerp(plane((k+.5)*pi/4),t)*r
def course(profile,blocks,count,k):
    for j in range(8):
        for cut in range(blocks):
            scars=[(rng.uniform(.023,.97),rng.uniform(.01,.079),rng.uniform(.3,2.),rng.uniform(.1,.95)) for i in range(5)]
            rows=[];wear=[]
            for h,(r,z,shine) in enumerate(profile):
                layer=[];ww=[]
                for t in seq(count):
                    u=h/(len(profile)-1)
                    bite=sum(v*exp(-((t-a)/b)**2-((u-y)/.19)**2) for a,b,v,y in scars)
                    bevel=abs(t*2-1)**20
                    chip=shine*(.35*bevel+bite+.09*rng.random())
                    f=(cut+t)/blocks+(.17+.29*shine+rng.random()*.025)*(1.-2.*t)/(.766*r)
                    layer.append(edge(j,r-chip,f)+Z*(z+chip*(.44-u)))
                    ww.append(shine*(1.-.4*bevel))
                rows.append(layer);wear.append(ww)
            grid(rows,k,plane(j*pi/4),wear)
            for col,sgn in [(0,-1),(-1,1)]:
                side=[[q[col],q[col]-plane(j*pi/4)*3.4] for q in rows]
                grid(side,8,sgn*plane(j*pi/4+pi/2),density=.6)
loft(V(),[(133.,-3.,.13),(134,7.,.19),(127.,11.,.12),(125.9,39.,.25),(134.,45.,.26),(136.,52.,.25),(127.,54.,.37)],8,8,pi/8,.71,seal=False)
course([(132.,-3.,.24),(143.,-1.,.5),(143.4,4.8,.39),(142.8,6.,.88),(140.2,7.,.92),
        (138.,7.25,.42),(136.,9.1,.56),(133.,10.6,.83),(131.,11.35,.78),(128.,11.7,.46),(126.,12.2,.19)],1,48,4)
course([(126.,11.,.23),(129.,12.,.67),(129.1,13.7,.92),(127.95,15.,.32),(127.95,40.6,.47),(129.4,41.8,.91),(130.,43.3,.61),(126.,43.8,.28)],2,12,4)
course([(126.,41.,.27),(130.,42.,.83),(132.,43.7,.61),(134.,44.6,.73),(136.,44.9,.34),(139.,46.1,.87),(139.3,50.6,.57),
        (138.85,51.88,.87),(137.2,52.84,.91),(130.,53.15,.57),(127.3,53.57,.36),(125.6,54.06,.23)],2,32,4)
course([(118.,51.,.31),(124.,53.,.62),(125.,54.6,.88),(125.,60.,.44),(124.,62.25,.73),(122.,63.2,.88),(119.,64.,.65),(105.,64.23,.41)],1,42,4)
# Fill the central bed under the narrower chamfered shaft with two slab halves.
for s in [-1,1]:
    grid([[V((s*mix(0,112,t),mix(-1.,1.,v)*min(110.,151.-t*112.),64.08)) for t in seq(24)] for v in seq(30)],4,Z,density=.86)
# The last top ring covers the bevel corners, bridging the circular bed to the stone throat.
grid([[edge(k//12,r,k%12/12)+Z*z for k in range(97)] for r,z in [(105,64.22),(97,64.33),(80.,64.32),(63.,64.3)]],4,Z,density=.84,periodic=True)
part('05 · Octagon  |  blind quatrefoil arcade','Plinth')
def frame(center,xaxis,normal,outline,profile,k):
    rows=[];wear=[]
    for r,d,w in profile:
        rows.append([center+normal*d+(xaxis*x+Z*z)*r for x,z in outline]);wear.append(w)
    grid(rows,k,False,np.array(wear)[:,None],1.23,False,True)
def pier(j,s):
    n=plane(pi*j/4);x=Z.cross(n)
    c=n*118.22+x*(24.50*s)+Z*27.6
    # Resting lancet, limestone fillets, inner shadow channel, sinking into the supporting blocks.
    half=[(0,-12.95),(13.7,-12.95),(16.04,-12.3),(16.33,-10.75),(16.33,-2.1)]
    half+=[(16.33*(1-u**1.77),-2.1+15.55*(1.17*u-.17*u*u)) for u in seq(11)[1:]]
    outline=half+[(-a,z) for a,z in half[-2::-1]]
    frame(c,x,n,outline,[(1.084,-.68,.32),(1.064,1.29,.65),(1.021,2.29,.89),(.966,2.33,.75),(.922,1.61,.34),(.877,1.33,.36),(.846,1.79,.93),(.798,1.03,.36),(.782,.18,.16)],5)
    # Split-lobe trefoil stone tracery over a dark recess, with a chased bronze seed.
    hub=c-Z*2.20
    flower=[(8.25*(1.+.255*cos(4*a))*cos(a),8.25*(1.+.255*cos(4*a))*sin(a)) for a in [tau*t for t in seq(40)]]
    frame(hub,x,n,flower,[(1.08,-.21,.2),(1.04,1.42,.66),(.98,2.21,.92),(.91,2.37,.85),(.85,1.12,.42),(.775,.73,.39),(.77,.18,.27)],5)
    for i in range(4):
        d=x*cos(i*pi*.5)+Z*sin(i*pi*.5)
        side=d.cross(n)
        rows=[]
        for t in seq(5):
            r=.08+1.56*sin(pi*t)**.72
            rows.append([hub+d*(1.+6.4*t)+n*(.02+1.51*sin(pi*t)**.63*(1-.89*abs(a)))+side*r*a for a in [-1.,-.12,.12,1.]])
        grid(rows,5,n,density=1.12)
for j in range(8):
    for s in [-1,1]:pier(j,s)
    for radius,origin in [(2.5,plane(j*pi/4)*118.9),(4.6,plane((j+.5)*pi/4)*126.94)]:
        profile=[(radius*w,z,wear) for w,z,wear in [(1.31,10.9,.18),(1.32,13.4,.73),(1.24,14.3,.9),(1.,15.8,.42),(.92,16.7,.57),
                  (.88,37.2,.65),(1.,38.4,.82),(1.18,39.,.48),(1.37,40.55,.93),(1.35,42.2,.53),(1.21,43.7,.32)]]
        loft(origin,profile,12,5,density=.96)
part('06 · Octagon  |  pegged shadow beads','Bronze')
for j in range(8):
    n=plane(j*pi/4)
    for s in [-1,1]:stud(n*118.42+Z.cross(n)*(24.50*s)+Z*25.4,n,1.64)
    for z,r in [(10.96,131.),(44.29,134.4)]:
        pipe([edge(j,r,t)+Z*z for t in [0.,.01,.99,1.]],.52,23,6,density=.94)
# The recessed black metal arris carries a raised, hand-laid briar stem.
part('07 · Four chased thorn staves','Bronze')
def corner(s,face,z,h=0.):
    c=bevel(z)
    return V((s*(width(z)-c*.5),face*(depth(z)-c*.5),z))+V((s,face,.267)).normalized()*h
for s in [-1,1]:
    for side in [-1,1]:
        n=unit(V((s,side,.267)))
        t=unit(V((s,-side,0)))
        rows=[]
        for z in zs(67.,583.,8.):
            rad=bevel(z)*.697
            rows.append([corner(s,side,z,h)+t*(a*rad) for a,h in [(-1.024,-1.2),(-1.01,.91),(-.97,1.55),(-.86,1.60),(-.832,.41),(.832,.41),(.86,1.6),(.97,1.55),(1.01,.91),(1.024,-1.2)]])
        grid(rows,21,n,[.12,.45,.94,.85,.15,.15,.85,.94,.45,.12],1.04)
        for a in [-.91,.91]:
            line=[corner(s,side,z,1.61)+t*(a*bevel(z)*.697) for z in zs(67.5,583.,21.)]
            pipe(line,.38,22,6,density=.95)
        def vine(z):
            q=(z-67.)*.082+s*.71
            return corner(s,side,z,1.12)+t*(.255*bevel(z)*sin(q))
        zz=zs(71.,581.,2.35)
        pipe([vine(z) for z in zz],[.43+.031*bevel(z) for z in zz],22,8,normal=n)
        for i in range(26):
            z=75+i*18.8
            l=(-1)**i;u=bevel(z)*.433
            p=vine(z);end=corner(s,side,z+16.3,1.62)+l*t*u*.76
            curve=bez(p,p+Z*6.9+t*(u*l),end+t*l*1.4-Z*4.,end,7)
            pipe(curve,[.45,.5,.49,.42,.34,.28,.16,.013],22,6,normal=n)
            if i%3==0:
                stud(corner(s,side,z+8.,1.)-l*t*u*.81,n,.75,25)
            if i%2==0:
                start=curve[3]
                pipe([start,start+t*l*.53+Z*.46,start+t*l*1.44+Z*2.54],[.3,.45,.022],22,5,normal=n)
# Golden pyramidion with a recessed dark collar and gold capped arrises.
part('08 · Pyramidion and frieze','Bronze')
square_course([(21.8,17.5,584.2,3.7,.33),(23.8,19.24,586.,3.4,.92),(23.8,19.24,587.,3.4,.75),
               (22.26,18.,588.2,3.1,.31),(22.27,18.,592.,3.1,.42),(23.12,18.7,593.,3.5,.95),(22.8,18.34,594.,3.49,.72)],21)
square_course([(22.7,18.3,593.6,3.44,.7),(21.3,17.45,596.7,3.4,.59),(5.,4.3,631.,.81,.56),(.38,.32,640.,.05,.92)],26,1.24)
for s in (-1,1):
    for side in (-1,1):
        pipe([V((s*xx,side*yy,z)) for xx,yy,z in [(21.36,16.9,594),(4.64,3.83,631),(.26,.2,640.1)]],[.91,.52,.15],22,7)
        stud(V((s*15.7,side*18.09,590)),side*Y,1.22)
for side in [-1,1]:
    pipe([V((0,side*y,z)) for z,y in [(594,18.44),(629,5.1),(639.9,.25)]],[.73,.38,.12],22,6)
    for i in [-1,1]:
        pipe([V((x*i,side*mix(18.48,4.38,(z-594.)/37.),z)) for x,z in [(0,596),(5.85,605),(0,617)]],.43,22,6)
loft(V((0,0,639.87)),[(.44,0.,.57),(.30,.53,.95),(.05,.83,.92)],8,22)


# The entire aureole lies in the vertical XZ plane, fixed at two cast triangular corbels.
part('09 · Split halo  |  chase and scale','Bronze')
O=Z*432.;R=164.
def locus(deg,r=R,depth=0.):return O+arc(radians(deg))*r+Y*depth
for start,end,top in [(99.25,231.2,0),(-51.2,40.5,1)]:
    phase=rng.random()
    # Separate the central chase and the two proud polished lips.
    profile=[(-3.78,-2.38,.96),(-3.45,-2.41,.82),(-3.14,-1.8,.22),(-2.7,-1.79,.46),
             (2.7,-1.79,.46),(3.14,-1.8,.22),(3.45,-2.41,.82),(3.78,-2.38,.96),
             (4.48,-1.72,.77),(4.48,1.72,.62),(3.78,2.38,.96),(3.45,2.41,.82),
             (3.14,1.8,.22),(2.7,1.79,.45),(-2.7,1.79,.45),(-3.14,1.8,.22),(-3.45,2.41,.91),
             (-3.78,2.38,.96),(-4.48,1.72,.73),(-4.48,-1.72,.48),(-3.78,-2.38,.96)]
    # Concentrate added vertices around blows and the two broken ends.
    angles=[mix(start,end,t) for t in seq(round((end-start)*1.4))]
    for a0 in (103.2,118.,148.6,167.3,217.,-33.,-16.,12.,37.8,start,end):
        for t in range(-9,10):
            a=a0+t*.149
            if start<a<end and min(abs(a-q) for q in angles)>.073:angles.append(a)
    angles.sort()
    rows=[]
    for theta in angles:
        m=1.-min(1.,abs(theta-(start,end)[top])/1.26)
        rows.append([locus(theta+m*m*(.14*r+.16*y+.17*cos(r*1.74+y)),R+r,y) for r,y,w in profile])
    # The profile goes from inside to outside across the face. U radial x V angular = -Y.
    grid(rows,24,False,[w for r,y,w in profile],1.32,False,True,phase)
    for row,theta,sign in [(rows[0],start,-1),(rows[-1],end,1)]:
        grid([row,[locus(theta)]*len(profile)],25,arc(radians(theta)+sign*pi/2),density=.86)
    for j in range(math.ceil(start/15),int(end//15)+1):
        a=j*15
        t=arc(radians(a)+pi/2)
        if j%2==0:
            pipe([locus(a,R+5.64),locus(a,R+4.24),locus(a,R+1.0),locus(a,R-5.),locus(a,R-28.)],
                 [1.43,1.48,1.09,1.31,.12],22,6,normal=Y)
            for s in (-1,1):stud(locus(a,R,2.29*s),s*Y,2.14,25)
            for u in (-1,1):
                pipe([locus(a,R-3.)+t*u*5,locus(a,R-6.)+t*u*.93,locus(a,R-9.)],[.12,.84,.55],22,6,normal=Y)
        else:
            for side in (-1,1):
                stud(locus(a,R,side*1.69),side*Y,1.7,25)
    # Small collars straddling the broken termini.
    for a in (start+1.74,end-1.74):
        spoke=arc(radians(a))
        section=[(5.23,-2.34),(4.2,-3.02),(-4.2,-3.02),(-5.23,-2.34),(-5.23,2.34),(-4.2,3.02),(4.2,3.02),(5.23,2.34),(5.23,-2.34)]
        grid([[locus(theta,R+r*w,y*w) for r,y in section] for theta,w in [(a-.42,.72),(a-.34,1.),(a+.34,1.),(a+.42,.72)]],22,True,density=1.)
part('10 · Tendril brackets and rosettes','Bronze')
for sign in [-1,1]:
    end=locus(231.2 if sign<0 else -51.2)
    root=V((sign*(width(end.z)-2.),0,end.z))
    stem=V((sign*(width(end.z-62.)-1),0,end.z-62.))
    for off in [-4.,4.]:
        pipe([root+Y*off,end+Y*off*.44,end+(X*sign*4)+Y*off*.35],[3.63,2.94,1.03],23,8,normal=Y)
        path=bez(stem,stem+Z*40-X*sign*5,end-Z*8-X*sign*11,end,20)
        pipe([p+Y*off for p in path],[mix(2.76,1.64,t) for t in seq(20)],23,8,normal=Y)
        curl=bez(root-Z*23,end-Z*28-X*sign*2,end-Z*1.-X*sign*9.,root,16)
        pipe([p+Y*off for p in curl],1.17,22,7,normal=Y)
    for z in (root.z,stem.z):
        p=V((sign*width(z),0,z))
        loft(p,[(10.8,-1.68,.43),(10.7,.66,.63),(9.73,1.33,.88),(6.8,1.42,.5),(5.92,1.97,.93)],16,23,axis=sign*X)
        for angle in (pi/2,pi*1.5):
            stud(p+Z*(sin(angle)*8.),sign*X,1.12,25)
    for j in [-1,1]:
        stud(end+j*Y*3,j*Y,3.15,25)
        pipe([end+j*Y*3.24+arc(tau*t)*4.33 for t in seq(18)],.77,22,6,normal=Y,ends=False)
# Cinch loops carry four independent pleated strips. Cloth hangs under gravity from the cast metal shoulder.
for strip,(deg,L,W) in enumerate([(177.,140.,14.6),(184.,164.,9.4),(332.,86.,11.2),(338.,101.,8.8)]):
    top=locus(deg)
    t=arc(radians(deg)+pi/2)
    side=1 if top.x>0 else -1
    part('11 · Veil clamps','Bronze')
    for offset in (-W*.32,W*.32):
        path=[top+offset*t+arc(radians(deg))*5.16*cos(tau*u)+Y*3.36*sin(tau*u) for u in seq(16)]
        pipe(path,.63,23,6,normal=t,ends=False)
        stud(top+offset*t-Y*3.37,-Y,1.19,25)
    part('12 · Mourning veil %d'%(strip+1),'Relic',top,'Silk')
    rows=[];seed=.083+strip*.239
    for v in seq(56):
        row=[]
        for u in seq(16):
            a=u*2-1.
            fold=sin(3.66*pi*u+v*1.83+strip)+.42*sin(7*pi*u-v*2.6)
            lateral=a*(.53+.26*v)*(1.-v**8*.43)*W
            # Turn cloth over the front edge of the ring in the first few cm.
            fall=v*L
            drift=side*(-5.8*v+5.2*sin(8*v+strip)*v)
            ripple=(1.+2.25*v)*fold
            hem=v**8*(.54+.46*sin(20*u+strip*3))*L*.082
            loc=top+V((lateral+drift,-2.92+4.5*v*sin(v*7+deg)+ripple,-fall+hem))
            if fall<8.:
                contact=top+t*(a*W*.5)-Y*(2.5+fold*.23)-Z*fall
                loc=contact.lerp(loc,fall/8.)
            row.append(loc)
        rows.append(row)
    grid(rows,41,-Y,density=1.12,soft=True,phase=seed)
# Pointed ledge supporting the cable. The lower assembly has its pivot at the cable shackle.
part('13 · Arch keystone and fairlead','Bronze')
loft(Z*478.,[(1.72,-2.5,.69),(3.72,-1.,.81),(3.72,.73,.48),(4.95,2.,.92),(6.,4.8,.47),
              (5.,7.2,.74),(3.7,12.6,.4)],12,23)
def link(p,w,h,r,turn=0):
    tangent=plane(turn)
    pipe([p+w*cos(tau*u)*tangent+Z*h*sin(tau*u) for u in seq(22)],r,22,7,normal=Z.cross(tangent),ends=False)
link(Z*473.7,3.3,4.5,.92)
susp=V((0,0,470.))
part('14 · Plumb  |  cable, ferrules and crown','Bronze',susp)
link(Z*467.4,2.74,4.62,.71,pi/2)
loft(V(),[(.5,356.,.47),(.59,460.,.63),(.87,462.,.93),(.73,464.2,.53)],10,22)
for j in range(3):
    pipe([V((.55*cos(tau*(t*18+j/3)),.55*sin(tau*(t*18+j/3)),mix(359.,462.,t))) for t in seq(180)],.116,23,4,ends=False,density=.7)
loft(V(),[(1.9,346.,.66),(2.7,348.,.91),(2.12,350.,.43),(3.6,352.,.62),(4.1,354.,.88),
         (3.52,356.,.69),(1.83,357.7,.57),(1.11,361.,.84),(.63,363.,.41)],16,22)
link(Z*347.55,3.28,4.18,.7)
loft(V(),[(16.76,313.65,.49),(17.74,315.22,.97),(17.6,317.26,.67),(16.4,318.28,.42),
          (5.79,340.,.62),(5.92,341.1,.94),(5.95,342.41,.74),(4.92,343.4,.26),(2.39,344.05,.82)],8,26,pi/8,1.37)
for j in range(8):
    ray=plane((j+.5)*pi/4)
    pipe([Z*z+ray*r for z,r in [(315.,17.4),(318.,16.75),(339.7,6.1),(342.,5.7)]],[.94,.87,.58,.43],22,6)
    n=plane(j*pi/4);t=Z.cross(n)
    pipe([n*r+Z*z+t*w for w,r,z in [(0,14.81,320.1),(2.41,12.85,324.32),(0.,8.37,334.),(-2.41,12.85,324.32),(0.,14.81,320.1)]],.36,22,6,normal=n,ends=False)
    stud(n*15.94+Z*316.65,n,.84,25)
    # Gold prongs run down only at the facets, with a heavy point guard at the bottom.
    pipe([Z*z+ray*r for z,r in [(315.,16.65),(309.,16.97),(286.,13.67),(241.,7.65),(206.,2.91),(195.,1.04)]],
         [.96,.94,.37,.28,.39,.51],22,6)
loft(V(),[(.095,190.5,.9),(1.9,199.45,.55),(2.92,204.,.77),(3.02,205.5,.93),(2.74,206.,.56)],8,22,pi/8)
part('15 · Plumb  |  sea glass','Relic',susp,'Glass')
# Diamond-cut, flat faces separated by narrow bevels. Each side is an independent UV facet.
for j in range(8):
    a=plane((j+.5)*pi/4);b=plane((j+1.5)*pi/4)
    rows=[]
    for r,z in [(1.28,195.),(2.89,206.),(7.69,241.),(13.70,286.),(16.87,309.6),(16.6,314.),(15.25,316.)]:
        rows.append([Z*z+r*a.lerp(b,t) for t in (0.,.027,.5,.973,1.)])
    grid(rows,40,a+b,[.93,.67,.41,.68,.94],1.53,False)
for r,z,n in [(1.28,195.,-Z),(15.25,316.,Z)]:
    rim=[Z*z+plane((i+.5)*pi/4)*r for i in range(9)]
    grid([rim,[Z*z]*9],40,n,density=.75)


# Apply displacement in the common drafting space, then drape the moss on the eroded substrate.
for script in ('erosion.py','growth.py'):
    path=Path(__file__).with_name(script)
    exec(compile(path.read_text(encoding='utf8'),str(path),'exec'))
# Conservative per-corner occlusion using actual nearby faces. Skip thin transparent leaves of silk.
P=np.asarray(xyz,'f')
Q=np.asarray(faces,'i')
uv=np.asarray(params,'f')
mask=np.ones(len(Q),bool)
for c in charts:
    if c['k']>=40:mask[c['f']:c['f']+c['count']]=False
T=np.concatenate((Q[:,[0,1,2]],Q[:,[0,2,3]]),axis=0)
e1=P[T[:,1]]-P[T[:,0]];e2=P[T[:,2]]-P[T[:,0]]
fn=np.cross(e1,e2);area=np.linalg.norm(fn,axis=1)
good=area>1.e-7
bvh=BVHTree.FromPolygons(P.tolist(),T[good & np.tile(mask,2)].tolist(),all_triangles=True)
smooth=np.zeros_like(P)
fn/=np.maximum(area[:,None],.0000001)
for i in range(3):np.add.at(smooth,T[:,i],fn)
for c in charts:
    if c['periodic']:
        a=np.arange(c['p'],c['p']+c['n'],c['nu'])
        b=a+c['nu']-1
        smooth[a]+=smooth[b];smooth[b]=smooth[a]
smooth/=np.maximum(np.linalg.norm(smooth,axis=1)[:,None],1.e-7)
ao=np.ones(len(P),dtype='f')
def hemisphere(n):
    for i in range(n):
        t=(i+.5)/n;a=2.399963*i
        yield sqrt(1.-t)*cos(a),sqrt(1.-t)*sin(a),sqrt(t)
dirs={s:list(hemisphere(s)) for s in [16,32,40]}
print('Casting contact occlusion',len(P),'corners',len(charts),'charts',flush=True)
for c in charts:
    k=c['k']
    count,dist=(40,28.) if k<10 else ((32,7.25) if k in (21,24,26) else (16,4.15))
    for i in range(c['p'],c['p']+c['n']):
        n=V(smooth[i]);p=V(P[i])
        if n.length<.15:continue
        tangent=unit(n.orthogonal());across=n.cross(tangent)
        light=0.
        origin=p+n*(.026 if k<10 else .009)
        for x,y,z in dirs[count]:
            d=tangent*x+across*y+n*z
            hit=bvh.ray_cast(origin,d,dist)[3]
            blocked=0. if hit is None else (1.-hit/dist)**1.5
            if 0.<p.z<20. and d.z<-.001:blocked=max(blocked,1.+p.z/d.z/22.)
            light+=blocked
        ao[i]=max(.125,1.-.98*light/count)
    if c['periodic']:
        a=np.arange(c['p'],c['p']+c['n'],c['nu'])
        b=a+c['nu']-1
        ao[a]=ao[b]=(ao[a]+ao[b])*.5
np.savez(cache/'surface.npz',P=P,Q=Q,UV=uv,AO=ao,N=smooth,loss=np.asarray(loss,dtype="f"))
(cache/'charts.json').write_text(json.dumps(dict(groups=groups,charts=charts),ensure_ascii=False),encoding='utf8')
print('Form ready',flush=True)
