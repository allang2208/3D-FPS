"""Full-depth dressed paving, chipped arrises, inlaid registers and seam growth."""
from sculpt import (V, Z, MID, TOP, STATIONS, rng, pi, tau, unit, cos, sin, sqrt,
                    mesh, layer, facets, band, bolt, block, noise, filament)


def cleft(p, s):
    return noise.noise(p*s, noise_basis='PERLIN_NEW')


def slab(c, name, r0, r1, angle, span, mat, roughness, na=54, nr=37):
    # Grid of the dressed face meets a series of crumbling shoulder and side
    # loops. The chipped silhouette is real geometry, also in profile.
    vs, fs = [], []
    seed = V((rng.random()*35,rng.random()*24,8.))
    offset = rng.uniform(-.0028,.0028)
    def point(j,i,skirt=0):
        u, v = i/na, j/nr
        radius = r0+(r1-r0)*v
        edge = min((r1-r0)*min(v,1-v), radius*span*min(u,1-u))
        course = min(1.,edge/.054)
        t = angle + span*u
        r = unit(t)
        p = r*radius
        q = p+seed
        nick = (max(0.,cleft(q,8.)+.086)**1.58)*roughness
        loss = .012 + .048*nick + .006*cleft(q,34) + .003*cleft(q,77)
        drop = max(0., 1-edge/(.026+.068*nick))**1.55
        high = TOP+offset+.004*cleft(q,4.8)+.0029*cleft(q,17)+.00195*cleft(q,49)
        if r0 < 1.4 and r1 > 1.9:
            # Limit large peaks near the seating of the mooring plates.
            high -= .0005
        if not skirt:
            z = high - drop*loss
            recessed = (.004+.031*nick)*(1.-course)**2
        else:
            z = high-loss-.006 if skirt==1 else (.006 if skirt==12 else
                (high-loss-.006)*((12-skirt)/11)+.006)
            qs = q+Z*(z-TOP)
            recessed = (.003+.003*cleft(qs,24)+.0019*cleft(qs,67)+.006*cleft(qs,9)
                        +.036*nick*max(0,1-skirt/4))
        if skirt or not course:
            rad_shift = (int(j==0)-int(j==nr))
            ang_shift = (int(i==0)-int(i==na))
        else:
            rad_shift = (1 if v<.5 else -1)*int((r1-r0)*min(v,1-v)<.054)
            ang_shift = (1 if u<.5 else -1)*int(radius*span*min(u,1-u)<.054)
        return unit(t+ang_shift*recessed/radius)*(radius+rad_shift*recessed)+Z*z
    for j in range(nr+1):
        for i in range(na+1):
            k = len(vs)
            vs.append(point(j,i))
            if i<na and j<nr:
                fs.append((k,k+na+1,k+na+2,k+1))
    outline = ([(j,0) for j in range(nr)]+[(nr,i) for i in range(na)]+
               [(j,na) for j in range(nr,0,-1)]+[(0,i) for i in range(na,0,-1)])
    previous = [j*(na+1)+i for j,i in outline]
    for s in range(1,13):
        follow = []
        for j,i in outline:
            follow.append(len(vs))
            vs.append(point(j,i,s))
        for k in range(len(outline)):
            fs.append((previous[k-1],follow[k-1],follow[k],previous[k]))
        previous = follow
    # Closed underside following the curved inner edge of a voussoir.
    fs.append(tuple(reversed(previous)))
    mesh(c,name,vs,fs,mat,smooth=True)


