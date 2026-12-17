# Pocket plantings and windblown leaves at the waterline.
leaf_meshes=[me for me in bpy.data.meshes if me.name.startswith('HM38 | individual leaf')]
def blade(p,scale,angle,floating):
    ob=bpy.data.objects.new('T3 | '+('Waterborne leaf' if floating else 'Windblown leaf'),rng.choice(leaf_meshes))
    (flora if floating else litter).objects.link(ob);ob.location=p
    ob.rotation_euler.z=angle;ob.scale=(scale,scale,scale*(.45 if floating else .83))
for a,u in [(0,-2.98),(.5*pi,1.3),(pi,-2.18),(pi,3.73),(-pi/2,2.04),(-pi/2,-3.6),(.5*pi,-4.02)]:
    for j in range(rng.randrange(17,37)):
        d=rng.uniform(3.38,5.28)
        tang=u+rng.gauss(0,.35)
        x,y=inplane(d,tang,a);e=max(abs(x),abs(y))
        level=max(0,min(3,int((5-e)/.4)))
        if e>3.82:
            z=.009-.135*level
            blade((x,y,z),rng.uniform(.81,1.52),a+rng.uniform(-pi,pi),False)
        elif e<3.72:
            blade((x,y,float(height(x,y))+.002),rng.uniform(.81,1.36),a+rng.uniform(-pi,pi),True)
for i in range(28):
    a=rng.uniform(0,tau);r=rng.uniform(2.,3.56)
    p=pt(r,a)
    blade((p.x,p.y,float(height(p.x,p.y))+.001),rng.uniform(.77,1.29),rng.random()*tau,True)
# Interrupted pockets of vegetation rooted into settled joints on the lowest tread.
patches=[(-3.748,-2.11,1.0,4),(-3.75,-2.78,.52,0),(-3.73,3.01,.68,1),
         (2.81,3.73,.79,2),(3.73,-2.94,.63,0),(-.58,-3.742,.49,1),(-2.87,3.74,.48,0)]
for k,v in [('reed',(.062,.141,.039)),('olive',(.161,.215,.043)),('bluegreen',(.054,.146,.098)),('straw',(.27,.162,.041)),
            ('ivory',(.81,.87,.806)),('bluewhite',(.586,.656,.711)),('honey',(.77,.392,.032))]:
    material(k,k,v,.46)
    n=noise(82.,4)
    finish(mul(v,ramp(n,(.22,.33),(.84,1.315))),.42,bump(n,.00048,.29))
def ribbon(root,axis,rise,lean,droop,width,key,petal=False):
    side=axis.cross(Z);prev=None
    for j in range(13):
        t=j/12
        p=root+axis*lean*t**1.66+Z*(rise*t-droop*t**2.7)
        r=width*(.06+.94*sin(pi*t**(1.31 if petal else .65))**(.52 if petal else .85))
        tip=axis*(.31*r)+Z*(r*.24)
        rr=row([p-side*r+tip,p,p+side*r+tip])
        if prev:stitch(prev,rr,key,True,False)
        prev=rr
def iris(p,ang,sz):
    stem=bez(p,p+Z*(sz*.33),p+Z*(sz*.81)+pt(.032,ang),p+Z*sz+pt(.066,ang),13)
    tube(stem,[.006-.002*j/13 for j in range(14)],'reed',7)
    tube(stem[-3:],[.006,.011,.008],'olive',10)
    c=stem[-1]
    for j in range(3):
        axis=pt(1.,ang+j*tau/3)
        ribbon(c,axis,.110,.081,.149,.03,'ivory',True)
        ribbon(c+Z*.002,axis,.070,.046,.061,.006,'honey',True)
        ribbon(c,pt(1.,ang+(j+.5)*tau/3),.124,.033,.027,.026,'bluewhite',True)
    ribbon(stem[7],pt(1.,ang-.6),.181,.042,.023,.012,'bluegreen')
start()
for x,y,size,n in patches:
    base=V((x,y,-.407))
    for i in range(round(92*size)):
        phi=rng.random()*tau
        p=base+pt(.14*rng.random()*size,phi)
        p.x=min(max(p.x,-3.778),3.778);p.y=min(max(p.y,-3.778),3.778)
        tall=size*rng.uniform(.21,.689);span=rng.uniform(.027,.35)*size
        ribbon(p,pt(1.,phi),tall,span,tall*.55*(span/size)/.35,rng.uniform(.006,.018)*size,
               rng.choice(['reed','olive','bluegreen','reed','straw','bluegreen','reed']))
    for i in range(n):
        a=i*tau/max(1,n)+.1
        iris(base+pt(.118*size,a),a,size*(.552+.27*rng.random()))
emit('T3 | White flag irises and sedges',0,flora)
# Small displaced remnants hug the cracks. Do not round off any of the four corners.
start()
for x,y,size,n in patches:
    for j in range(int(12*size)):
        a=rng.random()*tau
        t=rng.uniform(.096,.36)
        p=V((x,y,0))+pt(t,a)
        p.x=min(max(p.x,-3.752),3.752);p.y=min(max(p.y,-3.752),3.752)
        r=rng.uniform(.031,.123)*size;h=r*rng.uniform(.47,1.43)
        lathe([(r*.36,-.46),(r,-.40),(.83*r,-.36+h*.64),(.445*r,-.36+h)],rng.choice(['wet','grey','ash']),6,p,axis=V((0,0,1)),rot=a,soft=False)
    if size>.7:
        side=pi/2 if abs(x)>abs(y) else 0.
        for j in (-1,1):
            origin=V((x,y,-.392))+pt(j*.42,side)
            mat=M.Rotation(side,3,'Z')@M.Rotation(j*.36,3,'Y')@M.Rotation(.11,3,'X')
            slab([(-.205,-.109),(.181,-.132),(.192,.089),(-.144,.133),(-.2,.089)],-.066,.127,
                'wet',lambda u,v,h:origin+mat@V((u,v,h)),.025)
emit('T3 | Waterline • fallen fragments',.009,flora)
# Rooted, low ferns at a handful of wet crevices, using shared A29 mesh data.
ferns=[o for o in staging.objects if 'A29_Swordfern' in o.name or 'A29_Bracken' in o.name]
for x,y,sz in [(-3.89,-2.4,.85),(-3.81,-1.85,.48),(3.84,-3.25,.84),(3.84,-3.07,.59),(1.88,3.83,.68),(-3.81,2.96,.59)]:
    o=rng.choice(ferns).copy();flora.objects.link(o);o.location=(x,y,-.295)
    o.scale=(sz,sz,sz*.83);o.rotation_euler.z=rng.uniform(0,tau)
# Echo denser fern clusters along the hedge wall under occasional curtains of ivy.
for j in range(4):
    ang=j*pi/2
    for i in range(20):
        t=rng.uniform(-10.63,10.63)
        if j%2==0 and abs(t)<3.38:continue
        o=rng.choice(ferns).copy();staging.objects.link(o)
        o.location=pt(rng.uniform(10.92,11.65),ang,.11)+pt(t,ang+pi/2)
        size=rng.uniform(1.93,3.03)
        o.scale=(size,size,size*.89);o.rotation_euler.z=rng.uniform(0,tau)
