"""Eight solid stone faces with filleted cope, inset pool and cast quatrefoil mouldings, centimetres."""
import bpy,bmesh,sys,math
from pathlib import Path
from math import sin,cos,tau,pi
from mathutils import Vector as V
root=Path(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system='METRIC'
bpy.context.scene.unit_settings.scale_length=.01
up=V((0,0,1))
def radial(a):return V((cos(a),sin(a),0))
def start():
 global bm
 bm=bmesh.new()
def section(profile,closed=True):
    rings=[]
    for r,z in profile:
        rings.append([bm.verts.new(radial((i+.5)*pi/4)*r+up*z) for i in range(8)])
    for lo,hi in zip(rings,rings[1:]):
        for i in range(8):bm.faces.new((lo[i-1],lo[i],hi[i],hi[i-1]))
    if closed:
        bm.faces.new(rings[0][::-1]);bm.faces.new(rings[-1])
    else:
        for i in range(8):bm.faces.new((rings[-1][i-1],rings[-1][i],rings[0][i],rings[0][i-1]))
def mould(curve,normal,radius,closed=False):
    rows=[]
    for j,p in enumerate(curve):
        t=(curve[(j+1)%len(curve) if closed else min(j+1,len(curve)-1)]-curve[j-1 if closed else max(j-1,0)]).normalized()
        b=t.cross(normal).normalized()
        row=[bm.verts.new(p+radius*(normal*cos(i*tau/10)+b*sin(i*tau/10))) for i in range(10)]
        rows.append(row)
    if closed:rows.append(rows[0])
    for lo,hi in zip(rows,rows[1:]):
        for i in range(10):bm.faces.new((lo[i-1],lo[i],hi[i],hi[i-1])).smooth=True
    if not closed:
        bm.faces.new(rows[0][::-1]);bm.faces.new(rows[-1])
def emit(name,slot,solid=False):
    layer=bm.loops.layers.uv.new('Stone')
    flags=bm.loops.layers.uv.new('Weather')
    bm.normal_update()
    for face in bm.faces:
        axis=max(range(3),key=lambda j:abs(face.normal[j]))
        for l in face.loops:
            p=l.vert.co
            l[layer].uv=(p[(axis+1)%3]/88,p[(axis+2)%3]/88) if slot!='Water' else (.5+p.x/240,.5+p.y/240)
            l[flags].uv=(1.,max(0.,min(1.,p.z/49)))
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    mesh=bpy.data.meshes.new('SM_BC1_'+name)
    bm.to_mesh(mesh);bm.free()
    mesh.materials.append(bpy.data.materials.new(slot));mesh.update()
    mesh.uv_layers.active_index=0;mesh.uv_layers[0].active_render=True
    obj=bpy.data.objects.new(mesh.name,mesh);bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active=obj
    bpy.ops.object.select_all(action='DESELECT');obj.select_set(True)
    if solid:
        coll=bpy.data.meshes.new('UCX_'+mesh.name+'_00')
        b=bmesh.new()
        for i in range(8):
            for z in [-6,90]:b.verts.new(radial((i+.5)*pi/4)*139+up*z)
        bmesh.ops.convex_hull(b,input=list(b.verts))
        b.to_mesh(coll);b.free()
        ob=bpy.data.objects.new(coll.name,coll);bpy.context.collection.objects.link(ob);ob.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(root/(mesh.name+'.fbx')),use_selection=True,apply_scale_options='FBX_SCALE_UNITS',mesh_smooth_type='FACE',use_triangles=True,use_tspace=True,bake_anim=False)
    if solid:ob.hide_set(True);ob.hide_render=True
start()
section([(140,-9),(140,4),(138,7),(134,9),(134,13),(130,16),(129,19),(129,67),(132,70),(134,74),(134,78),(139,82),(140,87),(138,90),(120,90),(118,88),(118,78),(116,76)])
for k in range(8):
    N=radial(k*pi/4);along=up.cross(N)
    def point(u,z,r=119.9):return N*r+along*u+up*z
    # Two blind lancet recess surrounds on every face.
    for offset in (-23.,23.):
        for side in (-1.,1.):
            path=[point(offset+side*20,15),point(offset+side*20,37)]
            for i in range(1,14):
                t=i/13.
                path.append(point(offset+side*20*(1.-t*t),37+31*t-5*t*t))
            mould(path,N,2.64)
        path=[]
        for j in range(56):
            a=j*tau/56;r=10.1+2.64*cos(4*a)
            path.append(point(offset+r*cos(a),39+r*sin(a),119.65))
        mould(path,N,1.74,True)
    corner=radial((k+.5)*pi/4)
    mould([corner*128+up*14,corner*128+up*70],corner,4.2)
    for z in (20,63):mould([corner*128+up*z,corner*128+up*(z+4)],corner,5.6)
emit('Font','Limestone',True)
start()
for r,z in [(134.85,11.5),(134.84,75.5)]:
    section([(r-2,z-1.4),(r,z-1.4),(r+.69,z-.76),(r+.69,z+.76),(r,z+1.4),(r-2,z+1.4)],False)
section([(122,89.6),(124,89.6),(124,90.24),(122,90.24)],False)
for k in range(8):
    N=radial(k*pi/4);along=up.cross(N)
    for j in range(-3,4):
        p=N*125.1+along*j*14+up*75.5
        mould([p-N,p+N*.94],up,1.11)
emit('FontBand','Bronze')
start()
# Radial grid, including interior vertices for sub-centimetre Clearwater motion.
center=bm.verts.new(up*84.)
prev=[]
for j in range(1,14):
    row=[]
    for k in range(8):
        for i in range(10):
            p=radial((k+.5)*pi/4).lerp(radial((k+1.5)*pi/4),i/10.)
            row.append(bm.verts.new(p*118.7*(j/13.)+up*84.))
    for i in range(len(row)):
        bm.faces.new((prev[i-1],row[i-1],row[i],prev[i]) if prev else (center,row[i-1],row[i]))
    prev=row
emit('StillWater','Water')
bpy.ops.wm.save_as_mainfile(filepath=str(root/'CloisterFont.blend'))
