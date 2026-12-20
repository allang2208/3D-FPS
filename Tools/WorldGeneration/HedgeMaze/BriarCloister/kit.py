"""Derive four springers and four supporting piers from the four connected islands, in cm."""
import sys,json,math
from pathlib import Path
import bpy,bmesh
from mathutils import Vector,Matrix
root=Path(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system='METRIC'
bpy.ops.import_scene.gltf(filepath=str(next(root.glob('*.glb'))))
source=next(o for o in bpy.context.scene.objects if o.type=='MESH')
source.data.transform(source.matrix_world)
source.matrix_world=Matrix.Identity(4)
bpy.context.scene.unit_settings.scale_length=.01
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active=source;source.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.remove_doubles(threshold=.000006)
bpy.ops.mesh.separate(type='LOOSE')
bpy.ops.object.mode_set(mode='OBJECT')
islands={}
for ob in list(bpy.context.scene.objects):
    if ob.type!='MESH':continue
    if len(ob.data.polygons)<100:continue
    b=[Vector(c) for c in ob.bound_box]
    x,z=sum(q.x for q in b)/8,sum(q.z for q in b)/8
    key='ABCD'[int(x>0)+2*int(z<0)]
    islands[key]=(ob,min(q.z for q in b))
stone=bpy.data.materials.new('M_BC1_Cloister')
manifest={}
def bisect(bm,h,top):
    bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
      plane_co=(0,0,h),plane_no=(0,0,1),dist=.000001,clear_inner=top,clear_outer=not top)
    edges=[e for e in bm.edges if e.is_boundary and all(abs(v.co.z-h)<.00001 for v in e.verts)]
    caps=bmesh.ops.holes_fill(bm,edges=edges,sides=0)['faces']
    for f in caps:f.material_index=1
def abacus(bm):
    # A shared cap with a centre bed for two opposing arch ends.
    rings=[]
    for radius,z in [(55.,401.),(59.,404.),(59.,408.),(57.6,410.)]:
        rings.append([bm.verts.new((radius*a,radius*b,z)) for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]])
    for bottom,upper in zip(rings,rings[1:]):
        for j in range(4):
            bm.faces.new((bottom[j-1],bottom[j],upper[j],upper[j-1])).material_index=1
    bm.faces.new(rings[-1]).material_index=1
    bm.faces.new(rings[0][::-1]).material_index=1
def hull(name,num,pts):
    bm=bmesh.new()
    for q in pts:bm.verts.new(q)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.25)
    res=bmesh.ops.convex_hull(bm,input=list(bm.verts))
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    me=bpy.data.meshes.new('UCX_'+name+'_%02d'%num)
    bm.to_mesh(me);bm.free()
    obj=bpy.data.objects.new(me.name,me);bpy.context.collection.objects.link(obj)
    return obj
def collision(name,me,head):
    if not head:
        def loop(r,z,n):
            return [(r*math.cos((i+.5)*math.tau/n),r*math.sin((i+.5)*math.tau/n),z) for i in range(n)]
        for j,(low,high,w0,w1,n) in enumerate([(-1,111,86,72,4),(111,148,72,37,4),(148,348,35,35,12),(348,410,49,82,4)]):
            yield hull(name,j,loop(w0,low,n)+loop(w1,high,n))
    else:
        # Fit a separate convex body to each short section; never span the void.
        coords=[v.co.copy() for v in me.vertices]
        for j in range(16):
            lo=-240+30*j;hi=lo+30
            subset=[q for q in coords if lo-5<=q.x<=hi+5]
            if len(subset)<6:continue
            pts=[]
            for d in range(18):
                for side in (-1,1):
                    normal=Vector((math.cos(d*math.tau/18),side*.73,math.sin(d*math.tau/18)))
                    v=max(subset,key=normal.dot)
                    pts.append((min(hi,max(lo,v.x)),v.y,v.z))
            yield hull(name,j,pts)
