"""V11 articulated necklace: fit alternating solid links to the V10 scale surface."""
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform
import bmesh
import math
from math import sin,cos,pi,tau
from detail_v8_anatomy import smooth,Sculpt

# coordinates near old path and guide rays out of neck
anchors=[
 ((-17,12,84),(-1,.22,0)),((-17,11,95),(-1,.25,0)),((-16,10,105),(-1,.32,.17)),
 ((-13,11,115),(-.87,.61,.43)),((-6,14,122),(-.46,.82,.68)),
 ((3,12,126),(0,.77,.76)),((11,8,128),(.35,.72,.85)),
 ((18,3,127),(.77,.44,.67)),((23,-1,122),(.93,.18,.36)),
 ((24,-6,116),(1,.08,.09)),((22,-11,111),(.91,-.19,-.32)),
 ((17,-15,108),(.71,-.46,-.6))]


def unit(v):
    return v.normalized()

def catmull(values,i,t):
    a,b,c,d=[Vector(values[max(0,min(j,len(values)-1))]) for j in range(i-1,i+3)]
    return .5*((2*b)+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t*t*t)

def blend(w0,w1,t):
    mix={k:(1-t)*w0.get(k,0)+t*w1.get(k,0) for k in set(w0)|set(w1)}
    keep=sorted(mix,key=lambda k:(-mix[k],k))[:4]
    total=sum(mix[k] for k in keep)
    return {k:mix[k]/total for k in keep if mix[k]>1.e-7}

class Skin:
    def __init__(self,sc):
        self.sc=sc
        self.verts=list(sc.bm.verts)
        sc.bm.verts.index_update()
        self.faces=[]
        for f in sc.bm.faces:
            if f.material_index!=1:continue
            ids=[v.index for v in f.verts]
            for j in range(1,len(ids)-1):self.faces.append((ids[0],ids[j],ids[j+1]))
        self.surface=BVHTree.FromPolygons([v.co for v in self.verts],self.faces,all_triangles=True)

    def weights(self,p):
        hit,_,i,_=self.surface.find_nearest(p)
        vs=[self.verts[k] for k in self.faces[i]]
        abc=barycentric_transform(hit,*(v.co for v in vs),Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1)))
        w={}
        for v,s in zip(vs,abc):
            for k,value in v[self.sc.dw].items():
                name=self.sc.obj.vertex_groups[k].name
                w[name]=w.get(name,0.)+max(0,s)*value
        return blend(w,w,0)

def route(skin):
    # Place the eyelet run relative to scale contact instead of the old fused link surface.
    center,normal=zip(*anchors)
    points=[]
    for i in range(len(anchors)-1):
        for j in range(16):
            p=catmull(center,i,j/16)
            n=unit(catmull(normal,i,j/16))
            q=skin.surface.ray_cast(p+n*15,-n)[0]
            if q is None:q=skin.surface.find_nearest(p)[0]
            points.append((q,n))
    def average(seq):
        return sum(seq,Vector())/len(seq)
    guide=[]
    for i in range(len(points)):
        section=points[max(i-6,0):i+7]
        p=average([x[0] for x in section])
        n=unit(average([x[1] for x in section]))
        near=skin.surface.find_nearest(p)
        outward=near[1] if near[1].dot(n)>0 else -near[1]
        n=unit(.56*n+.44*outward)
        guide.append((near[0],n))
    return guide

def remove_fusion(sc):
    bm=sc.bm
    old=[f for f in bm.faces if f.material_index==3 and f.loops[0][sc.uv].uv.x>.75]
    edge={v for f in old for v in f.verts if any(p.material_index==0 for p in v.link_faces)}
    bmesh.ops.delete(bm,geom=old,context='FACES')
    # Only trim disconnected chips that touched the former iron mask.
    todo=edge.copy()
    chips=set()
    while todo:
        seed=todo.pop()
        part={seed}
        stack=[seed]
        while stack and len(part)<24:
            v=stack.pop()
            for e in v.link_edges:
                u=e.other_vert(v)
                if u not in part:
                    part.add(u)
                    stack.append(u)
        todo.difference_update(part)
        if len(part)<24:chips.update(part)
    if chips:bmesh.ops.delete(bm,geom=list(chips),context='VERTS')
    return edge-chips

