"""Rebuild the V11 mouth and re-seat both the sculpted and loose roots in scale space."""
import math,heapq
from math import pi,tau,sin,cos
import numpy as np
import bmesh
from mathutils import Vector
from mathutils.geometry import barycentric_transform
from detail_v8_anatomy import Sculpt,smooth,weights
import chain_v11 as chain

def commit(sc):
    sc.bm.normal_update()
    sc.bm.to_mesh(sc.obj.data)
    sc.bm.free()
    sc.obj.data.update()

def oral(obj,path,lod=3):
    sc=Sculpt(obj)
    tissue={v for f in sc.bm.faces if f.material_index==2 for v in f.verts}
    tg={g.index for g in obj.vertex_groups if g.name.startswith('tongue_')}
    remove=[v for v in tissue if not tg.intersection(v[sc.dw].keys())]
    bmesh.ops.delete(sc.bm,geom=remove,context='VERTS')
    data=np.load(path)
    side={}
    back=[]
    for name,base,top in [('lower',.016,.477),('upper',.523,.984)]:
        field=data[name]
        # Native resolution tiers preserve the gingival lip and UV seams.
        # Always sample the buried first row, the rounded bead and both corners.
        vsteps,usteps=[(44,84),(23,44),(14,28),(76,144)][lod]
        rows=np.unique(np.rint(np.linspace(0,len(field)-1,vsteps+1)).astype(int))
        cols=np.unique(np.rint(np.linspace(0,field.shape[1]-1,usteps+1)).astype(int))
        if lod!=3:
            cols=np.union1d(cols,[10,12,14,32,34,36,108,110,112,130,132,134])
        field=field[rows][:,cols]
        h,w,_=field.shape
        for i,row in enumerate(field):
            ring=[]
            for j,(x,y,z,lid) in enumerate(row):
                # Shared vertices at both commissures. Charts split per loop only.
                if j in (0,w-1) and (i,j==0) in side:
                    v=side[(i,j==0)]
                else:
                    v=sc.vert((x,y,z),weights('chest_lower','chest_lid',lid))
                    if j in (0,w-1):side[i,j==0]=v
                ring.append(v)
            y1=base+(top-base)*rows[i]/76
            if i:
                for k in range(w-1):
                    x0=.013+.633*cols[k]/144
                    x1=.013+.633*cols[k+1]/144
                    vs=[last[k],last[k+1],ring[k+1],ring[k]]
                    tex=[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
                    if name=='upper':
                        vs.reverse()
                        tex.reverse()
                    sc.face(vs,tex,2)
            last,y0=ring,y1
        back.append(last)
    # Blind end lies below the soft palate. Sample only the dark end margin.
    lower,upper=back
    for k in range(w-1):
        ids=[lower[k+1],lower[k],upper[k],upper[k+1]]
        u=.014+.629*k/(w-1)
        tex=[(u+.004,.472),(u,.472),(u,.479),(u+.004,.479)]
        if k==0:del ids[2];del tex[2]
        if k==w-2:ids.pop();tex.pop()
        sc.face(ids,tex,2)
    commit(sc)

def traces(sc):
    # Each old tubular root has two pole vertices; recover the actual path and width.
    vs={v for f in sc.bm.faces if f.material_index==3 and f.loops[0][sc.uv].uv.x<.75 for v in f.verts}
    result=[]
    while vs:
        seed=min(vs,key=lambda v:v.index)
        stack=[seed];part=set()
        while stack:
            v=stack.pop()
            if v in part:continue
            part.add(v)
            stack.extend(e.other_vert(v) for e in v.link_edges)
        vs-=part
        poles=[v for v in part if all(len(f.verts)==3 for f in v.link_faces)]
        first=min(poles,key=lambda v:min(l[sc.uv].uv.y for l in v.link_loops))
        level={first};seen=set();positions=[];radius=[]
        while level:
            center=sum((v.co for v in level),Vector())/len(level)
            if len(level)>1:
                positions.append(center)
                radius.append(sum((v.co-center).length for v in level)/len(level))
            seen.update(level)
            level={e.other_vert(v) for v in level for e in v.link_edges}-seen
        result.append((positions,radius))
    return result

def tuck_original(sc,skin):
    # The coffer surface itself contains cut strands in addition to the 35 loose vines.
    # Use surface distance along the strand rather than dragging adjacent scales and spines.
    bm=sc.bm
    bm.verts.index_update()
    edge={v for e in bm.edges if e.is_boundary and e.link_faces[0].material_index==0
          for v in e.verts if v.co.z<125 and v.co.y>-28}
    distance={}
    queue=[]
    for v in edge:
        q,n,_,_=skin.surface.find_nearest(v.co)
        delta=(v.co-q).dot(n)
        if -.24<delta<8.7:
            distance[v]=0.
            heapq.heappush(queue,(0.,v.index,v))
    while queue:
        d,_,v=heapq.heappop(queue)
        if d>distance[v]:continue
        for e in v.link_edges:
            p=e.other_vert(v);cost=d+e.calc_length()
            if cost<distance.get(p,7.1) and p.co.y>-30 and p.co.z<128:
                distance[p]=cost
                heapq.heappush(queue,(cost,p.index,p))
    for v,d in distance.items():
        q,n,_,_=skin.surface.find_nearest(v.co)
        above=(v.co-q).dot(n)
        if above<-.6:continue
        a=1-smooth(.08,6.85,d)
        # Roll the severed rim below the skin and let the strand swell back gradually.
        v.co=v.co.lerp(q-n*(.63-.36*smooth(0,2,d)),a)
        old={sc.obj.vertex_groups[i].name:w for i,w in v[sc.dw].items()}
        mixed=chain.blend(old,skin.weights(q),a)
        v[sc.dw].clear()
        for k,w in mixed.items():v[sc.dw][sc.groups[k]]=w

def fitted(sc):
    skin=chain.Skin(sc)
    paths=traces(sc)
    guide=chain.route(skin)
    links=chain.frames(guide,skin)
    surface_uv=[]
    for f in sc.bm.faces:
        if f.material_index!=1:continue
        loops=[lp[sc.uv].uv.to_3d() for lp in f.loops]
        surface_uv.extend((loops[0],loops[j],loops[j+1]) for j in range(1,len(loops)-1))
    def project(p):
        q,n,i,dist=skin.surface.find_nearest(p)
        vertices=[skin.verts[k] for k in skin.faces[i]]
        a,b,c=barycentric_transform(q,*(v.co for v in vertices),Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1)))
        normal=sum((v.normal*w for v,w in zip(vertices,(a,b,c))),Vector()).normalized()
        tex=sum((v*w for v,w in zip(surface_uv[i],(a,b,c))),Vector())
        return q,normal,tex
    collar=[]
    for idx,(centers,rads) in enumerate(paths):
        # Fair the turns without shortening the original branch paths.
        for _ in range(2):
            centers=[centers[0]]+[centers[i]*.6+.2*(centers[i-1]+centers[i+1]) for i in range(1,len(centers)-1)]+[centers[-1]]
        count=len(centers)
        for pos,dr,rev in [(0,1,True),(-1,-2,False)]:
            pt=centers[pos]
            q,n,_=project(pt)
            tangent=pt-centers[dr]
            tangent=(tangent-n*tangent.dot(n)).normalized()
            side=n.cross(tangent)
            newpt=q+tangent*(1.62+1.15*rads[pos])+side*(.68*sin(idx*4.53+pos))
            if rev:
                centers.insert(0,newpt);rads.insert(0,rads[0]*.55)
            else:
                centers.append(newpt);rads.append(rads[-1]*.51)
        curve=[]
        for i in range(len(centers)-1):
            for j in range(4):
                p=chain.catmull(centers,i,j/4)
                curve.append((p,rads[i]+(rads[i+1]-rads[i])*j/4))
        curve.append((centers[-1],rads[-1]))
        arc=[0.]
        for p,q in zip(curve,curve[1:]):arc.append(arc[-1]+(p[0]-q[0]).length)
        stations=[]
        for (pt,r),d in zip(curve,arc):
            q,n,tex=project(pt)
            t=d/arc[-1]
            # Real clearance under the necklace. Blend with the same weights as the scales.
            close=min((q-p).length for p,_ in guide)
            passage=smooth(2.3,5.8,close)
            fade=smooth(0,min(5.,arc[-1]*.26),d)*smooth(0,min(6.,arc[-1]*.34),arc[-1]-d)
            r=max(.063,min(1.34,r)*(.13+.87*fade))
            inner=.24+.48*fade
            height=r*inner*(.21+.79*passage)
            gap=r*(.21+.11*fade)*passage-.56*(1-fade)**2-.13*(1-passage)
            stations.append((q+n*gap,n,r,height,skin.weights(q),tex[:2],t))
        collar.append((count,stations))
    tuck_original(sc,skin)
    return collar,links

