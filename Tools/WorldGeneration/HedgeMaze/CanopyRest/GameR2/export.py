"""Export the accepted Blender file into centimetres without changing the master."""
import bpy,bmesh,os,math,random
from mathutils import Vector as V, Matrix
from pathlib import Path
src=Path(os.environ['T8_R1']);out=Path(os.environ['T8_GAME'])
bpy.ops.wm.open_mainfile(filepath=str(src/'CanopyRest_R1.blend'),load_ui=False)
s=bpy.context.scene
s.unit_settings.system='METRIC';s.unit_settings.scale_length=.01
for c in bpy.data.collections:c.hide_viewport=False
bpy.context.view_layer.update()
def begin(ob,name):
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True);bpy.context.view_layer.objects.active=ob
    ob.name=ob.data.name=name
    ob.data.transform(Matrix.Scale(100.,4));ob.data.update()
    return ob.data
def export(name):
    bpy.ops.export_scene.fbx(filepath=str(out/(name+'.fbx')),use_selection=True,apply_scale_options='FBX_SCALE_UNITS',mesh_smooth_type='FACE',use_tspace=True,bake_anim=False,path_mode='STRIP')
def hull(points):
    name='UCX_SM_CR2_Rest_%02d'%hull.i;hull.i+=1
    m=bpy.data.meshes.new(name);bm=bmesh.new()
    for p in points:bm.verts.new(p)
    bmesh.ops.convex_hull(bm,input=list(bm.verts))
    bm.to_mesh(m);bm.free()
    o=bpy.data.objects.new(name,m);s.collection.objects.link(o);o.select_set(True)
hull.i=0
def pad(poly,a,b):
    hull([(x,y,z) for x,y in poly for z in [a,b]])
def box(x,y,w,d,a,b):
    pad([(x+i*w,y+j*d) for i in [-1,1] for j in [-1,1]],a,b)
def taper(points):
    hull([(x+r*math.cos(j*math.pi/4),y+r*math.sin(j*math.pi/4),z) for x,y,z,r in points for j in range(8)])
for i in range(4):
    ob=bpy.data.objects['SM_CR01_Canopy_LOD%d'%i]
    name='SM_CR2_Oak'+('_LOD%d'%i if i else '')
    m=begin(ob,name)
    # UV0 packs four near sprigs and three-view atlas. UV1 original tip weights, UV2/3 retain linear vertex tint and phase.
    wind=m.uv_layers[1];color=m.color_attributes['GardenTint']
    m.uv_layers.new(name='Toner');m.uv_layers.new(name='Phase')
    atlas,wind,tone,phase=m.uv_layers[:]
    for face in m.polygons:
        for k in face.loop_indices:
            idx=m.loops[k].vertex_index
            v=m.vertices[idx].co;u,t=atlas.data[k].uv[:]
            if face.material_index==1:
                atlas.data[k].uv=(u,.5+t*.5) if i<2 else (u*.5,.125+t*.375)
            r,g,b,a=color.data[idx].color
            tone.data[k].uv=(r,1-g)
            phase.data[k].uv=(b,1.-(v.x*.013+v.y*.019+v.z*.031))
    m.uv_layers.active_index=0;atlas.active_render=True
    m.materials.clear()
    for key in ['Twigs','Leaves']:
        mat='M_CR2_'+key
        m.materials.append(bpy.data.materials.get(mat) or bpy.data.materials.new(mat))
    # Removing the material list resets slot indices. The original leaf polygons have a nonzero tip weight.
    for f in m.polygons:
        f.material_index=int(any(wind.data[k].uv.x>.01 for k in f.loop_indices))
    export(name)
ob=bpy.data.objects['SM_CR01_Heirloom']
m=begin(ob,'SM_CR2_Rest')
# The coping laps under the toe of the original sculpt. Drape the hem over
# its bevel, then return the embroidered tip to the adjoining flagstone.
for vert in m.vertices:
    x,y,z=vert.co
    if -16.<x<153. and y<-94. and z<18.:
        def ease(t):
            t=min(1.,max(0.,t))
            return t*t*(3.-2.*t)
        rise=ease((-94.-y)/6.)*(1.-ease((z-5.)/13.))
        vert.co.z+=rise*(3.45-1.76*ease((-y-117.)/5.))
