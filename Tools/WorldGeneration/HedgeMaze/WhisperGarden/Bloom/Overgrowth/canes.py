"""Invasive rose canes. Use only the leaf, petal and FBX routines from the R3 kit."""
from pathlib import Path
import sys,ast
source=Path(__file__).resolve().parents[1]/'flowers.py'
tree=ast.parse(source.read_text(encoding='utf-8-sig'))
tree.body=tree.body[:next(i for i,n in enumerate(tree.body) if isinstance(n,ast.FunctionDef) and n.name=='bush')]
exec(compile(tree,str(source),'exec'))
from math import ceil
from mathutils.geometry import interpolate_bezier
from mathutils import Quaternion

# One main rooted cane. Local +X points into the hedge. Dimensions in cm.
# The first four fall from the upper hedge; 4..7 reach sideways; 8..11 climb.
leaders=[
 [(9,-86,0),(-85,-74,-47),(-21,102,-147),(-52,53,-504)],
 [(9,95,0),(-51,18,-126),(-94,-174,-184),(-39,-132,-433)],
 [(10,17,0),(-113,81,-168),(-7,-75,-214),(-62,-43,-586)],
 [(12,-138,0),(-56,15,-192),(-69,169,-101),(-39,102,-390)],
 [(10,-165,0),(-70,-110,-143),(-72,45,89),(-42,157,-176)],
 [(10,126,0),(-63,47,-175),(-69,-56,-28),(-72,-157,-252)],
 [(10,-135,0),(-83,-161,-220),(-39,136,-71),(-38,152,-117)],
 [(11,71,0),(-52,185,-116),(-102,-101,-165),(-41,-126,-309)],
 [(7,-114,0),(-76,-25,124),(-21,88,302),(-57,145,349)],
 [(11,123,0),(-102,37,187),(-4,18,283),(-64,-111,506)],
 [(9,-33,0),(-115,11,142),(-24,-184,236),(-38,-52,389)],
 [(8,121,0),(-96,142,175),(-26,-32,274),(-67,-146,223)]]
def stem(path,radius):
    # Parallel transport through the bends so tight hooked tips keep their thickness.
    prior=None; rings=[]
    for j,p in enumerate(path):
        n=(path[min(j+1,len(path)-1)]-path[max(j-1,0)]).normalized()
        a=axes(n)[0] if prior is None else (prior-n*n.dot(prior)).normalized()
        prior=a;b=n.cross(a)
        r=radius*(1.-.87*j/(len(path)-1))
        rings.append([p+r*(a*cos(l*tau/6)+b*sin(l*tau/6)) for l in range(7)])
    patch(rings,3)
def curve(points):
    controls=[V(p) for p in points]
    arc=interpolate_bezier(*controls,80)
    length=sum((b-a).length for a,b in zip(arc,arc[1:]))
    samples=interpolate_bezier(*controls,max(6,ceil(length/9)))
    phase=rf(0,tau)
    for i,q in enumerate(samples):
        t=i/(len(samples)-1)
        q+=V((sin(15*t+phase)*5,cos(12*t+phase)*7,sin(19*t+phase)*4))*sin(t*pi)
    return samples
def flower_group(p,size):
    a=rf(0,tau)
    for k in range(rnd.choice([1,2,2,3,4])):
        o=a+k*2.40
        tip=p+V((-rf(8,16),cos(o)*14,sin(o)*12))*(.48+.35*k)
        tube([p,tip],.41,.15)
        rose(tip,V((-1.,rf(-.74,.74),rf(-.55,.85))),size*rf(.65,1.13),k!=0)
def foliage(path,rate):
    phase=rf(0,tau)
    for j,p in enumerate(path[1:],1):
        t=j/(len(path)-1)
        if rnd.random()>rate+.19*sin(8*t+phase):continue
        direction=pi+(-1)**j*rf(.47,1.52)
        sprig(p,direction,rf(10,19)*(1.08-.34*t))
        if rnd.random()<.34:
            sprig(p,2*pi-direction,rf(9,14))
def make(k):
    rnd.seed(15731+2761*k)
    up=k>=8
    main=curve(leaders[k])
    stem(main,2.16)
    foliage(main,.90)
    # Distinct branch forks, with blooms concentrated on a few mature side shoots.
    nodes=sorted(rnd.sample(range(2,len(main)-2),rnd.randint(5,8)))
    flowering=set(rnd.sample(nodes,[3,2,4,3,2,4,1,3,4,2,3,2][k]))
    for i,j in enumerate(nodes):
        root=main[j]
        side=1 if (root.y<-53 or (root.y<53 and rnd.random()>.47)) else -1
        reach=rf(50,159)
        dz=rf(57,185)*(1 if up and i%3 else -1)
        end=V((-rf(22,88),root.y+side*reach,root.z+dz))
        if up:end.z=max(46.,end.z)
        else:end.z=min(-39.,end.z)
        end.y=min(161.,max(-161.,end.y))
        path=curve([root,root+V((-rf(7,39),side*39,dz*.09)),end+V((rf(-23,21),-side*24,rf(21,68))),end])
        stem(path,rf(.65,1.31))
        foliage(path,.87)
        if j in flowering:
            flower_group(rnd.choice(path[2:]),rf(8,12))
            if rnd.random()<.48:flower_group(path[-2],rf(5,8))
        if i%2==0:
            q=path[len(path)//2]
            tip=q+V((-rf(19,52),-side*rf(25,59),-rf(27,84)))
            if up:tip.z=max(18.,tip.z)
            tail=curve([q,q+V((-15,-side*33,14)),tip+Z*26,tip])
            stem(tail,.61);foliage(tail,.71)
    # Fit a known envelope for portal clearance without mirroring the flower atlas.
    lo=min(q.y for q in verts);hi=max(q.y for q in verts)
    mid=.5*(hi+lo)
    factor=min(1.,388./(hi-lo))
    for q in verts:q.y=(q.y-mid)*factor
for k in range(12):
    reset()
    make(k)
    finish('Wild%02d'%k,(620*(k//4),495*(k%4),700 if k<8 else 0))
bpy.ops.wm.save_as_mainfile(filepath=str(out/'WildCanes.blend'))
