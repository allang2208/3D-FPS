"""Shared primitives for the town energy master. All dimensions in metres."""
import math
import random
from math import cos, sin, pi, tau, sqrt
import bpy
from mathutils import Vector as V, Matrix, Quaternion, noise

Z, X, Y = V((0, 0, 1)), V((1, 0, 0)), V((0, 1, 0))
ZERO = V((0, 0, 0))
TOP, HALF, RAD = .24, 1.50, .5
MID = TOP + .45 + HALF
BASE = 2.
STATIONS = [pi/4 + i*pi/2 for i in range(4)]
COL = {}
MAT = {}
rng = random.Random(122712)


def unit(a):
    return V((cos(a), sin(a), 0))


def layer(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    COL[name] = c
    return c


def mesh(group, name, verts, faces, material, bevel=0, smooth=False, loc=ZERO):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    ob = bpy.data.objects.new(name, data)
    group.objects.link(ob)
    ob.location = loc
    if material:
        data.materials.append(MAT[material] if isinstance(material, str) else material)
    if smooth:
        data.polygons.foreach_set('use_smooth', [True] * len(data.polygons))
    if bevel:
        b = ob.modifiers.new('Edge finish', 'BEVEL')
        b.width = bevel
        b.segments = 3
        b.harden_normals = True
        b.limit_method = 'ANGLE'
        b.angle_limit = .35
        n = ob.modifiers.new('Face normals', 'WEIGHTED_NORMAL')
        n.keep_sharp = True
    return ob


def solid(c, name, rings, mat, bevel=0., loc=ZERO):
    k = len(rings[0])
    last = k*(len(rings)-1)
    faces = [tuple(reversed(range(k))), tuple(range(last, last+k))]
    for j in range(len(rings)-1):
        for i in range(k):
            a, b = j*k+i, j*k+(i+1)%k
            faces.append((a, b, b+k, a+k))
    return mesh(c, name, [v for r in rings for v in r], faces, mat, bevel, loc=loc)


def block(c, name, p, size, mat, bevel=0., angle=0., clip=0.):
    dx, dy, dz = [s/2 for s in size]
    outline = [(-dx,-dy),(dx,-dy),(dx,dy),(-dx,dy)]
    if clip:
        outline = [(-dx+clip,-dy),(dx-clip,-dy),(dx,-dy+clip),(dx,dy-clip),
                   (dx-clip,dy),(-dx+clip,dy),(-dx,dy-clip),(-dx,-dy+clip)]
    o = solid(c, name, [[(x,y,z) for x,y in outline] for z in (-dz,dz)], mat, bevel, p)
    o.rotation_euler[2] = angle
    return o


def bolt(c, name, p, axis, r, height, mat, sides=28, bevel=.0015):
    o = solid(c, name, [[unit(i*tau/sides)*r+Z*z for i in range(sides)]
                        for z in (-height/2, height/2)], mat, bevel, p)
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = Z.rotation_difference(axis.normalized())
    return o


def band(c, name, r, z, thick, mat, count=196, steps=10, scale_z=1.):
    # Toroidal fillet with an elliptical cross section.
    verts, faces = [], []
    for i in range(count):
        radial = unit(tau*i/count)
        for j in range(steps):
            t = tau*j/steps
            verts.append(radial*(r+thick*cos(t))+Z*(z+thick*scale_z*sin(t)))
            a = i*steps+j
            b = i*steps+(j+1)%steps
            faces.append((a,(a+steps)%(count*steps),(b+steps)%(count*steps),b))
    return mesh(c, name, verts, faces, mat, smooth=True)


def oval(c, name, center, axis, width, long_r, short_r, wire, mat, res=12, profile=12):
    # Swept circular wire along the two straight flanks and two half-circles.
    u = axis.normalized()
    n = u.cross(width).normalized()
    v = n.cross(u)
    verts, faces = [], []
    straight = long_r-short_r
    rounds = [(side, (j/res-.5)*pi+idx*pi) for idx,side in enumerate((1,-1))
              for j in range(res + int(straight > .00001))]
    size = len(rounds)*profile
    for k, (side, ang) in enumerate(rounds):
        d = u*cos(ang) + v*sin(ang)
        co = u*straight*side + d*short_r
        for j in range(profile):
            t = tau*j/profile
            verts.append(co + wire*(cos(t)*d + sin(t)*n))
            a, b = k*profile+j, k*profile+(j+1)%profile
            faces.append((a, (a+profile)%size, (b+profile)%size, b))
    return mesh(c, name, verts, faces, mat, smooth=True, loc=center)


def filament(c, name, lines, mat, width, res=2):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = width
    cu.bevel_resolution = res
    cu.use_fill_caps = True
    cu.materials.append(MAT[mat])
    for path in lines:
        sp = cu.splines.new('POLY')
        sp.points.add(len(path)-1)
        for item,(p,rad) in zip(sp.points, path):
            item.co = (*p,1)
            item.radius = rad
    ob = bpy.data.objects.new(name, cu)
    c.objects.link(ob)
    return ob


def facets(c, name, flakes, mat):
    verts, faces = [], []
    for center, size in flakes:
        a = len(verts)
        for v in (X, Y, -X, -Y, Z, -Z):
            verts.append(center+V((v.x*size[0], v.y*size[1], v.z*size[2])))
        for i in range(4):
            faces.extend([(a+i,a+(i+1)%4,a+4),(a+(i+1)%4,a+i,a+5)])
    return mesh(c, name, verts, faces, mat)


def gem(c, core):
    shoulder = .861
    verts = [RAD*unit(tau*i/6)+Z*z for z in (-shoulder, shoulder) for i in range(6)]
    verts.extend([-Z*HALF,Z*HALF])
    faces = []
    for i in range(6):
        j = (i+1)%6
        faces.extend([(i,j,j+6,i+6), (12,j,i), (13,i+6,j+6)])
    quartz = mesh(c, 'Citrine • six main facets / twelve terminal facets', verts, faces,
                  'gem', .0062, loc=MID*Z)
    quartz.modifiers[0].segments = 2
    quartz['cleavage'] = '6 + 6 + 6 / 1.544'
    quartz['suspension_m'] = .45
    quartz.visible_shadow = False
    # Each hand-placed seam is grown in object space, under the quartz surface.
    # Limit every inclusion to the hexagonal shaft or its two pyramids.
    g = random.Random(612120)
    def inside(q):
        h = abs(q.z-MID)
        r = min(1., (HALF-h)/(HALF-shoulder))
        return max(q.dot(unit(pi/6+i*pi/3)) for i in range(6)) < .403*r-.006
    lines = [[], [], []]
    dust = [[], []]
    def crack(origin, direction, length, radius, depth, which):
        direction = direction.normalized()
        steps = max(5, round(length/.014))
        step = length/steps
        drift = direction.copy()
        track = [(origin,radius)]
        for i in range(steps):
            delta = V([g.gauss(0,1) for _ in range(3)])
            drift = (drift*.82+direction*.18+delta*.117).normalized()
            q = track[-1][0]+(drift+delta*.19)*step
            if not inside(q):
                break
            t = (i+1)/steps
            rad = radius*(1-t*.9)*g.uniform(.65,1.20)
            track.append((q,rad))
            if g.random() < .48:
                r = g.uniform(.00038, .0023)
                dust[int(g.random()<.28)].append((q+delta*.009,(r,r*.78,r*1.37)))
            if depth and .09<t<.87 and g.random()<min(.32, .15*(depth+1)):
                side = V((g.choice([-1,1]),g.uniform(-.48,.48),g.uniform(-.75,.75)))
                crack(q,drift*.85+side, length*g.uniform(.12,.36),
                      rad*g.uniform(.48,.85),depth-1,min(2,which+1))
        if len(track)>1:
            lines[which].append(track)
    for path in [
         [(-.21,-.14,-.78),(-.07,-.22,-.36),(.055,-.17,-.08),(.235,-.19,.31),(.15,-.13,.63),(.22,-.07,1.05)],
         [(-.325,.08,.19),(-.21,.05,.43),(-.062,.0,.64),(.11,.04,.76),(.18,.09,.96)],
         [(-.115,.12,-1.12),(-.25,.15,-.6),(-.23,.13,-.41),(-.06,.1,-.20),(.19,.145,-.07)]]:
        pts = [V(p)+Z*MID for p in path]
        # Midpoint subdivision keeps the main fault continuous at branch junctions.
        spine = [(pts[0],.1)]
        for a,b in zip(pts,pts[1:]):
            for i in range(1,27):
                t = i/26
                p = a.lerp(b,t)+sin(t*pi)*V((.013*sin(6*t),0,.011*cos(7*t)))
                p += V([g.gauss(0,.0037) for _ in range(3)])*sin(t*pi)
                k = (len(spine)-1)/(26*(len(pts)-1))
                spine.append((p,(.14+sin(k*pi)**.68)*g.uniform(.62,1.16)))
                if i%6==2:
                    crack(p, V((g.choice([-1,1])*.76,g.uniform(-.4,.4),g.uniform(.12,1.05))),
                          g.uniform(.07,.34),g.uniform(.19,.55),2,1)
        lines[0].append(spine)
    for i in range(1320):
        q = V((g.uniform(-.43,.43),g.uniform(-.4,.4),MID+g.uniform(-1.43,1.43)))
        if inside(q):
            r = g.uniform(.00036,.0024)
            dust[int(i%6==0)].append((q,(r,r*.69,r*g.uniform(.7,2.65))))
    for i,paths in enumerate(lines):
        ob = filament(core,'Quartz • layered fissures %02d'%i,paths,['heart','gold','hair'][i],.0022,1)
        ob.visible_shadow = False
    for i,spots in enumerate(dust):
        facets(core,'Mineral specks %02d'%i,spots,['hair','heart'][i]).visible_shadow = False
