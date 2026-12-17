"""Five scroll-arm standard, coal basket and separate pieces of charred timber."""
def coal(at,w,d,h,seed,rough=False):
    r=random.Random(seed)
    tag=12.07+.81*r.random()
    ap=r.random()*tau
    n=(8,6,5)[level];old=None
    for k,(z,f,mask) in enumerate([(-.72,.57,.96),(-.28,.99,.83),(.34,.94,.52),(.8,.62,.13)] if level<2 else [(-.48,.84,.82),(.79,.56,.23)]):
        loop=[]
        for j in range(n):
            a=tau*(j+r.uniform(-.095,.095))/n
            u=r.uniform(.74,1.12)
            loc=radial(at,ap,w*f*u*cos(a),h*(z+r.uniform(-.22,.22)),d*f*u*sin(a))
            loop.append(point(loc,tag,mask*r.uniform(.8,1.)))
        if old:bridge(old,loop,False)
        else:cap(loop,True)
        old=loop
    cap(old)
def timber(cx,cy,z,length,radius,ang,lift,seed):
    rand=random.Random(seed);n=(11,8,6)[level]
    a=V((cx,cy,z));d=xy(ang,length,lift)
    v=xy(ang+pi/2,1)
    w=d.normalized().cross(v)
    prev=None
    sections=9 if level==0 else 5
    noise=[rand.uniform(.75,1.1) for _ in range(n)]
    tag=15.13+.73*rand.random()
    for i in range(sections):
        t=i/(sections-1)
        center=a+d*(t-.5)
        ring=[]
        for j in range(n):
            b=tau*j/n+t*.2
            rad=noise[j]*radius*(1.-.22*t)*rand.uniform(.88,1.08)
            p=center+v*rad*cos(b)+w*rad*sin(b)
            if i in [0,sections-1]:p+=d.normalized()*rand.uniform(-2.,2.)
            ring.append(point(p,tag,.19+.75*max(0.,-sin(b))+.16*rand.random()))
        if prev:bridge(prev,ring,False)
        else:cap(ring,True)
        prev=ring
    cap(prev)
    if not level:
        for side in [-1,1]:
            # Short fissures where the bark opens along the length of the split.
            for j in range(3):
                t=rand.uniform(-.26,.18);start=.20 if side==1 else pi-.20
                b=start+rand.uniform(-.62,.48)
                ps=[]
                for k in range(7):
                    aa=b+rand.uniform(-.072,.072)
                    ps.append(a+d*(t+.022*k)+(.86-.05*k/7.)*radius*(v*cos(aa)+w*sin(aa)))
                tube(ps,[.035,.15,.18,.09,.16,.17,.05],13.51,5)

