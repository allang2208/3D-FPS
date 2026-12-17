"""V32 roof at its original elevation, plus a new stone and metal assembly."""
def vault():
    g=np.load(base/'PlanA32/Pavilion.npz')
    src=g['pos'];ns=g['normal'];tex=g['uv']
    # Keep glTF seams and normals. A cut through the impost hides its seam inside the new capital.
    y0=309.
    mapping={}
    def add(k,a,b=None):
        if k in mapping:return mapping[k]
        p=src[a];n=ns[a];uv=tex[a]
        if b is not None:
            t=(y0-p[2])/(src[b,2]-p[2])
            p=p+(src[b]-p)*t;uv=uv+(tex[b]-uv)*t;n=n+(ns[b]-n)*t
        j=point(p,16)
        mapping[k]=j;scan[j]=uv;overrides[j]=n
        return j
    ts=g['index']
    cand=ts[src[ts,2].max(1)>y0]
    pts=src[cand].mean(1)
    r=np.linalg.norm(pts[:,:2],axis=1)
    for ids in cand[~((r<61)&(pts[:,2]<429))]:
        cut=[]
        for j,a in enumerate(ids):
            b=ids[j-1]
            inside=src[a,2]>=y0
            if inside!=(src[b,2]>=y0):cut.append(add(tuple(sorted([a,b])),a,b))
            if inside:cut.append(add(a,a))
        for j in range(1,len(cut)-1):face(cut[0],cut[j],cut[j+1])
    # Raised stone archivolts with short bronze keystone clips on the weather face.
    for side,offset in enumerate((164.,157.,155.,158.)):
        angle=side*pi/2
        def pos(u,h,d=0):return xy(angle,offset+d,h)+xy(angle+pi/2,u)
        for sign in [-1,1]:
            def P(u,h,d=0):return pos(sign*u,h,d)
            path=curve([P(124,316),P(125,381),P(87,422),P(0,473)],30)
            tube(path,3.6,1.41,12,ref=xy(angle,1))
            path=curve([P(131,316,-.5),P(132,382,-.5),P(88,429,-.5),P(0,482,-.5)],30)
            tube(path,1.92,1.63,9,ref=xy(angle,1))
        # Trefoil inset at the gable apex.
        p0=pos(0.,499.,.0)
        u=xy(angle+pi/2,1)
        def plane(a,r):return u*(r*cos(a))+up*(r*sin(a))
        tube([p0+plane(a,15.8) for a in np.arange(48)*tau/48],1.82,1.6,9,True)
        tube([p0+plane(a,10.5+2.8*cos(3*(a-pi/2))) for a in np.arange(64)*tau/64],1.52,1.18,8,True)
        bead(p0,3.15,1.6,1.,14)

def octa(x,y,d):
    return [(x,y-d),(x-d,y),(-x+d,y),(-x,y-d),(-x,-y+d),(-x+d,-y),(x-d,-y),(x,-y+d)]
def pave():
    a=octa(289,286,138);b=octa(245,242,111);c=octa(209,206,90)
    block(octa(286,283,136),.35,25.,2.35,.8,0.)
    block(octa(242,239,110),24.,52.1,2.51,.7,0.)
    def rim(outer,inner,lo,hi,course):
        for i in range(8):
            j=(i+1)%8
            start=V(outer[i]);end=V(outer[j])
            s2=V(inner[i]);e2=V(inner[j])
            count=5 if i%2 else 4
            cuts=[0]+[(n+rng.uniform(-.15,.15))/count for n in range(1,count)]+[1]
            for l,r in zip(cuts,cuts[1:]):
                block([start.lerp(end,l),start.lerp(end,r),s2.lerp(e2,r),s2.lerp(e2,l)],
                      lo,hi+rng.uniform(-.18,.12),course+rng.uniform(.14,.86),1.42,.35,rng.uniform(.25,1.3))
    rim(a,octa(238,235,108),.1,26.7,0)
    rim(b,c,25.1,53.85,1)
    # Clip staggered flagstones to the inside octagon. Geometry owns each joint.
    def crop(poly,side,next_side):
        line=V(next_side)-V(side)
        def d(p):
            u=p-V(side)
            return u.y*line.x-u.x*line.y
        keep=[]
        for i,p in enumerate(poly):
            q=poly[i-1];a=d(q);b=d(p)
            if (a<0)!=(b<0):
                s=q.lerp(p,a/(a-b))
                if min((s-p).length,(s-q).length)>.02:keep.append(s)
            if b>=0:keep.append(p)
        return keep
    for i in range(9):
        y=-206+i*412/9
        for j in range(-4,4):
            x=71*(j+.5*(i%2))
            poly=[V((x,y)),V((x+71,y)),V((x+71,y+412/9)),V((x,y+412/9))]
            for k in range(8):poly=crop(poly,c[k-1],c[k])
            if len(poly)<3:continue
            if min((p-poly[k-1]).length for k,p in enumerate(poly))<.45:continue
            block(poly,50.,53.75+rng.uniform(-.1,.14),rng.uniform(.2,.78),.75,.34,.39)
    # A fine grooved fillet in the riser tracks the octagon.
    for rim_pts,height in [(octa(288,285,137),21.6),(octa(244,241,111),47.4)]:
        tube([(x,y,height) for x,y in rim_pts],1.52,1.5,9,True)

