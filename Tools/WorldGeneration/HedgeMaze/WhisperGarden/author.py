"""Centimetre scene. Body origin at the floor of its bearing. Independent bedding and curb kits."""
import bpy,bmesh,sys,random
from math import pi,cos,sin,tau
from pathlib import Path
from mathutils import Vector,Matrix
root=Path(sys.argv[-1])
rng=random.Random(19052)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=.01
bpy.ops.import_scene.gltf(filepath=str(next(root.glob('*.glb'))))
body=next(o for o in scene.objects if o.type=='MESH')
def export(ob):
    # Fix degenerate UVs at scan seams and the tiny caps on stone chips before tangent export.
    bm=bmesh.new();bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.001)
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.calc_area()<.00005],context='FACES')
    bm.normal_update()
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bm.normal_update()
    uv=bm.loops.layers.uv.active
    for f in bm.faces:
        a,b,c=f.loops
        t=a[uv].uv.copy()
        if abs((b[uv].uv-t).cross(c[uv].uv-t))<1e-10:
            b[uv].uv=t+Vector((.00072,0))
            c[uv].uv=t+Vector((0,.00072))
        if any(v.normal.dot(f.normal)<.22 for v in f.verts):
            f.smooth=False
    for e in bm.edges:
        if not e.is_manifold or e.calc_face_angle(0)>1.12:e.smooth=False
    bm.to_mesh(ob.data);bm.free();ob.data.update()
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active=ob
    bpy.ops.export_scene.fbx(filepath=str(root/(ob.name+'.fbx')),use_selection=True,apply_scale_options='FBX_SCALE_UNITS',
        mesh_smooth_type='FACE',use_tspace=True,bake_anim=False)
body.name='SM_WG_Oracle'
mesh=body.data
mesh.transform(body.matrix_world)
body.matrix_world=Matrix.Identity(4)
bottom=min(v.co.z for v in mesh.vertices)
k=360/(max(v.co.z for v in mesh.vertices)-bottom)
for v in mesh.vertices:
    x,y,z=v.co
    v.co=Vector((-y*k+11.52,x*k,(z-bottom)*k))
mesh.update()
export(body)
body.location.z=1.
mat=bpy.data.materials.new('M_WG_Bed')
def begin():
    global points,faces,uv
    points=[];faces=[];uv=[]
def face(v,palette,seed=0.):
    ids=list(range(len(points),len(points)+len(v)))
    points.extend(v);faces.append(ids)
    # Local spatial projection along the dominant plane. Keep a gutter between trim rows.
    n=(Vector(v[1])-Vector(v[0])).cross(Vector(v[2])-Vector(v[0]))
    axis=max(range(3),key=lambda i:abs(n[i]))
    aa=[(q[(axis+1)%3],q[(axis+2)%3]) for q in v]
    cx=sum(a for a,b in aa)/len(aa);cy=sum(b for a,b in aa)/len(aa)
    extent=max(20.,max(abs(b-cy) for a,b in aa))
    for a,b in aa:
        uv.append((.5+a/188+seed,1-(palette+.5)/4+(b-cy)*.108/extent))
def finish(name,pos=(0,0,0)):
    m=bpy.data.meshes.new(name);m.from_pydata(points,[],faces)
    layer=m.uv_layers.new(name='BedTrim')
    for i,q in enumerate(uv):layer.data[i].uv=q
    bm=bmesh.new();bm.from_mesh(m)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.0001)
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bm.normal_update();bm.to_mesh(m);bm.free()
    m.materials.append(mat)
    m.update()
    ob=bpy.data.objects.new(name,m)
    scene.collection.objects.link(ob)
    export(ob)
    ob.location=pos
def sector(r0,r1,z,kind,start=0,end=tau,bevel=.28):
    n=max(3,round((end-start)*r1/3.75))
    curve=[(r0,-1.6),(r0,z-bevel),(r0+bevel,z),(r1-bevel,z),(r1,z-bevel),(r1,-1.6)]
    phase=rng.random()
    def section(a):return [(r*cos(a),r*sin(a),h) for r,h in curve]
    for i in range(n):
        u=section(start+(end-start)*i/n);v=section(start+(end-start)*(i+1)/n)
        for j in range(5):face([u[j],u[j+1],v[j+1],v[j]],kind,phase)
    if end-start<tau-.001:
        face(section(start)[::-1],kind,phase);face(section(end),kind,phase)