def seat(sc,skin,guide,rim):
    # Smoothly rebate crossing vines into the surface, preserving their exits either side.
    # Fold the old cut edge under the continuous scales, sharing the same skin weights.
    affected={v for v in sc.bm.verts if 75<v.co.z<143 and v.co.y>-26 and v.link_faces
              and v.link_faces[0].material_index in (0,3)}
    original={v:v.co.copy() for v in affected}
    ids=sc.groups
    normals=[]
    for i,(p,n) in enumerate(guide):
        tangent=unit(guide[min(len(guide)-1,i+2)][0]-guide[max(0,i-2)][0])
        normals.append(unit(n-tangent*tangent.dot(n)))
    for v,p in original.items():
        i=min(range(len(guide)),key=lambda j:(guide[j][0]-p).length_squared)
        base=guide[i][0]
        normal=normals[i]
        delta=p-base
        height=delta.dot(normal)
        side=(delta-normal*height).length
        on_rim=v in rim
        if not on_rim and (side>6.0 or height< -1 or height>9):continue
        target,axis,_,dist=skin.surface.find_nearest(p)
        if axis.dot(normal)<0:axis=-axis
        if on_rim:
            v.co=target-axis*.64
            factor=1.
        else:
            offset=(p-target).dot(axis)
            factor=(1-smooth(2.65,5.95,side))*(1-smooth(6.2,9,height))
            if v.link_faces[0].material_index==3:
                # Compress the diameter during the pass underneath instead of cutting the root.
                contact=min(.43,.22*offset-.02)
            else:contact=min(.32,.13*offset)
            v.co=p.lerp(target+axis*contact,factor)
        if factor>.001:
            old={sc.obj.vertex_groups[k].name:w for k,w in v[sc.dw].items()}
            w=blend(old,skin.weights(target),factor)
            v[sc.dw].clear()
            for name,x in w.items():v[sc.dw][ids[name]]=x
    # Reduce the transition step around the folded-in cut without changing the chain path.
    for _ in range(2):
        update={}
        for v in rim:
            for edge in v.link_edges:
                q=edge.other_vert(v)
                if q not in rim and q in affected:
                    avg=sum((e.other_vert(q).co for e in q.link_edges),Vector())/len(q.link_edges)
                    update[q]=q.co.lerp(avg,.46)
        for q,pos in update.items():q.co=pos

def frames(guide,skin):
    sites=[]
    for i,(p,n) in enumerate(guide):
        # Tangent-compensated clearance includes link wire and underlying fine roots.
        t=unit(guide[min(len(guide)-1,i+4)][0]-guide[max(0,i-4)][0])
        n=unit(n-t*t.dot(n))
        offset=3.35+.56*(1-smooth(0,22,i))
        sites.append((p+n*offset,n))
    # Fair the centreline to avoid hinge kinks where the old chain used to share skin.
    for _ in range(5):
        tmp=sites.copy()
        for i in range(3,len(sites)-3):
            s=sites[i-3:i+4]
            tmp[i]=(sum((v[0] for v in s),Vector())/len(s),unit(sum((v[1] for v in s),Vector())))
        sites=tmp
    arc=[0.]
    for j in range(1,len(sites)):arc.append(arc[-1]+(sites[j][0]-sites[j-1][0]).length)
    count=round(arc[-1]/4.52)+1
    pitch=arc[-1]/(count-1)
    knots=[]
    for i in range(count):
        d=i*pitch
        j=next((k for k in range(1,len(arc)) if arc[k]>=d),len(arc)-1)
        u=(d-arc[j-1])/max(.00001,arc[j]-arc[j-1])
        p,n=[a.lerp(b,u) for a,b in zip(sites[j-1],sites[j])]
        knots.append((p,unit(n)))
    result=[]
    for i,(p,n) in enumerate(knots):
        tangent=unit(knots[min(i+1,count-1)][0]-knots[max(0,i-1)][0])
        side=unit(tangent.cross(n))
        normal=unit(side.cross(tangent))
        angle=math.radians(14+90*((count-1-i)%2)+3.3*sin(i*1.9))
        width=side*cos(angle)+normal*sin(angle)
        result.append((p,tangent,width,pitch*.70,skin.weights(p)))
    return result

def emit(obj,links,lod):
    sc=Sculpt(obj)
    around,wire=[(26,10),(16,6),(12,5),(36,12)][lod]
    def loop(p,along,width,half,w,index):
        normal=unit(along.cross(width))
        # Rounded elongated links with subtle hand-forged, flattened crowns.
        def point(a):
            return along*(half*cos(a))+width*(1.78*sin(a)*(1+.24*cos(a)**2))
        rings=[]
        for j in range(around):
            a=tau*j/around
            center=p+point(a)
            tangent=unit(point(a+.005)-point(a-.005))
            outer=unit(tangent.cross(normal))
            ring=[]
            for k in range(wire):
                b=tau*k/wire
                r=.607*(1+.032*sin(a*3+index)+.022*cos(a*5+2*b))
                ring.append(sc.vert(center+r*(outer*cos(b)+.96*normal*sin(b)),w))
            rings.append(ring)
        for j in range(around):
            for k in range(wire):
                corners=[(j,k),(j+1,k),(j+1,k+1),(j,k+1)]
                vs=[rings[a%around][b%wire] for a,b in corners]
                u0=.772+.036*(index%3)
                v0=.043+.13*(index%6)
                uvs=[(u0+.121*y/wire,v0+.275*x/around) for x,y in corners]
                sc.face(vs,uvs,3)
    for i,args in enumerate(links):loop(*args,i)
    # A short closed staple passes through the terminal eye and disappears into the mount.
    p,t,w,half,bind=links[-1]
    a=unit(w.cross(t))
    loop(p+t*half-a*1.96,-a,t,3.55,bind,len(links))
    sc.bm.normal_update()
    sc.bm.to_mesh(obj.data)
    sc.bm.free()
    obj.data.update()

def rebuild(obj):
    sc=Sculpt(obj)
    rim=remove_fusion(sc)
    skin=Skin(sc)
    path=route(skin)
    seat(sc,skin,path,rim)
    links=frames(path,skin)
    sc.bm.normal_update()
    sc.bm.to_mesh(obj.data)
    sc.bm.free()
    obj.data.update()
    emit(obj,links,3)
    return links