def pillar(cx,cy,index,detail=False):
    o=V((cx,cy,0))
    def shape(profile,tag=1.55,n=48,**kw):
        lathe(o,profile,n,tag,**kw)
    rot=pi/8
    shape([(40,52), (43.7,54,.8),(43.7,61,.65),(42,63,1.),(40,64,.36),
        (39.7,69),(37,72,.93),(35.,73,.1)],.29+index*.107,8,flat=True,rot=rot)
    shape([(34,71,.19),(36,73,.45),(37,75,.86),(36,77,.87),(32,79,.56),
           (31,80,.1),(32,82,.88),(31.5,83,.8),(29.4,84,.27),(29.4,87,.39),(33,89,.92),
           (33,91,.82),(30,94,.63),(29,96,.18),(28,98,.65),(27,100,.61)],1.36)
    zs=[96.,132.,174.,214.,253.,280.]
    # Separate coursed drums with four engaged shafts and eight slender rolls.
    shape([(21,93),(21,283)],2.38,24)
    for k,(a,b) in enumerate(zip(zs,zs[1:])):
        shape([(22.8,a,.23),(24.9,a+.87,.71),(24.85,b-.94,.55),(23.3,b-.14,.33)],
              .29+.44*rng.random(),40,flutes=8,depth=.025)
        for j in range(8):
            t=j*pi/4
            rod=7.8 if j%2==0 else 5.2
            at=o+xy(t,23.)
            lathe(at,[(rod-.62,a,.1),(rod,a+.74,.81),(rod,b-.58,.55),(rod-.64,b-.05,.2)],
                  16,.385+.25*rng.random())
    for j in range(8):
        t=j*pi/4
        rod=7.8 if j%2==0 else 5.2
        for z in (97.,279.6):
            ferrule(o+xy(t,23,z),rod+.75,3.5,1.62,16)
    shape([(28,277),(31,279,.33),(33,281,.92),(33,284,.62),(30,285,.21),
           (31,291,.35),(35,300,.65),(38,302,.9),(38,305,.72),(35.5,306,.18)],1.39)
    # Bell capital. Lobed stone leaves curl back against a deep undercut.
    for j in range(12):
        a=j*tau/12
        spine=[]
        for side in (-1,1):
            last=None
            for i,(r,z,w) in enumerate([(29,284,1.7),(32.3,288,3.45),(35.4,292,4.2),(37.7,296,3.6),
                                           (39.7,298,5.1),(40.6,300.3,3.6),(38,302,1.2)]):
                mid=radial(o,a,r+1.1,z)
                edge=radial(o,a,r-2.8,z-.3,w*side)
                if side<0:spine.append(mid)
                tri=[point(mid,1.55,.89),point(edge,1.55,.44),point(radial(o,a,r-5,z),1.55,.24)]
                if side<0:tri.reverse()
                if last:bridge(last,tri)
                last=tri
        tube(spine,.47,1.65,6)
    shape([(36.,304,.4),(39.6,306,.84),(40.,308,.42),(39,309,.26),(41.,310.2,.83),
           (43,312,.92),(43,316,.68),(41.5,317,.62),(40,318,.23)],1.48,8,flat=True,rot=rot)
    # A single climbing woody stem, narrowing as it winds behind the bundled shafts.
    a0=atan2(cy,cx)
    branch=[]
    for i in range(86):
        t=i/85.;a=a0+(-1 if index%2 else 1)*(t*5.27-.86)
        r=28.+2.1*cos(4*a)+1.7*cos(8*a)
        branch.append(o+xy(a,r+.92,91+t*190))
    if detail:
        # Run the two tapered forks down the moulding into the real paved plinth.
        phase=a0-(-1 if index%2 else 1)*.86
        side=-1 if index%2 else 1
        def root_path(profile):
            # The plinth is faceted. Follow its actual support distance all the way
            # round a corner rather than assuming a round column at the base.
            path=[];widths=[]
            for u,h,r,w in profile:
                theta=phase+side*u
                if 54.<=h<=71.:
                    flat=(theta+pi/8)%(pi/4)-pi/8
                    r=r*cos(pi/8)/cos(flat)+.63*w
                path.append(o+xy(theta,r,h));widths.append(w)
            return path,widths
        path,widths=root_path([(-.47,52,49,.54),(-.40,53.8,45.7,1.05),
            (-.37,54.6,43.7,1.28),(-.33,56,43.7,1.41),(-.31,58.8,43.7,1.5),
            (-.29,61,43.7,1.62),(-.28,63,42,1.65),(-.27,65,39.8,1.72),
            (-.24,69,39.7,1.82),(-.215,71,38,1.94),(-.18,76,37.8,2.06),
            (-.12,81,34,1.97),(-.10,86,32,2.08),(-.045,89,33.4,2.13)])
        tube(path+branch,widths+[2.13-1.89*i/85 for i in range(86)],8.43,9)
        path2,w2=root_path([(-.038,78,36.,1.13),(.02,76,37.5,1.08),(.09,71,38,.96),
            (.12,69,39.7,.92),(.16,64,40.5,.88),(.19,63,42,.83),(.21,61,43.7,.77),
            (.22,58,43.7,.68),(.28,54.6,43.7,.55),(.33,53.9,45,.45),(.48,52,48,.18)])
        tube([path[-3]]+path2,[1.24]+w2,8.58,8)
    else:
        tube(branch,[2.13-1.89*i/85 for i in range(86)],8.43,9)
    for i in [14,28,54,71]:
        b=branch[i];off=(b-o);off.z=0;off.normalize()
        tip=b+off*3.5+up*6.
        tube([b,b+off*3.2+up*2.,tip],[.77,.49,.23],8.64,6)
        for hand in [-1,1]:
            side=up.cross(off)*hand
            axis=(up*.8+off*.55+side*.64).normalized()
            p=tip-up*(1.4 if hand==1 else .3)
            length=5.8+rng.random()*3.1
            cent=point(p+axis*(length*.46)+off*.85,9.38,.53)
            ring=[point(p+axis*(length*t)+side*u*length,9.38,.27+.65*t) for t,u in
                  [(0,0),(.22,.25),(.31,.42),(.45,.27),(.67,.32),(1.,0),(.65,-.23),(.48,-.35),(.38,-.25),(.17,-.31)]]
            for j,x in enumerate(ring):face(cent,x,ring[(j+1)%len(ring)],False)

