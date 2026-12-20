"""Grow irregular cushions directly on the eroded shelf by projecting the skin onto its mesh."""
# Ray contact is with masonry only. Ironwork, airborne cloth and moving parts cannot seed moss.
stone_faces=[]
for ch in charts:
    if ch['k']<10:stone_faces.extend(faces[ch['f']:ch['f']+ch['count']])
support=BVHTree.FromPolygons(xyz,stone_faces)
green=Random(73112)
uniform=green.uniform
shoots={'Shaft':[],'Plinth':[]}
patches=[]
def hit(p,n):
    q=support.ray_cast(p+n*4.25,-n,10.5)
    return q[0] if q[0] is not None and q[1].dot(n)>.24 else None
def cushion(sheet,center,normal,along,L,H,rise):
    n=unit(normal);t=unit(along-n*n.dot(along));across=n.cross(t)
    center=hit(center,n)
    if center is None:return
    # Low broad clumps at the foot and finer cushions in dark channels and on the drip-edge.
    if any((center-a).length<min(L,b)*.45 for a,b in patches):return
    seed=uniform(0.,2*pi)
    wobble=uniform(-.17,.17)
    t1=t*cos(wobble)+across*sin(wobble);t2=n.cross(t1)
    dx=2*max(3,min(10,round(L/1.54)))
    dy=2*max(2,min(5,round(H/1.16)))
    rows=[];ranks=[];hairs=[]
    for j in range(dy+1):
        q=2*j/dy-1;line=[];rank=[]
        for i in range(dx+1):
            p=2*i/dx-1
            rr=sqrt(p*p+q*q)
            a=atan2(q,p)
            shoulder=1.-.102*sin(3*a+seed)-.115*sin(6*a-2*seed)-.065*cos(11*a+3*seed)
            p0=1.-q*q*.26
            x=p*p0*L+q*L*.085*sin(seed)
            y=q*H*(1.-.16*p*p)+H*.19*sin(p*4.25+seed)*(1.-q*q)
            pbase=center+t1*x+t2*y
            point=hit(pbase,n)
            # Project the skirts into the stone, including narrow fissures and surface returns.
            if point is None or abs((point-pbase).dot(n))>min(2.1,.32*H+.53):
                if rr<.89:return
                point=pbase-n*.67
            relief=.89+.19*sin(9.*p-7.5*q+seed)+.17*cos(5.*p+6.*q+seed)+uniform(-.19,.22)
            thick=rise*max(.0,1.-(rr*shoulder)**2)**.69*relief
            if i in (0,dx) or j in (0,dy):
                thick=-min(.57,.21*H)
            else:thick-=.09
            pos=point+n*thick
            line.append(pos)
            rank.append(.21+.65*sat(thick/rise))
            if thick>.29 and green.random()<.132:hairs.append((pos,n,t1))
        rows.append(line);ranks.append(rank)
    if min(q.z for line in rows for q in line)<-2.5:return
    patches.append((center,L))
    grid(rows,9,n,ranks,1.04,True,seed/tau)
    shoots[sheet].extend(hairs[:3])
part('16 · Cushion moss | damp coping and footing','Plinth')
for j in range(8):
    n=plane(j*pi/4);t=Z.cross(n)
    for z,r,dip in [(6.86,139.,.48),(11.86,128.8,.27),(53.22,131.,.28),(64.27,113.,.31)]:
        # Extend broken colonies to one side of a crevice. No 'eight identical bouquets'.
        if green.random()>dip+.38:continue
        mid=uniform(.18,.82)
        for index in range(green.randint(2,5)):
            width0=uniform(2.3,12.8) if index else uniform(6.1,14.)
            a=mid+uniform(-.197,.197)
            height=uniform(1.65,3.44) if z<56. else uniform(2.3,6.35)
            if a<.04 or a>.96:continue
            root=edge(j,r+uniform(-1.0,1.),a)+Z*z
            slope=Z+n*(.41 if z<52. else .035)
            cushion('Plinth',root,slope,t,width0,height,uniform(.66,1.96))
    # Overhanging lips, masonry returns and at the lower interface with the paving.
    for index in range(green.randint(3,6)):
        if index<3:
            z=uniform(1.8,3.74);radius=143.33
        elif index==3:
            z=uniform(47.1,49.8);radius=139.25
        else:z=uniform(55.,58.3);radius=125.
        a=uniform(.08,.92)
        cushion('Plinth',edge(j,radius,a)+Z*z,n,t,uniform(4.22,10.8),uniform(1.74,3.42),uniform(.7,1.62))
    for a in [-1,1]:
        if green.random()<.75:
            foot=n*119.4+t*(24.5*a+uniform(-11.,11.))+Z*15.3
            cushion('Plinth',foot,n,t,uniform(2.5,6.4),uniform(1.05,2.41),uniform(.46,1.16))
part('17 · Cushion moss | sill and ashlar joints','Shaft')
for s in (-1,1):
    # Front and rear drip beds, damp corners just inside the open lancet.
    for x in [-24.,-15.,9.,23.]:
        if green.random()<.78:
            cushion('Shaft',V((x+uniform(-2,2),s*uniform(58.,64.),145.)),Z,X,uniform(2.6,5.8),uniform(2.,4.3),uniform(.81,1.46))
    for x in [-63.,-32.,19.,61.]:
        for j in range(green.randint(1,3)):
            y=s*depth(71.)
            cushion('Shaft',V((x+uniform(-7.,6.),y,uniform(68.8,73.2))),s*Y+Z*.116,X,uniform(4.,12.),uniform(2.1,5.5),uniform(.74,1.39))
    for j in range(3):
        cushion('Shaft',V((s*width(71.),uniform(-46.,47.),uniform(68.1,74.))),X*s+.15*Z,Y,uniform(6.,13.),uniform(1.88,4.08),uniform(.64,1.33))
# Small ragged shoots at the crown of some patches, each made of solid tapered leaf spears.
for sheet in ('Plinth','Shaft'):
    part('18 · Moss tips | '+sheet,sheet)
    green.shuffle(shoots[sheet])
    for origin,n,t in shoots[sheet][:35 if sheet=='Plinth' else 15]:
        for _ in range(green.randint(2,3)):
            tip=origin+n*uniform(.32,.79)+Z*uniform(.11,.73)+t*uniform(-.45,.45)
            foot=origin-n*.35+t*uniform(-.19,.19)
            pipe([foot,foot.lerp(tip,.56)+Z*.11,tip],[.115,.15,.014],6,4,density=.77,wear=.66)
loss.extend([0.]*(len(xyz)-len(loss)))
print('Fitted moss colonies:',len(patches),'| visible tips:',sum(min(len(shoots[key]),35 if key=='Plinth' else 15) for key in shoots),flush=True)
