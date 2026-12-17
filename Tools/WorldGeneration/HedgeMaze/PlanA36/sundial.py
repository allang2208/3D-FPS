# Room coordinates in Blender: the pair of fires define the X axis. All dimensions metres.
ap=pi/8
A=M.Rotation(.092,3,'Z')@M.Rotation(radians(-32.),3,'Y')
origin=V((0,0,2.716))
rim=1.898
def dial(t,r,z=0):return origin+A@pt(r,t,z)
def datum(t,d):return pt(1,t)*d
def floor_marks():
    start()
    # Three missing intervals and worn joints keep the meridian embedded, not painted.
    for i in range(24):
        an=tau*i/24
        if i in (11,18):continue
        start_a=an+.004
        a=[start_a+(.252*j/16) for j in range(17)]
        solid([(t,3.032) for t in a]+[(t,3.07) for t in a[::-1]],-.012,.0068,'gold' if i%3==0 else 'brass',lambda t,r,h:pt(r,t,h))
        for j in range(6):
            t=an+j*tau/144
            w=.0032 if not j else .00164
            length=.195 if not j else .087 if j==3 else .048
            solid([(t-w,3.027-length),(t+w,3.027-length),(t+w,3.025),(t-w,3.025)],-.005,.006,'gold',lambda a,r,h:pt(r,a,h))
    for i in range(4):
        t=i*pi/2
        solid([(3.091,0),(3.216,.042),(3.403,0),(3.216,-.042)],-.004,.008,'gold',lambda r,u,h:pt(r,t,h)+pt(u,t+pi/2))
    emit('HM36_06  |  Broken hour arc  •  flush',0,bed)
def foundation():
    start()
    lathe([(1.925,.002),(1.927,.132),(1.698,.134),(1.698,.282),(1.39,.284),(1.33,.424),(1.33,.861),(1.39,.865),(1.394,.965)],'seam',8,rot=ap,soft=False)
    emit('HM36_01a  |  Recessed joint bed',.004)
    start()
    rd=random.Random(3036)
    # Each stair block is a physical wedge, with separately dressed corners.
    for i in range(8):
        a=pi/4*i
        for rr,inner,h,zt,n in [(2.00,1.66,.002,.156,3),(1.754,1.15,.143,.313,3),(1.475,1.056,.308,.423,2),(1.48,.2,.866,.987,2)]:
            L=2*rr*sin(ap)
            for j in range(n):
                lo=-.5+j/n+.0035;hi=-.5+(j+1)/n-.0035
                ps=[(rr*cos(ap),L*lo),(rr*cos(ap),L*hi),(inner*cos(ap),2*inner*sin(ap)*hi),(inner*cos(ap),2*inner*sin(ap)*lo)]
                slab(ps,h,zt+rd.uniform(-.002,.002),rd.choice(['block','grey','block','warm']),lambda x,y,z:pt(x,a,z)+pt(y,a+pi/2),rd.uniform(.008,.025))
    emit('HM36_01b  |  Dressed stair voussoirs',.011,segments=3)
    start()
    lathe([(1.42,.407),(1.426,.437),(1.406,.461),(1.35,.482),(1.35,.818),(1.405,.843),(1.427,.873),(1.421,.898)],'grey',8,rot=ap,soft=False)
    lathe([(1.418,.446),(1.422,.458),(1.415,.469),(1.406,.472)],'warm',8,rot=ap,soft=False)
    lathe([(1.39,.81),(1.426,.829),(1.427,.85),(1.408,.861)],'block',8,rot=ap,soft=False)
    lathe([(1.46,.953),(1.458,.987),(1.43,1.01),(1.391,1.018)],'warm',8,rot=ap,soft=False)
    emit('HM36_01c  |  Hollow and roll mouldings',.004)
    start()
    # Masonry blind arcade. Actual recessed fields and a foliated trace on each bay.
    for k in range(8):
        a=pi/4*k
        def wall(u,v,d):return pt(d,a,v)+pt(u,a+pi/2)
        for j in (-1,0,1):
            u=.337*j
            def cell(x,y,d):return wall(x+u,.478+y,d)
            tracery=[(x,y+.015) for x,y in arch(.128,.306,.475,9)]
            plate([[(-.166,0),(.166,0),(.166,.335),(-.166,.335)],tracery],cell,1.241,1.307,'block' if j else 'warm','grey')
            tube([cell(x,y,1.308) for x,y in tracery[1:-1]],.010,'warm',9)
            tube([cell(x*.824,y*.89+.01,1.277) for x,y in tracery],.0092,'grey',7)
            # Attach a trefoil carving to the back stone, shadow it with a double reveal.
            leaf=clover(.077,42,petals=3)
            med=[cell(-y,.165+x,1.257) for x,y in leaf]
            tube(med,.014,'warm',8,True,pt(1,a))
            pin(cell(0,.165,1.245),pt(1,a),.025,'grey')
            for side in [-1,1]:
                axis=cell(.13*side,0,1.305)
                lathe([(.022,0),(.024,.022),(.016,.033),(.012,.114),(.021,.133),(.023,.15),(.014,.164)],'warm',9,axis)
        for side in [-1,1]:
            lathe([(.031,0),(.035,.035),(.023,.056),(.029,.29),(.034,.32),(.030,.35)],'grey',8,wall(side*.513,.466,1.297))
    emit('HM36_01d  |  24 carved trefoil recesses',0)