m.update()
# Meshy UV slivers lack a stable tangent after half-precision conversion.
# Repair the export copy only. Centre remains on the original 4K texel island.
bm=bmesh.new();bm.from_mesh(m)
bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.001)
primary=bm.loops.layers.uv.active
for f in bm.faces:
    if len(f.loops)!=3:continue
    a,b,c=f.loops
    q=a[primary].uv.copy();ab=b[primary].uv-q;ac=c[primary].uv-q
    if abs(ab.cross(ac))<1.2e-7 or min(ab.length,ac.length,(ab-ac).length)<.00008:
        center=q+(ab+ac)/3.
        along=(ab if ab.length>.00001 else V((1.,0.))).normalized()
        across=V((-along.y,along.x))*(1. if ab.cross(ac)>=0 else -1.)
        a[primary].uv=center-(along+across)*.00025
        b[primary].uv=center+along*.0005-across*.00025
        c[primary].uv=center+across*.0005-along*.00025
bm.to_mesh(m);bm.free();m.update()
m.uv_layers.new(name='BedXY');m.uv_layers.new(name='BedZ')
atlas,xy,z=m.uv_layers[:3]
for l in m.loops:
    p=m.vertices[l.vertex_index].co
    xy.data[l.index].uv=(p.x*.01,1.-p.y*.01)
    z.data[l.index].uv=(p.z*.01,.5)
m.uv_layers.active_index=0;atlas.active_render=True
# Independent solid steps, pedestal, rail, headboard, blanket and old wood. No collision on foliage.
pad([(-255,-34),(-199,-98),(201,-98),(255,-34),(255,60),(198,122),(-199,122),(-255,60)],-3,19.4)
pad([(-241,-24),(-191,-78),(193,-78),(241,-24),(241,47),(193,99),(-190,99),(-241,47)],19.,39.3)
box(4,12,158,63,60.,87.)
for x in (-136,-13,151):
    for y in (-44,68):box(x,y,9,8,38,65)
box(-142,12,10,65,86,130)
box(156,12,10,64,86,103)
box(59,-64,39,12,38.,87.)
box(60,32,67,41,85.,97.)
taper([(-183,12,37,49),(-176,15,100,31),(-154,15,181,25)])
taper([(-154,15,167,24),(-118,13,238,20),(-90,8,303,10)])
taper([(-143,15,192,19),(-64,8,203,12),(13,11,182,8)])
taper([(10,11,182,8),(84,12,192,6),(142,9,177,4)])
export('SM_CR2_Rest')
# Bevelled fitted soldier course, lapped 6 cm beneath the first step. Four UV sets from T7's M_BW2_Cap.
name='SM_CR2_Coping'
ring=[(-255,-34),(-199,-98),(201,-98),(255,-34),(255,60),(198,122),(-199,122),(-255,60)]
def offset(d):
    out=[]
    for i,p in enumerate(ring):
        a=V(p)-V(ring[i-1]);b=V(ring[(i+1)%8])-V(p)
        n=V((a.y,-a.x)).normalized();q=V((b.y,-b.x)).normalized()
        out.append(V(p)+(n+q)*d/(1+n.dot(q)))
    return out
verts=[];faces=[];params=[]
rng=random.Random(8217)
def tile(n,a,b,c,d):
    # a,b at innermost course. c,d at outermost course.
    count=len(verts)
    width=((b-a).length+(d-c).length)*.5
    tag=rng.random()
    ht=3.16+rng.uniform(-.12,.07)
    for j,(margin,height) in enumerate([(.30,-2.),(.34,ht-.87),(.57,ht-.30),(1.04,ht),(2.35,ht+.045)]):
        for i,(u,v) in enumerate([(0,0),(1,0),(1,1),(0,1)]):
            f=abs(u-margin/width);g=abs(v-margin/27.)
            p=a.lerp(b,f).lerp(c.lerp(d,f),g)
            verts.append((p.x,p.y,height))
            params.append(((n%4+.018+.964*f,1-(n//4+.018+.964*g)),(width,1-27.),(.53+v*.46,1-[0,.3,.74,.57,.08][j]),(tag,0.)))
        if j:
            start=count+4*j
            for k in range(4):
                a0=start+k;a1=start+(k+1)%4
                faces.append((a0-4,a0,a1,a1-4))
    faces.append(tuple(count+16+k for k in [3,2,1,0]))
A=offset(-7.);B=offset(20.)
for i in range(8):
    n=max(1,round((B[i]-B[i-1]).length/48))
    for j in range(n):
        tile(len(verts)//20,*[arr[i-1].lerp(arr[i],k/n) for arr in [A,B] for k in [j,j+1]])
me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update()
for index,field in enumerate(['Flag','Pitch','Shading','Seed']):
    uv=me.uv_layers.new(name=field)
    for l in me.loops:uv.data[l.index].uv=params[l.vertex_index][index]
me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
o=bpy.data.objects.new(name,me);s.collection.objects.link(o);bpy.ops.object.select_all(action='DESELECT')
o.select_set(True);bpy.context.view_layer.objects.active=o
bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.mesh.quads_convert_to_tris();bpy.ops.object.mode_set(mode='OBJECT')
export(name)
