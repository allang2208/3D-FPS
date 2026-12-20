"""V11 mouth: labial rim, tongue cradle, lateral pillars and blind descending gullet.
Distances in cm. A continuous inner surface keeps the floor continuous under retraction."""
import bmesh
import numpy as np
from math import sin,cos,pi,exp,copysign
from mathutils import Vector
from detail_v8_anatomy import Sculpt,smooth,weights

def g(x):
    return exp(-x*x)

def profile(t,vals):
    # Local Hermite interpolation with zero derivatives at extrema.
    p=t*(len(vals)-1)
    j=min(int(p),len(vals)-2)
    a,b=vals[j:j+2]
    prev=vals[j-1] if j>0 else 2*a-b
    after=vals[j+2] if j+2<len(vals) else 2*b-a
    def slope(x,y):
        return 2*x*y/(x+y) if x*y>0 else 0.
    x=p-j
    return a+(b-a)*x*x*(3-2*x)+x*(1-x)*((1-x)*slope(a-prev,b-a)-x*slope(b-a,after-b))

def inlet(t,phi):
    # Angle starts at the left corner. Rim reaches further forward at the floor
    # and the roof so that the side fangs remain exposed in profile.
    a=phi-pi
    ct,st=cos(a),sin(a)
    curve=.64+.28*smooth(.18,.88,t)
    h=copysign(abs(ct)**curve,ct)
    k=copysign(abs(st)**curve,st)
    width=profile(t,[41.8,40.4,37.5,33.7,29.4,24.6,20,15.7,12.1,9.2,7.4])
    x=h*width-2.9*smooth(.23,.95,t)+.74*sin(6*t)*k
    # Sloped floor and vaulted palate, with the narrowest section below the sight line.
    roof=profile(t,[169.9,166.1,164.3,163.7,162.2,160.4,159.7,158.6,156,151.1,145.4])
    floor=profile(t,[134.5,138.6,139.6,140.5,141.5,142.3,143.8,145.9,146.8,144.4,139.5])
    mid=150.3+.65*sin(.17*x+5*t)+.032*x-7.95*smooth(.79,1,t)
    y=profile(t,[-87.1,-82,-77.3,-73,-68.1,-63,-58.2,-53.6,-49.9,-46.7,-44.4])
    y+=5.9*max(k,0)*(1-t)**2
    y+=26.6*abs(h)**7.5*(max(0,-y-44.4)/42.7)**1.43
    # The deep cross section turns toward the neck. Avoid the wood and the hard shelf.
    y+=.77*k*smooth(.72,1,t)
    z=mid+abs(k)*((roof if st>=0 else floor)-mid)
    flank=abs(h)
    # Cheek pillars are part of the wall mesh, not intersecting stalks.
    side=1 if h>=0 else -1
    arc=t+.036*side+.073*k*k+.018*sin(5*a)
    pillars=(2.72*g((arc-.32)/.079)+1.34*g((arc-.59)/.07))*flank**3
    fullness=(.42*sin(8*a+2.4*t)+.19*sin(13*a-3*t))*sin(pi*t)
    x-=side*(pillars+fullness*flank)
    if st>0:
        # Soft palate with a rounded overhang, shallow staggered lateral rugae.
        vault=1.53*g((t-.635-.053*sin(4*h))/.105)*g((h+.14)/.56)
        for station,xc,radius,bow,height in [
            (.215,-.45,.31,.078,.97),(.352,-.28,.37,.07,1.21),
            (.178,.34,.36,.053,.69),(.43,.42,.25,.086,1.15),
            (.565,-.6,.24,.11,.76),(.743,.39,.43,.06,.84)]:
            vault+=height*g((t-station-bow*(h-xc)**2)/.048)*g((h-xc)/radius)
        z-=k*(vault+fullness+.64*g((t-.59)/.16)*g((h+.33)/.22))
        z+=.48*sin(7*h+1.7)*k*smooth(.55,.9,t)
    else:
        # A paired, fleshy saddle rises continuously from the oral floor.
        # The central bed is lower than the two outer folds and disappears beneath the shaft.
        bed=4.15*g((x+.38)/10.6)*g((t-.484)/.252)
        for sign in (-1,1):
            track=sign*(6.44+2.14*sin(t*4.94)+.31*sign)
            bed+=(3.63+.32*sign)*g((x-track)/3.63)*g((t-.47-.032*sign)/.234)
            bed+=.89*g((x-track*1.61)/2.54)*g((t-.41)/.221)
        z+=(-k)*(bed+.38*fullness+.28*sin(7*t+.32*x)*sin(pi*t))
    # More jaw participation at the front. The lower half follows the tongue bed.
    lid=smooth(-.42,.46,k)
    lid*=1-.32*smooth(.57,1,t)
    return (x,y,z),weights('chest_lower','chest_lid',lid)

def oral(obj):
    sc=Sculpt(obj)
    bm=sc.bm
    tg={g.index for g in obj.vertex_groups if g.name.startswith('tongue_')}
    tissue={v for f in bm.faces if f.material_index==2 for v in f.verts}
    shaft={v for v in tissue if tg.intersection(v[sc.dw].keys())}
    bmesh.ops.delete(bm,geom=list(tissue-shaft),context='VERTS')
    # Route the posterior shaft down beneath the cradle. During full retraction
    # the old bite keys can still withdraw it independently of the jaw.
    for v in shaft:
        x,y,z=v.co
        d=-y
        rear=1-smooth(48,74,d)
        v.co.z-=12.55*rear+1.18*g((d-69)/7.8)
        v.co.x*=1+.085*g((d-64)/6.1)
        v.co.y-=.75*rear
        # Surface tint and capillaries are mapped along the shaft, not screen projected.
        for l in v.link_loops:
            l[sc.uv].uv.y=.032+.934*min(1,max(0,(d-46)/88))
    rows=52
    cols=104
    for i in range(rows+1):
        t=i/rows
        ring=[]
        for j in range(cols):
            pt,w=inlet(t,2*pi*j/cols)
            ring.append(sc.vert(pt,w))
        v=.025+.912*t
        if i:sc.band(prev,ring,v0,v,2,.013,.646)
        prev,v0=ring,v
    # End the curved lumen with a short transverse seam, hidden below the overhang.
    # No triangle fan radiating into a single centre point.
    half=cols//2
    for j in range(half):
        ids=[j,j+1,(-j-1)%cols,(-j)%cols]
        ids=list(dict.fromkeys(ids))
        tc=[(.33+.29*cos(2*pi*n/cols),.966+.013*sin(2*pi*n/cols)) for n in ids]
        sc.face([ring[n] for n in ids],tc,2)
    bm.normal_update()
    # Determine inward winding locally rather than from the average of a curved surface.
    high=sc.new[cols+3*cols//4]
    if high.normal.z>0:
        bmesh.ops.reverse_faces(bm,faces=sc.new)
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
