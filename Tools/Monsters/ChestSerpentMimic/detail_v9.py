"""Neck continuation, isolated iron atlas and split tip articulation on the original Master."""
import bpy,bmesh,math
import numpy as np
from mathutils import Vector
from math import sin,cos,tau,pi
from detail_v8_anatomy import Sculpt,smooth
from detail_v8_motion import Motion as V8Motion,angles,orient

FORK={-1:'tongue_fork_L',1:'tongue_fork_R'}

def add_forks(arm,obj):
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    bpy.context.view_layer.objects.active=arm
    bpy.ops.object.mode_set(mode='EDIT')
    eb=arm.data.edit_bones
    for side,name in FORK.items():
        bone=eb.new(name)
        bone.parent=eb['tongue_04']
        bone.head=(side*2.5-.32,-105,147.85)
        bone.tail=(side*9.9,-130,153)
        bone.use_connect=False
    bpy.ops.object.mode_set(mode='OBJECT')
    for name in FORK.values():obj.vertex_groups.new(name=name)

def forks(sc):
    # Keep the central septum and first two half-rings shared by the existing shaft.
    # Assign by connected branch, not by x: the fork bends toward the centre line.
    dw=sc.dw
    tg={sc.groups['tongue_04']}
    branch={v for v in sc.bm.verts if v.co.y<-107.05 and tg.intersection(v[dw].keys())}
    while branch:
        todo=[next(iter(branch))]
        part=set()
        while todo:
            v=todo.pop()
            if v not in branch:continue
            part.add(v)
            branch.remove(v)
            todo.extend(edge.other_vert(v) for edge in v.link_edges)
        side=1 if sum(v.co.x for v in part)>0 else -1
        for v in part:
            w=smooth(107.2,116,-v.co.y)
            if w<=0:continue
            old=list(v[dw].items())
            v[dw].clear()
            for g,value in old:
                if w<1:v[dw][g]=value*(1-w)
            v[dw][sc.groups[FORK[side]]]=w

# Digitised along the original fused chain in the two supplied collar views, centimetres.
# These paths delimit faces of the existing chain, never the chest fittings or applied vines.
RUNS=[
  [(-4,-2,133.6),(.8,-1,133.8),(8.8,.1,132),(13.8,1.7,130.2),(17,2.9,127.5),(19.6,3,126)],
  [(17,3.4,127.2),(10,7.3,127.8),(5,10.2,126),(0,12.8,124.5),(-6.1,13.6,121.8),(-10,12.6,118.9),(-12.6,10.1,116.1),(-13.3,8.8,113.1),(-14.3,5.4,111),(-15.4,.3,108),(-14.2,-4.4,106)],
  [(-12.5,10.8,116),(-14.8,10.1,110.7),(-16.5,10,105),(-16.9,10.2,100),(-16.6,10.9,94),(-16.9,11.7,89),(-17.5,12,83)],
  [(18.5,3.1,126.9),(20.7,.2,124.6),(23,-1,121),(23.9,-4,118),(23.5,-6.8,114.3),(22.6,-9.5,111.5),(21.8,-12.3,110)],
  [(19,3.5,127.2),(16,-1.7,125.7),(16.9,-5.4,125)]
]

def iron(sc):
    bm=sc.bm
    for f in bm.faces:
        if f.material_index==3:
            for l in f.loops:l[sc.uv].uv.x=.009+.729*l[sc.uv].uv.x
    candidates=[f for f in bm.faces if f.material_index==0 and f.calc_center_median().y>-18 and f.calc_center_median().z<140]
    P=np.array([f.calc_center_median()[:] for f in candidates])
    best=np.full(len(P),1e5)
    for path in RUNS:
        pts=np.array(path,dtype='f')
        for a,b in zip(pts,pts[1:]):
            vec=b-a
            t=np.clip(((P-a)*vec).sum(axis=1)/(vec@vec),0,1)
            best=np.minimum(best,np.linalg.norm(P-a-t[:,None]*vec,axis=1))
    # Filter out the olive hide, spines and dark red roots adjoining both sides.
    im=bpy.data.images['texture_0']
    w,h=im.size
    pixels=np.empty(w*h*4,dtype='f')
    im.pixels.foreach_get(pixels)
    pixels=pixels.reshape(h,w,4)
    uv=np.array([sum((l[sc.uv].uv for l in f.loops),Vector((0,0)))/len(f.loops) for f in candidates])
    red,green,blue=np.maximum(0,pixels[(uv[:,1]*h).astype(int)%h,(uv[:,0]*w).astype(int)%w,:3]).T**.4545
    pink=(red-green<.215)&(green-blue<.054)&(green>.285)
    selected={f for f,d,col in zip(candidates,best,pink) if d<2.26 or (col and d<3.55)}
    # Close isolated gaps from UV splits without bleeding across unrelated surfaces.
    for _ in range(2):
        selected.update([f for f,d in zip(candidates,best) if d<4.35 and f not in selected and
                         sum(1 for e in f.edges for g in e.link_faces if g in selected)>=2])
    for f in selected:
        f.material_index=3
        # Box UVs avoid reusing the pink texture islands; keep padding for mipmaps.
        k=max(range(3),key=lambda i:abs(f.normal[i]))
        for l in f.loops:
            x,y,z=l.vert.co
            a,b=((y,z),(x,z),(x,y))[k]
            l[sc.uv].uv=(.877+a*.00365,.49+((b-110) if k!=2 else b)*.014)
    print('Iron atlas, selected faces:',len(selected),flush=True)