def export(bm,name,head):
    bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.003)
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.calc_area()<.00005],context='FACES')
    bmesh.ops.delete(bm,geom=[e for e in bm.edges if not e.link_faces],context='EDGES')
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
    bm.normal_update()
    uv=bm.loops.layers.uv.active
    tags=bm.loops.layers.uv.new('Weather')
    for f in bm.faces:
        cut=f.material_index>0
        f.material_index=0
        axis=max(range(3),key=lambda i:abs(f.normal[i]))
        for l in f.loops:
            p=l.vert.co
            if cut:l[uv].uv=(p[(axis+1)%3]/95.,p[(axis+2)%3]/95.)
            h=p.z+(410. if head else 0.)
            l[tags].uv=(1. if cut else 0.,min(1.,max(0.,h/116.)))
        a,b,c=f.loops
        t=a[uv].uv.copy()
        if abs((b[uv].uv-t).cross(c[uv].uv-t))<1.2e-8:
            b[uv].uv=t+Vector((.0012,0));c[uv].uv=t+Vector((0,.0012))
        if cut or f.calc_area()<.008 or any(not v.is_manifold or v.normal.dot(f.normal)<.32 for v in f.verts):f.smooth=False
    for e in bm.edges:
        if not e.is_manifold or e.calc_face_angle(0)>1.12:e.smooth=False
    me=bpy.data.meshes.new(name);bm.to_mesh(me);bm.free();me.materials.append(stone);me.update()
    me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
    obj=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(obj)
    ucx=list(collision(name,me,head))
    bpy.ops.object.select_all(action='DESELECT');obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    for part in ucx:part.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(root/(name+'.fbx')),use_selection=True,apply_scale_options='FBX_SCALE_UNITS',mesh_smooth_type='FACE',use_tspace=True,bake_anim=False)
    manifest[name]=dict(tris=len(me.polygons),hulls=len(ucx),pivot_cm=410 if head else 0)
    for part in ucx:
        part.parent=obj
        part.hide_set(True);part.hide_render=True
    return obj
kit={}
for i,k in enumerate('ABCD'):
    ob,z0=islands[k]
    verts=ob.data.vertices
    center=.5*(min(v.co.x for v in verts)+max(v.co.x for v in verts))
    for head in (False,True):
        # The unused opposite A shaft has clean tangents. Keep all four heads.
        if not head and k=='C':
            ob,z0=islands['A']
            center=.5*(min(v.co.x for v in ob.data.vertices)+max(v.co.x for v in ob.data.vertices))
        bm=bmesh.new();bm.from_mesh(ob.data)
        for v in bm.verts:v.co.z-=z0
        if head:
            cut=.558
            bisect(bm,cut,True)
            mn=min(v.co.x for v in bm.verts);mx=max(v.co.x for v in bm.verts)
            # Partition before scaling any vertices: centre is in GLB units.
            halves={-1:[],1:[]}
            for v in bm.verts:halves[-1 if v.co.x<center else 1].append(v)
            for sign,side in halves.items():
                feet=[v.co.copy() for v in side if v.co.z<cut+.006]
                inner=min(q.x*sign for q in feet);outer=max(q.x*sign for q in feet)
                mid=.5*(max(q.y for q in feet)+min(q.y for q in feet))
                for v in side:
                    x,y,z=v.co
                    h=(z-cut)*780.
                    t=min(1.,h/145.);t=t*t*(3-2*t)
                    # The two shoes each occupy one half of a 118cm abacus.
                    foot=184.+54.5*(x*sign-inner)/max(.001,outer-inner)
                    standard=(x-(mx+mn)*.5)*477./(mx-mn)
                    xx=(1-t)*sign*foot+t*standard
                    v.co=(min(239.25,max(-239.25,xx)),(y-mid*(1.-t))*784.,h-2.)
            name='SM_BC1_Arch'+k
        else:
            sign=(-1 if k in 'AD' else 1)  # cleaner donor shaft on the C and D bays
            bmesh.ops.delete(bm,geom=[v for v in bm.verts if (v.co.x-center)*sign<0],context='VERTS')
            bisect(bm,.548,False)
            neck=[v.co.copy() for v in bm.verts if .238<v.co.z<.414]
            def middle(a):return .5*(min(x[a] for x in neck)+max(x[a] for x in neck))
            cx=middle(0);cy=middle(1)
            for v in bm.verts:
                x,y,z=v.co;v.co=((x-cx)*744.,(y-cy)*744.,z*(405./.548)-1.5)
            abacus(bm)
            name='SM_BC1_Pier'+k
        kit[name]=export(bm,name,head)
    ob.hide_set(True);ob.hide_render=True
# Assemble an editable row in the source file only; all exported pivots remain local.
for j,k in enumerate('ACBD'):
    kit['SM_BC1_Pier'+k].location=((j-2)*480,0,0)
    kit['SM_BC1_Arch'+k].location=((j-1.5)*480,0,410)
last=kit['SM_BC1_PierA'].copy();bpy.context.collection.objects.link(last);last.location=(960,0,0)
(root/'kit.json').write_text(json.dumps(manifest,indent=2))
bpy.ops.wm.save_as_mainfile(filepath=str(root/'BriarCloister.blend'))