def pendant():
    # 8 glass lights, bowed iron hood, tiled flutes, trefoil lancets and twisted drop.
    o=V((1.8,1.3,0))
    def turn(p,mat=10.44,n=40,**kw):lathe(o,p,n,mat,**kw)
    turn([(5,421,.42),(17,429,.55),(20,432,1),(20,445,.51),(16,453,.35)])
    turn([(3.6,401),(2.65,405),(2.65,426),(5,427)],10.58,24,flutes=6,depth=.16)
    for z in (407,418,425):ferrule(o+up*z,4.5,2.2,11.6,22)
    turn([(1.,267,.1),(4,273,.51),(7,277,.71),(5,282,.4),(4,289,.66),(12,295,.35),
          (18,299,.54),(23,304,.67),(30,307,.86),(30,311,.8),(26.,312,.3),(26.,315,.9)],10.37,16,flat=True,rot=pi/8)
    turn([(26,314,.01),(26,319,.09),(26,334,.34),(26,350,.57),(26,373,.93),(26,377,.99)],14.4,8,flat=True,rot=pi/8)
    turn([(29,374,.33),(32,376,.8),(32.4,379,.78),(30,381,.7),(23,382,.22),
          (14,392,.54),(9,398,.25),(8,402,.64),(4.,404,.56)],10.61,8,rot=pi/8,flat=True)
    for z,r in [(282,5.8),(303,22.6),(312,28.6),(317,26.6),(373,27.6),(381,29),(399,9.4)]:
        torus(o+up*z,r,1.11,11.74,32,8)
    for j in range(8):
        a=j*pi/4
        def pane(w,z,r=24.75):return radial(o,a,r,z,w)
        edge=a+pi/8
        at=o+xy(edge,26.35,0)
        lathe(at,[(2.7,307),(2.7,320),(1.56,323),(1.5,366),(2.4,369),(2.8,378),(1.68,388),(.25,392)],10,10.64)
        for z in [320,369,384]:ferrule(at+up*z,2.74,1.8,11.67,10)
        tube(curve([o+xy(edge,30,379),o+xy(edge,21,385),o+xy(edge,16,396),o+xy(edge,5,404)],10),1.24,11.47,7)
        tube(curve([o+xy(edge,26,307),o+xy(edge,17,306),o+xy(edge,14,290),o+xy(edge,4.2,287)],10),1.12,10.44,7)
        for side in [-1,1]:
            tube(curve([pane(side*9.,344),pane(side*9.,360),pane(side*6,361),pane(0,366)],14),1.04,10.75,7)
            tube([pane(0,317),pane(side*9,328),pane(0,339),pane(side*9,350)],.51,11.46,6)
            tube([pane(0,365),pane(side*7.,373)],.81,10.57,6)
        bead(pane(0,339,25.7),1.36,11.87,1.35)
        bead(pane(0,368,25.7),1.9,11.87)
        bead(pane(0,378,30.1),1.65,11.6)
    ferrule(o+up*289,7,3.,11.78)
def pavilion(detail=False):
    start(0)
    vault()
    pave()
    for i,(x,y) in enumerate([(137,135),(-133,136),(-135,-135),(137,-134)]):pillar(x,y,i,detail)
    pendant()
    emit('SM_HM_A35_MoonPavilion'+('_Footed' if detail else ''),(0,0,0))