def foundation(parent):
    c = layer('06 • Individually dressed voussoirs',parent)
    metal = layer('07 • Bronze inlay and index marks',parent)
    patina = layer('08 • Fine rubble and joint growth',parent)
    bolt(c,'Core bed',Z*.091,Z,1.977,.182,'mortar',180,.009)
    bolt(c,'Receiver • ring stone',Z*.119,Z,.748,.24,'receiver',196,.012)
    for count,rin,rout,ofs in [(12,.766,1.259,0),(16,1.272,2.,-pi/16)]:
        for i in range(count):
            sl = tau/count
            pad = .005/((rin+rout)/2)
            theta = i*sl+ofs
            slab(c,'Dressed %02d • %02d'%(count,i+1),rin,rout,theta+pad,sl-2*pad,
                 rng.choice(['rock','rock','rock','rock2','rock3']),1.17 if count==16 else .73)
    band(metal,'Wide inlaid fillet',.757,TOP-.006,.009,'bronze',256,14)
    band(metal,'Hairline register',.715,TOP-.002,.0027,'bronze',256,8)
    band(metal,'Outer measure',1.266,TOP-.009,.0065,'bronze',256,12)
    for i in range(96):
        a = tau*i/96
        long = (i%4==0)
        block(metal,'Graduation',unit(a)*(.695 if long else .70)+Z*(TOP-.0014),
              (.026 if long else .013,.005 if long else .0028,.0023),'bronze',.00066,a)
    for angle in STATIONS:
        u = unit(angle)
        block(metal,'Conduit',1.102*u+Z*(TOP+.0005),(.717,.022,.012),'bronze',.0015,angle)
        block(metal,'Inlaid key',1.265*u+Z*(TOP+.002),(.089,.089,.012),'bronze',.004,angle+pi/4,.008)
        block(metal,'Key face',1.265*u+Z*(TOP+.008),(.061,.061,.006),'dark',.002,angle+pi/4,.004)
        bolt(metal,'Square stud',1.265*u+Z*(TOP+.012),Z,.022,.008,'bronze',4)
        for sign in (-1,1):
            at = angle + sign*pi/16
            bolt(metal,'Plate index',1.914*unit(at)+Z*(TOP-.001),Z,.014,.009,'bronze',16)
    # Two subtle shallow, irregular mineral seams on the wearing course.
    chips, moss, tips = [], [], []
    seams = []
    for i in range(16):
        a = (i-.5)*tau/16
        for k in range(30):
            q = unit(a+rng.uniform(-.004,.004))*rng.uniform(1.29,1.98)
            r = rng.uniform(.002,.0135)
            chips.append((q+Z*(TOP-rng.uniform(.009,.024)),(r,r*.94,r*.74)))
        if i%3==1:
            line = []
            p = unit(a+.079)*1.996
            for j in range(27):
                line.append((p+Z*(TOP+.0008+.002*sin(j*.77)),(1-j/27)**.68))
                p -= unit(a+rng.uniform(-.71,.71))*.012
            seams.append(line)
    for k in range(104):
        a = rng.uniform(0,tau)
        if k<72:
            center = unit(a)*1.998 + Z*rng.uniform(.008,.055)
        elif k<90:
            center = unit(a)*1.264 + Z*.224
        else:
            center = unit((k-.5)*tau/16)*rng.uniform(1.4,1.97) + Z*.229
        radius = rng.uniform(.014,.055)
        for j in range(69):
            u = rng.uniform(0,tau)
            d = radius*rng.random()
            size = rng.uniform(.002,.012)
            p = center + unit(u)*d + Z*rng.uniform(-.006,.007)
            target = tips if rng.random() < .27 else moss
            target.append((p,(size,size*.84,size*rng.uniform(.55,1.3))))
    # Rounded, weather-eroded grains stay editable without altering the crystals.
    for label, particles, slot in [('Crumbling stone grout',chips,'rock2'),
                                   ('Cushion moss shadows',moss,'moss'),
                                   ('Cushion moss tips',tips,'tips')]:
        grains = facets(patina,label,particles,slot)
        for vert in grains.data.vertices:
            vert.co += V((rng.uniform(-1,1),rng.uniform(-1,1),rng.uniform(-1,1)))*.00115
        grains.data.polygons.foreach_set('use_smooth',[True]*len(grains.data.polygons))
        fillet = grains.modifiers.new('Granular wear','BEVEL')
        fillet.offset_type = 'PERCENT'
        fillet.width_pct = 32.
        fillet.segments = 1
    filament(patina,'Surface hairlines',seams,'mortar',.0017,1)
