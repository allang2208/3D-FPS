# Both openings follow the room's axes. Outer perimeter 10 m, 400 mm treads.
def square_course(ro,ri,low,high,k):
    for j in range(4):
        a=pi/2*j
        solid([(ro,-ro),(ro,ro),(ri,ri),(ri,-ri)],low,high,k,lambda u,v,z:pt(u,a,z)+pt(v,a+pi/2))
start()
square_course(29.,5.0,-.75,.002,'paving')
emit('T3 | V6 chipped flagstones • open centre',0,bed,2.)
start()
for level in range(4):
    outer=5.-.4*level
    h=.003-.135*level
    square_course(outer,outer-.4,-.71,h-.023,'seam')
solid([(-3.44,-3.44),(3.44,-3.44),(3.44,3.44),(-3.44,3.44)],-.73,floor_z-.015,'seam')
emit('T3 | Mortared stair bed',0,bed)
start()
for level in range(4):
    r=5.-.4*level
    top=.003-.135*level
    count=[13,12,11,10][level]
    for j in range(4):
        a=pi/2*j
        def corner(u,v,z):return pt(u,a,z)+pt(v,a+pi/2)
        div=[-r]+[-r+2*r*i/count+rng.uniform(-.102,.102) for i in range(1,count)]+[r]
        for i,(lo,hi) in enumerate(zip(div,div[1:])):
            inset=.004
            lip=r-.402-rng.uniform(.0,.008)
            x=r-.004
            l=lo+inset;h=hi-inset
            l2=l+(.414 if i==0 else rng.uniform(-.021,.021))
            h2=h-(.414 if i==count-1 else rng.uniform(-.021,.021))
            z=top+rng.uniform(-.0035,.0035)
            tone=rng.choice(['ash','wet','lintel','ash','wet','ash'])
            if i in (0,count-1):tone='lintel'
            if i not in (0,count-1) and rng.random()<.163:
                # Both sides of a dislocated fracture come from the same long stone.
                mid=l+(h-l)*rng.uniform(.32,.62)
                crack=[(x,mid),(x-.128,mid+.061),(x-.205,mid+.040),(lip+.094,mid+.123),(lip,mid+.139)]
                slab([(x,l),*crack,(lip,l2)],top-.176,z,tone,corner,.012)
                split=[(u,v+.009) for u,v in reversed(crack)]
                slab([(x,h),(lip,h2),*split],top-.169,z-rng.uniform(.005,.022),tone,corner,.008)
            else:
                pts=[(x,l),(x,h),(lip,h2),(lip,l2)]
                if i not in (0,count-1) and rng.random()<.29:
                    s=rng.uniform(.045,.113)
                    pts[2:3]=[(lip+s*.59,h2),(lip+s*.27,h2-s*.24),(lip+s*.29,h2-s*.66),(lip,h2-s)]
                slab(pts,top-.173,z,tone,corner,rng.uniform(.005,.024))
emit('T3 | Four square courses • three descending steps',.008,bed,1.15,3)

# The mosaic is cut stone with narrow beds of darker mortar between adjacent tiles.
def inplane(u,v,a):return (u*cos(a)-v*sin(a),v*cos(a)+u*sin(a))
def sector(r1,r2,a,b,k,z,base=.018,n=8):
    p=[inplane(r2,0,a+(b-a)*i/n) for i in range(n+1)]
    p.extend(inplane(r1,0,a+(b-a)*i/n) for i in range(n,-1,-1))
    solid(p,z-base,z,k)
start()
for i in range(-10,10):
    for j in range(-10,10):
        u=i*.34;v=j*.34
        if math.hypot(u+.17,v+.17)<2.65:continue
        slab([(u+.002,v+.002),(u+.338,v+.002),(u+.338,v+.338),(u+.002,v+.338)],
             floor_z-.028,floor_z,rng.choice(['ink','smalt','ink','jade','ink']),cut=.007)
for r1,r2,n,colors in [(.03,1.01,32,['indigo','ink']),(1.016,1.68,48,['smalt','jade','ink']),
        (1.686,2.227,72,['ink','jade','smalt']),(2.233,2.909,96,['smalt','ink','indigo']),
        (2.917,3.032,96,['pearl','biscuit']),(3.04,3.201,128,['indigo','smalt','ink']),
        (3.21,3.267,64,['pearl','biscuit'])]:
    for j in range(n):
        sector(r1,r2,tau*j/n+.001,tau*(j+1)/n-.001,rng.choice(colors),floor_z+.005+rng.uniform(-.001,.001),.026,4)
emit('T3 | Riverstone mosaic • slate field',.0013,inlay)
def band(points,width,k,z,loop=False):
    pts=[V(v) for v in points]
    prev=None
    for i,p in enumerate(pts):
        v=(pts[(i+1)%len(pts) if loop else min(i+1,len(pts)-1)]-pts[i-1 if i or loop else 0]).normalized()
        b=V((-v.y,v.x))*width*.5
        rr=row([(q.x,q.y,h) for q,h in [(p+b,z-.013),(p-b,z-.013),(p-b,z),(p+b,z)]])
        if prev:stitch(prev,rr,k)
        else:
            first=rr
            if not loop:face(rr[::-1],k)
        prev=rr
    if loop:stitch(prev,first,k)
    else:face(prev,k)
def lobe_path(w,base,tip):
    return bez((base,0),(base+.48,w*.19),(tip-.93,w*.79),(tip-.59,w*.71),13)+bez((tip-.59,w*.71),(tip-.68,w*.32),(tip-.36,w*.69),(tip,0),14)[1:]
start()
for r in (.96,1.069,2.901,3.045,3.197,3.269):
    band(circle(r,192),.022,'brass',floor_z+.013,True)
for j in range(12):
    a=tau*j/12
    def turn(p):return inplane(p[0],p[1],a)
    for w,u,t,k,wid in [(.567,.68,2.876,'pearl',.060),(.485,.82,2.767,'brass',.026),(.352,1.04,2.663,'aqua',.038)]:
        path=lobe_path(w,u,t)
        for sign in (-1,1):
            band([turn((x,sign*y)) for x,y in path],wid,k,floor_z+.013)
    leaf=bez((1.35,0),(1.89,.108),(1.92,.31),(2.43,0),12)
    solid([turn(p) for p in leaf]+[turn((x,-y)) for x,y in reversed(leaf[1:-1])],floor_z+.003,floor_z+.012,'jade' if j%2 else 'smalt')
    band([turn((1.4,0)),turn((2.23,0))],.018,'brass2',floor_z+.013)
    a+=pi/12
    band([turn((x+2.483,y)) for x,y in clover(.301,76)],.046,'biscuit',floor_z+.012,True)
    band([turn((x+2.483,y)) for x,y in clover(.225,76)],.018,'brass',floor_z+.014,True)
    solid([turn((x+2.483,y)) for x,y in clover(.163,48)],floor_z+.005,floor_z+.012,'aqua')
    for i in range(4):
        a=j*tau/12+i*tau/48
        solid([turn(q) for q in [(3.052,0),(3.124,.113),(3.191,0),(3.124,-.113)]],floor_z+.004,floor_z+.014,'biscuit')
mi[:]=['inlaid' if k=='brass' else k for k in mi]
emit('T3 | Twelve-lobed rose • limestone and brass stringing',.0015,inlay)