def gravel(x,y,size,kind=1):
    n=rng.randint(5,7);a=rng.random()*tau
    vs=[(x+cos(a+i*tau/n)*size*rng.uniform(.7,1.2),y+sin(a+i*tau/n)*size*rng.uniform(.55,.88),-.33) for i in range(n)]
    top=[(x+(u-x)*.62,y+(v-y)*.55,size*rng.uniform(.13,.36)) for u,v,_ in vs]
    for i in range(n):face([vs[i-1],vs[i],top[i],top[i-1]],kind)
    face(top,kind)
begin()
# Recessed shadow seam, cast bronze thrust ring, staggered radial stone voussoirs.
sector(44,54.4,1.38,0,bevel=.25)
sector(51.55,54.15,3.85,3,bevel=.48)
sector(54.55,56.3,2.75,0)
sector(56.5,82,.22,0,bevel=.12)
for i in range(16):
    a=i*tau/16
    sector(56.45,80.5+rng.uniform(-.4,.4),rng.uniform(2.35,2.76),1,a+.004,a+tau/16-.004,.78)
    sector(59,60.45,2.94,3,a+.01,a+tau/16-.01,.21)
    if i%2==0:sector(65,74,2.97,3,a+.173,a+.219,.3)
sector(81,82.6,.72,3,bevel=.2)
for i in range(82):
    a=rng.choice([.12,2.,3.31,4.87])+rng.gauss(0,.23)
    r=83+abs(rng.gauss(0,5))
    gravel(r*cos(a),r*sin(a),rng.uniform(.6,3.9),rng.choice([0,1,1,2]))
finish('SM_WG_Socket')
# Three hand-scattered fine edge kits on the paved (+X) side of the granite curb.
for k in range(3):
    begin()
    for i in range(90):
        y=rng.choice([-42,27,78])+rng.gauss(0,18)
        if abs(y)>116:continue
        x=abs(rng.gauss(0,6))
        gravel(x,y,rng.uniform(.42,3.7),rng.choice([0,1,1,2]))
    finish('SM_WG_Shingle'+str(k),(0,400+k*280,0))
# Four inlaid fern leaves, kept well inside the ring of columns.
begin()
def leaf(a,start,length,width,bend,z,kind):
    def pt(t,side,h):
        x=start+t*length
        y=bend*sin(t*pi)+(.06+.94*sin(t*pi)**.8)*width*side
        return (x*cos(a)-y*sin(a),x*sin(a)+y*cos(a),h)
    for j in range(18):
        t=j/18;q=(j+1)/18
        for side in (-1,1):
            f=[pt(t,0,z),pt(q,0,z),pt(q,side,z-.13),pt(t,side,z-.13)]
            edge=[pt(t,side,z-.13),pt(q,side,z-.13),pt(q,side,-.5),pt(t,side,-.5)]
            face(f if side>0 else f[::-1],kind)
            face(edge if side>0 else edge[::-1],kind)
for j in range(4):
    a=j*pi/2
    leaf(a,14,137,39,0,.31,0)
    leaf(a,15,129,1.6,0,.86,3)
    for side in (-1,1):
        for n in range(8):
            rad=22+n*13
            w=sin((n+1)*pi/10)
            # The leaf blades are placed in local coordinates, then swung into the quartet.
            first=len(points)
            leaf(side*.62,0,12+28*w,2.2+w*2.9,side*2,.79,2)
            for k in range(first,len(points)):
                x,y,z=points[k];x+=rad;y+=side*2.5
                points[k]=(x*cos(a)-y*sin(a),x*sin(a)+y*cos(a),z)
sector(1.,11,.65,1)
sector(11.25,13,.88,3)
finish('SM_WG_Quatrefoil',(400,0,0))
bpy.ops.wm.save_as_mainfile(filepath=str(root/'VeiledOracle.blend'))