def neck(sc):
    bm=sc.bm
    # Original neck ended in a planar triangle fan with degenerate UVs.
    # Bridge the actual 64-vertex ring into the wood and bury the new end inside it.
    ends=set()
    rows={}
    for face in bm.faces:
        if face.material_index!=1:continue
        if len(face.verts)==3:
            if all(l[sc.uv].uv.y<.001 for l in face.loops):ends.update(face.verts)
            continue
        for l in face.loops:
            a,b=l[sc.uv].uv
            if b<.28:rows.setdefault(b,{})[round(a*64)%64]=l.vert
    rim=rows[min(rows)]
    bmesh.ops.delete(bm,geom=list(ends-set(rim.values())),context='VERTS')
    # Ease the scaled surface just under the links rather than laying a new mass over them.
    for vcoord,ring in rows.items():
        for j,v in ring.items():
            a=tau*j/64
            pressure=1-smooth(.01,.255,vcoord)
            v.co.x-=sin(a)*pressure*(1.65+.46*sin(a))
            v.co.y-=max(0,cos(a))*1.65*pressure
            v.co.z-=max(0,cos(a))*1.08*pressure
    origin=[rim[j].co.copy() for j in range(64)]
    old=[{sc.obj.vertex_groups[g].name:w for g,w in rim[j][sc.dw].items()} for j in range(64)]
    prev=[rim[j] for j in range(64)]
    vv=[0.]*64
    for n in range(1,24):
        t=n/23
        ring=[]
        vn=[]
        for j in range(64):
            a=j*tau/64
            c,s=cos(a),sin(a)
            # Cubic sweep. The dorsal fibres travel farther than those inside the bend.
            p0=origin[j]
            p1=p0+Vector((-.6*s,-6.7-3.2*c,9.2+3.4*c))
            p2=Vector((1.8+15.65*s,-28.7+2*c,119.7+12.45*c))
            p3=Vector((.4+15.7*s,-47.8,119.3+12.9*c))
            p=(1-t)**3*p0+3*t*(1-t)**2*p1+3*t*t*(1-t)*p2+t**3*p3
            a_blend=smooth(.025,.94,t)
            w={bone:val*(1-a_blend) for bone,val in old[j].items()}
            w['chest_lower']=w.get('chest_lower',0)+a_blend
            ring.append(sc.vert(p,w))
            vn.append(vv[j]-(p-prev[j].co).length*.0085)
        for j in range(64):
            k=(j+1)%64
            u0,u1=j/64,(j+1)/64
            # Match the adjacent body's loop winding, even across the dorsal UV seam.
            e=bm.edges.get((prev[j],prev[k]))
            vlist=[ring[j],ring[k],prev[k],prev[j]]
            uvlist=[(u0,vn[j]),(u1,vn[k]),(u1,vv[k]),(u0,vv[j])]
            if e.link_loops[0].vert==prev[k]:
                vlist.reverse()
                uvlist.reverse()
            sc.face(vlist,uvlist,1)
        prev,vv=ring,vn
    center=sc.vert((.4,-49.2,119.3),{'chest_lower':1})
    for j in range(64):
        k=(j+1)%64
        e=bm.edges.get((prev[j],prev[k]))
        tri=[prev[k],prev[j],center]
        def disk(i):
            a=tau*i/64
            return (.5+.095*sin(a),.53+.095*cos(a))
        uvs=[disk(k),disk(j),(.5,.53)]
        if e.link_loops[0].vert==prev[k]:
            tri.reverse();uvs.reverse()
        sc.face(tri,uvs,1)

def rebuild(obj):
    sc=Sculpt(obj)
    sc.strip_old()
    sc.pharynx()
    sc.tongue()
    forks(sc)
    sc.finish()
    # The pre-existing chest and scales are not normal-recalculated with the new fork.
    sc=Sculpt(obj)
    iron(sc)
    neck(sc)
    sc.bm.normal_update()
    sc.bm.to_mesh(obj.data)
    sc.bm.free()
    obj.data.update()

class Motion(V8Motion):
    def taste(self,a):
        s=self.sample
        # Constrain the base to the floor channel. Launch the shaft before flaring the tips.
        reach=max(0,min(1,s(4)))
        spread=smooth(.41,.91,reach)
        recovery=max(-1,min(1,(s(4,.038)-reach)*4.6))
        first=a.pose.bones['tongue_01']
        scale=.57+.43*reach
        first.scale=Vector((scale,)*3)
        offset=Vector((.42*s(5),9.3*(1-reach)-1.65*reach,4.25*(1-reach)+.29*reach))
        first.location=first.bone.matrix_local.to_quaternion().inverted() @ offset
        parent=angles(0,0,0)
        for j,(lag,pitch,yaw,roll) in enumerate(((0,.34,1.4,.6),(.009,1.95,3.1,1.8),(.018,6.2,6.1,3.9),(.031,10.8,8.6,6.4))):
            flick=s(6,lag)
            twist=s(7,lag)
            tip=(j/3)**2
            # Positive pitch curls down in armature space.
            target=angles(pitch*flick+tip*(3.8*recovery-1.9*spread),roll*twist,
                          yaw*(s(5,lag)+.26*twist))
            orient(a,f'tongue_{j+1:02}',parent,target)
            parent=target
        for side,name in FORK.items():
            delay=.042+side*.007+.004*s(5)
            flutter=s(6,delay)
            twist=s(7,delay)
            # Release the spread first on return. Stagger the two tips and damp the last curl.
            angle=-9.4+spread*(13.3+2.6*twist)-1.65*recovery
            target=angles(15.7*flutter+side*(1.8*spread+2.6*twist)+5.3*recovery,
                          5.4*twist+side*3.4*spread,
                          8.1*s(5,delay)+side*angle+1.7*twist)
            orient(a,name,parent,target)