def roots(obj,collar,lod):
    sc=Sculpt(obj)
    for idx,(original,path) in enumerate(collar):
        n=[8,5,4,10][lod]
        segments=max([13,8,6,18][lod],round(original*[1.32,.69,.445,2.05][lod]))
        # Independent rectangular islands in the organic part of the existing root/iron atlas.
        ox=(idx%9)*170
        oy=(idx//9)*512
        u0=(ox+10)/2048
        u1=(ox+159)/2048
        path_t=[r[6] for r in path]
        for j in range(segments+1):
            f=.5-.5*math.cos(math.pi*j/segments)
            t=.55*f+.45*j/segments
            k=max(0,min(len(path)-2,int(np.searchsorted(path_t,t))-1))
            a,b=path[k],path[k+1]
            h=(t-a[6])/max(1.e-6,b[6]-a[6])
            q=a[0].lerp(b[0],h)
            normal=a[1].lerp(b[1],h).normalized()
            axis=(path[min(k+2,len(path)-1)][0]-path[max(k-1,0)][0]).normalized()
            right=axis.cross(normal).normalized()
            width=a[2]*(1-h)+b[2]*h
            high=a[3]*(1-h)+b[3]*h
            w=chain.blend(a[4],b[4],h)
            ring=[]
            for m in range(n):
                angle=tau*m/n
                bulge=1+.058*sin(3*angle+7*t+idx)+.037*sin(2*angle+14*t)
                pos=q+bulge*(normal*high*cos(angle)+right*width*sin(angle))
                ring.append(sc.vert(pos,w))
            v=(oy+14+t*484)/2048
            if not j:sc.cap(ring,q-axis*.10-normal*.06,w,v,v-.002,3,u0,u1)
            else:sc.band(prev,ring,pv,v,3,u0,u1)
            prev,pv=ring,v
        sc.cap(ring,q+axis*.10-normal*.06,w,v,v+.002,3,u0,u1)
    sc.finish()

def neck(obj):
    sc=Sculpt(obj)
    collar,links=fitted(sc)
    old=[v for v in sc.bm.verts if v.link_faces and v.link_faces[0].material_index==3]
    bmesh.ops.delete(sc.bm,geom=old,context='VERTS')
    commit(sc)
    roots(obj,collar,3)
    chain.emit(obj,links,3)
    return collar,links
