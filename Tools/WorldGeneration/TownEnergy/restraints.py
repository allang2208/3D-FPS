"""Forged fittings, hand of each link and four tension runs."""
from sculpt import (Z, X, V, STATIONS, MID, TOP, RAD, pi, cos, sin, rng, unit,
                    bolt, block, oval, layer)


def anchor(c, theta, radius=1.644):
    r, t = unit(theta), unit(theta+pi/2)
    ground = radius*r + TOP*Z
    block(c, 'Set plate • chamfered', ground+Z*.017, (.345,.328,.04), 'iron', .005, theta, .036)
    block(c, 'Reinforcement plate', ground+Z*.045, (.249,.236,.023), 'dark', .003, theta, .044)
    for i in (-1,1):
        for j in (-1,1):
            q = ground+.125*i*r+.116*j*t
            bolt(c,'Pressure washer',q+Z*.04,Z,.025,.01,'dark',24)
            bolt(c,'Hammered head',q+Z*.052,Z,.018,.021,'iron',6,.0028)
    # Twin cheeks of a clevis, through axle captured by brass thrust washers.
    pin = ground + Z*.128
    for sign in (-1,1):
        block(c,'Eye support',ground+Z*.088+sign*t*.064,(.128,.041,.092),'iron',.009,theta,.009)
        bolt(c,'Pivot cheek',pin+t*.064*sign,t,.061,.041,'iron',64,.004)
        bolt(c,'Copper bushing',pin+t*.086*sign,t,.036,.008,'bronze')
        bolt(c,'Peened end',pin+t*.097*sign,t,.027,.018,'iron',10,.004)
    bolt(c,'Full cross pin',pin,t,.023,.21,'dark',48)
    direction = (-r*.57+Z*.822).normalized()
    center = pin+direction*.069
    oval(c,'Swivelling pad eye',center,direction,r,.108,.077,.021,'iron',20,20)
    return center, direction


def saddle(c, theta):
    r, t = unit(theta), unit(theta+pi/2)
    angle = theta + (pi/12 if sin(theta*2)<0 else -pi/12)
    # Fit the saddle to the actual adjacent prism face, not to a cylinder.
    n, b = unit(angle), unit(angle+pi/2)
    base = r*(RAD*cos(pi/6)/cos(pi/12))+Z*MID
    def plate(name, off, depth, breadth, height, mat, radius):
        p = block(c,name,base+n*off,(breadth,height,depth),mat,radius,0,.026)
        from mathutils import Matrix
        p.rotation_mode = 'QUATERNION'
        p.rotation_quaternion = Matrix((b,Z,n)).transposed().to_quaternion()
    plate('Tarred leather seat',.005,.011,.141,.283,'leather',.003)
    plate('Cast shoe',.017,.017,.129,.267,'iron',.004)
    plate('Inset gilt reveal',.027,.005,.109,.244,'bronze',.0018)
    plate('Blacked inner field',.032,.009,.099,.231,'dark',.002)
    for sign in (-1,1):
        for edge in (-1,1):
            p = base+Z*.094*sign+b*.029*edge
            bolt(c,'Countersunk brass rivet',p+n*.04,n,.008,.011,'bronze',16,.002)
        p = base+Z*.065*sign
        bolt(c,'Forged tie seat',p+n*.046,n,.026,.027,'iron',16,.003)
        bolt(c,'Brass ferrule',p+n*.061,n,.018,.01,'bronze')
        bolt(c,'Rivet',p+n*.069,n,.012,.013,'dark',10,.002)
    pivot = base + n*.07
    bolt(c,'Eye axle',pivot,b,.015,.166,'iron')
    for sign in (-1,1):
        bolt(c,'Axle keep',pivot+b*.083*sign,b,.022,.013,'bronze',12)
        block(c,'Cheek',base+n*.049+b*.048*sign,(.06,.022,.055),'iron',.004,angle,.006)
    eye = pivot+r*.054
    oval(c,'Harness D ring',eye,r,Z,.082,.070,.0145,'iron',18,16)
    return eye


def tether(c, theta, start, anchor_pt, lean):
    r, t = unit(theta), unit(theta+pi/2)
    u = (anchor_pt-start).normalized()
    a = start + u*(.073-.0145-.0095)
    b = anchor_pt + lean*(.108-.021-.0095)
    # Terminal links pass through the eyes. Minor gravity bow, arc length
    # determines pitch, an odd count sets both ends crosswise to the eye.
    def pos(x):
        return a.lerp(b,x) - Z*(.046*4*x*(1-x))
    length = sum((pos((j+1)/48)-pos(j/48)).length for j in range(48))
    count = 2*round(length/(2*.0835))+1
    pitch = length/(count-1)
    for j in range(count):
        x = j/(count-1)
        d = (pos(x+.0001)-pos(x-.0001)).normalized()
        cross = d.cross(t)
        phase = pi/2*(j%2)+.22*sin(x*pi)+rng.uniform(-.048,.048)
        width = t*cos(phase)+cross*sin(phase)
        oval(c, 'Tension • %02d'%(j+1),pos(x),d,width,pitch/2+.0097,.025,
             .00945,'iron',12,14)


def wrap(c, index, theta, sign):
    # Trace a pair of shallow intersecting diagonals along the offset hexagon.
    # Each crossing has a wire's clearance, alternating over and under.
    def surface(angle, k):
        normal = (int((angle%(2*pi))//(pi/3))+.5)*pi/3
        clearance = .032 + .019*sign*sin(pi*k)**4 + .026*cos(pi*k)**8
        return unit(angle)*((RAD*cos(pi/6)+clearance)/cos(angle-normal)) + Z*(MID+sign*(1-2*k)*.083)
    points = [surface(theta+pi/2*j/128, j/128) for j in range(129)]
    arc = [0]
    for a,b in zip(points,points[1:]):
        arc.append(arc[-1]+(b-a).length)
    count = round(arc[-1]/.058)
    pitch = arc[-1]/count
    def sample(dist):
        i = next(k for k in range(1,len(arc)) if arc[k]>=dist)
        return points[i-1].lerp(points[i],(dist-arc[i-1])/(arc[i]-arc[i-1]))
    for j in range(count):
        q = sample(pitch*(j+.5))
        tangent = (sample(pitch*(j+.92))-sample(pitch*(j+.08))).normalized()
        face = (q-Z*q.z).normalized()
        ang = (j%2)*pi/2+.28+rng.uniform(-.07,.07)
        width = Z*cos(ang)+face*sin(ang)
        oval(c,'Cross tie %d %s • %02d'%(index,'A' if sign>0 else 'B',j+1),
             q,tangent,width,pitch*.5+.00675,.0177,.0065,'iron',10,12)


def restraints(parent, anchor_radius=1.644):
    belt = layer('03 • Crossed waist chains', parent)
    for i,theta in enumerate(STATIONS):
        hardware = layer('04.%d • Corner shoe & ground mooring'%(i+1),parent)
        run = layer('05.%d • Tether'%(i+1),parent)
        start = saddle(hardware,theta)
        foot, axis = anchor(hardware,theta,anchor_radius)
        tether(run,theta,start,foot,axis)
        for sign in (-1,1):
            wrap(belt,i+1,theta,sign)
