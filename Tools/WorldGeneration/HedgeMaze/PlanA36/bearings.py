# The scale is carried by two different-height pierced castings. A narrow
# stop on each saddle overlaps the band. Each shoe sits on the top course.
def bearings():
    start()
    for s in [-1,1]:
        top=dial(0 if s>0 else pi,rim,-.047)
        dir=V((top.x,top.y,0)).normalized();dv=Z.cross(dir)
        run=sqrt(top.x**2+top.y**2)
        base=1.018
        span=top.z-base
        def p(x,t,w=0.):return dir*x+dv*w+Z*(base+t*span)
        # Foot, neck, tilted cap
        for rung,k in [([( .145,0),(.141,.033),(.124,.05),(.11,.056),(.115,.075),(.071,.102),(.065,.118)],'brass'),
                       ([(.106,.055),(.116,.061),(.113,.069),(.10,.075)],'gold')]:
            lathe(rung,k,12,p(1.192,0))
        for j in range(4):pin(p(1.192,0)+pt(.114,pi/4+pi*.5*j)+Z*.041,Z,.012,'gold')
        # A tapering ogee brace with a secondary brace back to the collar.
        low=p(1.192,.044)
        primary=bez(low,p(1.197,.45),p(1.274,.795),top,44)
        tube(primary,[.063-.024*sin(pi*k/44) for k in range(45)],'bronze',16,ref=dv,stretch=1.07)
        returns=bez(p(.857,.017),p(1.027,.29),p(1.015,.79),p(.65,.66),36)
        tube(returns,.031,'brass',12,ref=dv)
        lathe([(.081,-.012),(.084,.017),(.061,.044),(.038,.07)],'bronze',10,p(.858,.0))
        upper=bez(p(.538,.64),p(.765,.635),p(1.117,.768),top,35)
        tube(upper,[.037+.017*i/35 for i in range(36)],'brass',13,ref=dv,stretch=.88)
        lower=bez(p(.52,.32),p(.85,.34),p(1.128,.278),primary[7],28)
        tube(lower,.026,'bronze',11,ref=dv)
        # A socket ties the two lateral braces to the stone without unsupported ends.
        for h in [.33,.65]:
            z=base+h*span
            d=.648-(z-1.057)*.427/3.84
            lathe([(.085,-.032),(.10,.004),(.095,.018),(.062,.029),(.054,.041)],'brass',16,p(d,h),dir)
            pin(p(d+.039,h),dir,.026,'gold')
        if s>0:
            # Long side has an extra arched fin around the rosette.
            tube(bez(p(.9,.71),p(1.185,.68),p(1.164,.606),p(1.22,.48),22),.023,'gold',10,ref=dv)
            tube(bez(p(.84,.028),p(1.095,.15),p(1.116,.148),primary[9],19),.019,'gold',9,ref=dv)
        for hand in [-1,1]:
            # fine bright fillets on both faces
            tube([q+dv*(.052-.019*sin(pi*j/44))*hand for j,q in enumerate(primary)],.009,'gold',7)
            tube([q+dv*.027*hand for q in upper],.007,'gold',7)
        cen=p(1.098,.498)
        radius=min(.141,.181*span)
        torus(cen,radius,.022,'brass',dv,44,10)
        tube([cen+dir*x+Z*y for x,y in clover(radius*.865,48)],.011,'gold',8,True,dv)
        # A tenon meets the outside arch at the same elevation on both shoes.
        hook=min(primary,key=lambda q:abs(q.z-cen.z))
        tube([cen+dir*(radius-.006),hook],.022,'brass',9)
        if s>0:
            tube([cen+Z*.13,p(1.084,.62),upper[18]],.019,'brass',9)
            tube([cen-Z*.14,p(1.075,.36),lower[18]],.019,'brass',9)
        lathe([(.074,-.064),(.104,-.036),(.135,-.018),(.137,.018)],'brass',16,top,A@Z)
        torus(top-(A@Z)*.031,.11,.008,'gold',A@Z,28)
    emit('HM36_04  |  Pierced counterstays and bronze shoes',0)
    start()
    # Back ties for depth and stability, visible from the back-quarter camera.
    for a in [pi/2,pi*1.5]:
        t=dial(a,rim,-.036)
        axis=V((t.x,t.y,0)).normalized();at=axis*1.226+Z*1.011
        lathe([(.094,-.016),(.1,.022),(.067,.045),(.04,.063)],'bronze',10,at)
        tube(bez(at,at+Z*.85,t-axis*.53-Z*.55,t,32),[.038-.017*sin(pi*i/32) for i in range(33)],'bronze',10)
        lathe([(.056,-.052),(.079,-.018),(.083,.012)],'brass',12,t,A@Z)
    emit('HM36_05  |  Axial ties',0)
def build_dial():
    foundation();column();chapter();bearings();floor_marks()