def basket(lod,detail=False):
    start(lod)
    z=V((0,0,0));n=(48,26,14)[lod];wire=(10,7,5)[lod]
    # A proper stepped limestone socle with a drip recess. The feet key into the cap.
    shape=[(39.6,0,.15),(41.8,1.2,.55),(41.8,5.4,.55),(41.1,6.2,.98),(38.6,7.8,.74),
           (37.2,8.4,.15),(36.1,10,.4),(36.1,17,.55),(37,18.6,.76),(39,20,.26),
           (39.4,21,.94),(39.4,23.8,.75),(37.8,25,.78)]
    lathe(z,shape if lod!=2 else shape[::2],8,.417,pi/8,True)
    if lod<2:
        for h,r in [(8.6,37),(18.5,37)]:tube([xy(i*pi/4+pi/8,r,h) for i in range(8)],.56,1.72,6,True)
    # Central fluted support, layered bearing rings and three bowed forged braces.
    lathe(z,[(13.9,24.7),(14,27,.88),(11,29,.64),(7.5,34,.35),(5.5,44),
         (5.4,51),(7.4,54,.84),(8.1,58,.58),(6.,62,.77),(5.3,72),(9.8,78),(15.,80,.36)],
         n,10.36,flutes=8,depth=.058)
    for h,r in [(28,12.6),(53,7.3),(61,7.45),(77,11.)]:
        ferrule(up*h,r,1.52,11.67,max(12,n//2))
    # The bowl has a wall, a separate fire-clay liner, a rolled lip and a shadowed ash bed.
    lathe(z,[(12.,78,.23),(17.,80,.89),(24.,84,.45),(30.,89,.7),(34.,94,.45),(35.,96,.94),
             (35.,98,.96),(32.8,98,.41),(31.,94,.16),(26.,89,.1),(16.,85,.2)],n,10.53)
    lathe(z,[(19,85),(29.,92,.9),(32.6,98,.92),(31.,100,.84),(24.,101,.71),(14.,101.8,.74)],n,13.31)
    for i in range(3):
        a=i*tau/3+pi/6
        def Q(r,h,b=0):return radial(z,a,r,h,b)
        foot=Q(28.3,25.)
        lathe(foot,[(4.9,-.28),(5.,1.6,.96),(4.2,2.7,.57),(3.1,4.3,.48)],(16,10,7)[lod],10.8)
        path=curve([Q(28.3,27.),Q(32.,38.),Q(14.,46.),Q(15.,61.)],(13,8,4)[lod])
        path+=curve([Q(15.,61.),Q(15.,81.),Q(31.,77.),Q(34.,95.8)],(14,8,5)[lod])[1:]
        tube(path,[2.73-.96*sin(pi*k/(len(path)-1)) for k in range(len(path))],10.56,wire,oval=.79,ref=xy(a+pi/2,1.))
        if lod<2:
            # A return scroll with an anchored heel, buckle and peened buttons.
            path=curve([Q(16,68),Q(10,48),Q(39,50),Q(32,64)],13)
            path+=curve([Q(32,64),Q(28,71),Q(21,62),Q(27,60)],10)[1:]
            tube(path,1.18,10.41,wire)
            bead(path[-1],1.89,11.42)
            tube(curve([Q(15.,59.),Q(13,55),Q(11,55),Q(6,57)],7),1.35,10.63,wire)
            ferrule(Q(15.,61.),2.72,3.,11.66,12)
            for side in [-1,1]:bead(Q(28.3,26.8,3.25*side),.76,11.3,.7)
    for h,r,t in [(81,18,1.45),(92,32,1.5),(97,34.6,2.07),(114.5,38.6,1.7)]:
        torus(up*h,r,t,10.63,n,wire)
    if lod<2:
        for h,r in [(94.,34.),(99.,35.25),(112.4,38.4),(116.,38.8)]:
            torus(up*h,r,.59,11.6,n,6)
    for j in range(12):
        a=j*tau/12
        def Q(r,h,b=0):return radial(z,a,r,h,b)
        tube([Q(33,92),Q(35.8,98),Q(37,106),Q(39,115),Q(39,117)],1.48,10.66,wire,oval=.70,ref=xy(a+pi/2,1.))
        if lod<2:
            for sign in [-1,1]:
                tube(curve([Q(37,103),Q(38.,109,3*sign),Q(38.,108,7.*sign),Q(37.4,114,10.*sign)],(9,5)[lod]),.78,10.4,6)
            bead(Q(36.9,98),1.15,11.75)
            bead(Q(40.1,114.5),1.26,11.76)
        if j%2:
            lathe(Q(39,115),[(1.5,0),(2.4,2.9,.76),(1.6,4.3,.7),(.08,9.1,.97)],6,11.46,flat=True)
    if not lod:
        for j in range(12):
            a=tau*(j+.5)/12
            p=[xy(a,16.,79.),xy(a,24.,83.8),xy(a,30.3,89.),xy(a,33.,93.)]
            tube(p,[.6,1.41,1.6,.7],10.63,7)
    # Individual clinkers, black crust and hotter fractured undersides.
    rand=random.Random(1715)
    for layer,count in enumerate([(39,21,12),(19,12,7),(10,7,5)][lod]):
        for j in range(count):
            a=tau*(j*.61803398875+layer*.31)
            rad=sqrt((j+.5)/count)*[29,24,17][layer]
            c=xy(a,rad,100.+layer*4.5+rand.uniform(-1.4,1.5))
            w=rand.uniform(4.9,7.7)*(1+lod*.33)
            coal(c,w,w*rand.uniform(.60,1.),rand.uniform(3.,6.3),394*layer+j)
    if detail:
        # A staggered apron of ash-coated clinker hides the flat lip of the hot liner.
        edge=random.Random(1751)
        for course,count in enumerate([(36,28),(26,19),(14,10)][lod]):
            for j in range(count):
                phi=tau*(j+.5*course+edge.uniform(-.12,.12))/count
                p=xy(phi,[30.55,26.0][course]+edge.uniform(-.42,.42),
                     [100.25,102.65][course]+edge.uniform(-.7,.55))
                size=edge.uniform(3.65,4.65)*(1+.275*lod)
                coal(p,size,size*.87,edge.uniform(2.6,4.2),6083+j+course*121)
    for i,args in enumerate([(-5,-7,107,43,5.3,.23,2.),(6,8,108,39,5.2,.42,-3.),
                             (-7,1,115,37,4.25,2.19,-4.),(7,-2,114.5,35,4.67,1.96,3.),(1,-1,120.3,31,3.22,.42,-2.)]):
        timber(*args,198+i)
    emit('SM_HM_A35_CryptBrazier'+('_LOD%d'%lod if lod else ''),(4.3+1.3*lod,0,0))


def candelabrum(lod):
    start(lod)
    n=(34,20,10)[lod];wire=(10,7,5)[lod];cnt=(17,10,6)[lod];o=V((0,0,0))
    # Cast and rolled iron. Three separately shoed feet lock into the lower knop.
    for j in range(3):
        a=j*tau/3+.19
        def P(r,h):return xy(a,r,h)
        lathe(P(26,0),[(3.6,0,.2),(3.9,1,.88),(3.46,2.3,.48),(2.28,3.4,.81)],max(8,n//2),10.45)
        path=curve([P(26,2),P(29,16),P(7,14),P(2.5,34)],cnt)
        tube(path,[2.23-.77*sin(pi*i/cnt) for i in range(cnt+1)],10.61,wire,oval=.73,ref=xy(a+pi/2,1))
        if lod<2:
            tube(curve([P(12,19.7),P(6,12),P(23,5.9),P(18,14)],cnt),.86,10.76,wire)
            bead(P(18,14),1.18,11.68)
            torus(P(26,1.25),3.79,.42,11.44,12,6)
    shaft=[(3.1,16,.8),(4.8,20,.76),(2.8,25,.4),(3.5,30),(5.1,34,.82),
           (3.7,37,.48),(2.55,43),(1.8,51,.57),(1.84,78),(2.68,82,.75),(3.27,85),
           (4.2,88,.83),(3.3,92),(2.15,94),(1.87,108),(2.8,118),(4.,124,.65),
           (4.7,129,.75),(3.,134,.32),(2.,141),(2.,153,.59),(3.85,159,.67),(2.9,164)]
    lathe(o,shaft,n,10.56,flutes=8,depth=.085)
    for h,r,d in [(23,4.,1.5),(33,5.21,2.68),(43,3.,1.08),(82,3.18,1.65),(88,4.58,2.36),(94,2.67,1.47),
                  (121,4.2,2.3),(132,4.7,2.35),(153,2.54,1.92)]:
        if lod==2 and d<2:continue
        ferrule(up*h,r,d,11.62,max(10,n//2))
    if lod<2:
        for j in range(4):
            for z1,z2 in [(43,82),(94,121),(134,153)]:
                path=[xy(pi*.5*j+t*pi*.83,2.04+.18*cos(t*tau),z1+t*(z2-z1)) for t in [i/cnt for i in range(cnt+1)]]
                tube(path,.42,11.46,6)
    seats=[(0.,0.,162.,23.7,2.55)]
    for j in range(4):
        a=j*pi/2+.39
        def P(r,h):return xy(a,r,h)
        height=[150.,153.,151.,149.][j]
        reach=25.8
        path=curve([P(2.,129),P(9.,126),P(13.,118),P(19.,123.)],cnt)
        path+=curve([path[-1],P(25.,126.),P(29.,135),P(reach,height-3.)],cnt)[1:]
        tube(path,[1.96-.72*sin(pi*k/(2*cnt)) for k in range(2*cnt+1)],10.54,wire,oval=.93)
        if lod<2:
            inner=curve([P(3.,133.),P(16.,153.),P(28.,132),P(17.,130.)],cnt)
            inner+=curve([inner[-1],P(11.,129),P(12.,140),P(17.,135.)],cnt)[1:]
            tube(inner,1.01,10.46,wire)
            bead(inner[-1],1.56,11.67)
            tube(curve([P(17.,121.8),P(7.,119),P(8.,107),P(12.,113.3)],cnt),.69,10.64,wire)
            bead(P(12.,113.3),1.,11.52)
            bead(P(20,123.8),1.9,11.73,1.15)
        u=P(reach,0)
        seats.append((u.x,u.y,height,[17.8,21.2,15.7,18.2][j],[1.98,2.18,2.06,2.12][j]))
    addVertex=point
    def skin(n,tag,sections,point,flat=False,closed=True):
        last=None
        for sec in sections:
            row=[addVertex(point(tau*i/n,*sec),tag,sec[-1]) for i in range(n)]
            if last is None:
                if closed:
                    for i in range(1,n-1):face(row[0],row[i+1],row[i],False)
            else:
                for i in range(n):
                    j=(i+1)%n
                    face(last[i],last[j],row[j],not flat)
                    face(last[i],row[j],row[i],not flat)
            last=row
        if closed:
            for i in range(1,n-1):face(row[0],row[i],row[i+1],not flat)

    for k,(x,y,base,h,r) in enumerate(seats):
        p0=V((x,y,base))
        lathe(p0,[(1.8,-7.7,.43),(3.15,-5.,.97),(3.6,-4.2,.44),(6.64,-2.2,.35),(7.12,-1.48,.92),
               (7.12,-.33,.85),(6.7,-.12,.6),(5.8,-.85,.46),(3.2,-1.04,.22),(2.96,.76,.51),(2.53,1.,.97)],n,10.51)
        ferrule(p0-up*5.55,3.12,1.2,11.65,n)
        if lod<2:
            torus(p0-up*.45,6.98,.39,11.7,n,6)
            torus(p0+up*.65,2.86,.42,11.45,n,6)
            for j in range(8):
                t=tau*j/8
                bead(p0+xy(t,5.4,-3.),.53,11.76,.9,6)
        # Wicks and the flame UVs use the same colour response as the V34 offerings.
        rng=random.Random(7881+354*k);ph=.087+.184*k;p=ph*tau
        bx,by=rng.uniform(-.48,.45),rng.uniform(-.33,.44)
        base+=.89
        if lod<2:
            def melt(a,d,z,t):
                m=d*(1.+.095*sin(5*a+p)+.08*cos(3*a))
                return (x+m*cos(a),y+m*sin(a),base+z+.076*sin(4*a+ph))
            skin(n,2.68,[(3.,-2.,0.),(5.18,-1.66,.15),(5.04,-1.46,.9),(3.,-1.38,.82)],melt)
        def brim(a):return .34*sin(3*a+p)+.145*cos(5*a-p)+.28*sin(a+3*p)+.12*cos(7*a)
        def body(a,d,z,w,t):
            f=d*r*(1+.018*cos(4*a+p)+.013*sin(3*a+z*.34+p))
            return (x+bx*t+f*cos(a),y+by*t+f*sin(a),base+z+w*brim(a))
        rings=[(1.09,-.14,0,0),(1.024,.85,0,.06),(1.006,h*.42,0,.42),
               (.994,h-2,.2,.8),(1.015,h-.66,.83,.94),(1.011,h-.18,1,.99),
               (.953,h,1,1),(.825,h-.078,.97,1),(.69,h-.54,.6,.99),(.61,h-1.07,.11,.982),(.48,h-1.16,0,.98)]
        if lod==1:rings=[rings[i] for i in [0,1,3,5,6,8,10]]
        if lod==2:rings=[rings[i] for i in [0,3,6,10]]
        skin([32,17,9][lod],3+ph,rings,body)
        # Raised cling runs. Narrow neck beneath the rim, swollen rounded drop at the end.
        for j in range([6,3,0][lod]):
            a=p+j*2.39996+rng.uniform(-.37,.37)
            length=h*rng.uniform(.14,.77)
            width=rng.uniform(.135,.32)
            def run(theta,d,s,t):
                az=a+.039*sin(5*s+p)
                z=h+brim(az)-length*(1-s)-.22
                u=max(0,z/h)
                f=r*.987+width*d*cos(theta)
                return (x+bx*u+f*cos(az)-width*d*sin(theta)*sin(az),
                        y+by*u+f*sin(az)+width*d*sin(theta)*cos(az),base+z)
            skin(8 if lod==0 else 5,4+ph,[(.18,.0,.4),(.93,.037,.45),(1.03,.092,.54),
                    (.64,.17,.6),(.42,.36,.7),(.59,.72,.8),(.99,.93,.96),(.8,1,1)],run)
        cx,cy,cz=x+bx,y+by,base+h-1.065
        def liquid_wax(a,d,z,t):return (cx+d*cos(a),cy+d*sin(a),cz+z)
        if lod<2:
            skin([23,12][lod],5+ph,[(r*.61,-.22,0),(r*.625,.08,.8),(r*.45,.039,1)],liquid_wax)
            def wick(a,d,z,t):return (cx+.3*t*t*cos(p)+d*cos(a),cy+.3*t*t*sin(p)+d*sin(a),cz+z)
            skin([8,5][lod],6+ph,[(.135,-.1,0),(.124,.57,.5),(.084,1.155,1)],wick)
        flame_h=4.75+.84*cos(3*p)+.47*sin(p)
        def flame(a,d,z,t):
            f=d*(.695+.085*sin(p))
            return (cx+.22*cos(p)+.78*z*z+.26*sin(5*z+p)*z+f*cos(a),
                    cy+.2*sin(p)+.4*sin(p*3)*z*z+f*sin(a),cz+.84+flame_h*z)
        fl=[(.2,0,0),(.64,.059,.059),(.92,.155,.155),(1,.27,.27),(.875,.438,.438),(.6,.61,.61),(.32,.795,.795),(.11,.948,.948),(.015,1,1)]
        if lod:fl=[fl[i] for i in [0,2,3,5,6,8]]
        skin([15,9,6][lod],7+ph,fl,flame)

    emit('SM_HM_A35_CourtCandelabrum'+('_LOD%d'%lod if lod else ''),(4.3+lod*1.3,1.4,0))