def column():
    start()
    # A dark square obelisk cut from a continuous mass. The patinated inclusions
    # are sampled in 3D so they continue through the angled faces.
    rr=[(.665,.973),(.648,1.057),(.221,4.897),(.014,5.5)]
    prev=None
    for w,h in rr:
        ring=row([(w,w,h),(-w,w,h),(-w,-w,h),(w,-w,h)])
        if prev is None:face(ring[::-1],'glassrock')
        else:stitch(prev,ring,'glassrock')
        prev=ring
    face(prev,'glassrock')
    emit('HM36_02a  |  Obsidian gnomon',.0065,segments=3)
    start()
    for i in range(4):
        a=i*pi/2
        if i==1:continue
        axis=(pt(1,a)+Z*.1112).normalized()
        def front(x,h,z):
            return pt(.648-(h-1.057)*.427/3.84+z,a,h)+pt(x,a+pi/2)
        def line(h0,h1,w,k,d=.002):
            solid([(-w,h0),(w,h0),(w,h1),(-w,h1)],-.003,d,k,front)
        line(1.179,4.762,.013,'incised',.0018)
        line(1.189,4.752,.0054,'gold',.0036)
        for h,rad in [(1.225,.036),(2.055,.054),(2.864,.044),(3.832,.083),(4.723,.045)]:
            center=front(0,h,.002)
            lathe([(rad*1.15,-.004),(rad*1.12,.004),(rad,.009),(rad*.92,.011)],'brass',36,center,axis)
            torus(center+axis*.009,rad*.914,.0028,'gold',axis,42,6)
            pin(center+axis*.011,axis,rad*.56,'gold')
            if rad>.07:
                for j in range(16):
                    t=tau*j/16
                    solid([(rad*.8*cos(t-.054),h+rad*.8*sin(t-.054)),(rad*1.01*cos(t),h+rad*1.01*sin(t)),(rad*.8*cos(t+.054),h+rad*.8*sin(t+.054))],.009,.012,'gold',front)
        for j in range(2):
            z=1.056+j*.032
            solid([(-.643,z),(.643,z),(.643,z+.012),(-.643,z+.012)],-.004,.006,'bronze',front)
    emit('HM36_02b  |  Meridian and sun bosses',0)
def chapter():
    # A continuous elliptical silhouette from a single circular body tilted 32 degrees.
    start()
    for i in range(24):
        a=tau*i/24+pi/48
        def plane(u,r,d):return dial(a+u/rim,rim+r,d)
        half=rim*pi/24-.0012
        outer=[(-half+2*half*j/12,-.174) for j in range(13)]+[(half-2*half*j/12,.174) for j in range(13)]
        pierced=clover(.063,48,-rim*pi/48,-.024)
        # Triangulate in the real plane of the casting. The inner lip is concave.
        loops=[[(cos(a+u/rim)*(rim+v),sin(a+u/rim)*(rim+v)) for u,v in loop] for loop in (outer,pierced)]
        plate(loops,lambda x,y,z:origin+A@V((x,y,z)),-.035,.035,'brass' if i%4 else 'brass2','bronze')
        tube([plane(x,y,.036) for x,y in pierced],.0038,'gold',6,True,A@Z)
        tube([plane(x,y,-.036) for x,y in pierced],.003,'bronze',6,True,A@Z)
        for x in [-.21,.21]:
            pin(plane(x,-.066,.036),A@Z,.0125,'gold')
            pin(plane(x,-.066,-.036),-(A@Z),.012,'brass')
    emit('HM36_03a  |  Pierced equatorial scale  •  24 sectors',0)
    start()
    for r,h,w,k in [(1.715,.037,.012,'gold'),(1.743,.039,.0034,'gold'),(2.074,.035,.011,'gold'),(1.979,.037,.004,'bronze'),(2.077,-.037,.009,'brass'),(1.716,-.035,.011,'gold')]:
        tube([dial(tau*i/256,r,h) for i in range(256)],w,k,8,True,A@Z)
    for r in [1.714,2.079]:
        tube([dial(tau*i/256,r,0) for i in range(256)],.008,'bronze',6,True,A@Z)
    emit('HM36_03b  |  Rolled lips and punched borders')
    start()
    for i in range(360):
        a=tau*i/360
        w=.0019 if i%5 else .0038
        r0=1.99 if i%15==0 else 2.008 if i%5==0 else 2.031
        solid([(a-w,r0),(a+w,r0),(a+w,2.06),(a-w,2.06)],.0346,.036,'incised',dial)
        # Major graduations continue on the outer fascia, visible at eye level.
        if i%3==0:
            d=-.029 if i%15==0 else -.001
            solid([(a-w,d),(a+w,d),(a+w,.03),(a-w,.03)],2.071,2.074,'gold' if i%15==0 else 'incised',lambda t,h,r:dial(t,r,h))
    alphabet=['I','II','III','IV','V','VI','VII','VIII','IX','X','XI','XII']
    def letter_strokes(glyph):
        return {'I':[(0,-1,0,1),(-.33,1,.33,1),(-.33,-1,.33,-1)],
                'V':[(-.56,1,0,-1),(0,-1,.56,1)],'X':[(-.52,1,.52,-1),(.52,1,-.52,-1)]}[glyph]
    for i in range(24):
        ang=tau*(i+.5)/24
        word=alphabet[i%12]
        for j,ch in enumerate(word):
            for x1,y1,x2,y2 in letter_strokes(ch):
                a=V(((j-(len(word)-1)/2)*.042+x1*.034,y1*.046))
                b=V(((j-(len(word)-1)/2)*.042+x2*.034,y2*.046))
                n=V((b.y-a.y,a.x-b.x)).normalized()*.00385
                for s in [1,-1]:
                    solid([a+n,a-n,b-n,b+n],s*.034,s*.0368,'incised',lambda x,y,h:dial(ang+s*x/rim,1.865-y,h))
    emit('HM36_03c  |  360 cuts and double XII chapter',0)
