"""Full-height, recessed living surround. Portal-local cm. +X points down the descent."""
import bpy, bmesh, os, json
from pathlib import Path
from math import ceil
src=Path(os.getenv('HM_SOURCE','F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze'))/'PlanA53'
dest=src/'Meshes';dest.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
name='SM_HM_A53_SentinelReturn'
def subdivide(nodes):
    out=[]
    for a,b in zip(nodes,nodes[1:]):
        n=ceil((b-a)/18.)
        out.extend(a+(b-a)*i/n for i in range(n))
    return out+[nodes[-1]]
# The stone liner occupies 130..166 cm, lintel backing Z=330..392.
# Bury the inside lip in solid masonry. The visible plane always ends at -15.7.
ys=subdivide([-327.,-320.,-312.,-260.,-134.,0.,134.,260.,312.,320.,327.])
zs=subdivide([-20.,0.,334.,393.,405.,450.,465.,960.])
def front(y,z):
    if abs(y)>320.:return -9.
    bevel=min(1.,max(0.,(312.-abs(y))/52.))
    # Round the transition over the lintel while leaving the eye visible.
    blend=max(0.,min(1.,(465.-z)/72.))
    return -15.7+78.*bevel*blend*blend*(3.-2.*blend)
bm=bmesh.new();anchors={};vertices={};boundary={}
def point(i,j,back):
    key=(i,j,back)
    if key not in vertices:
        y,z=ys[i],zs[j]
        x=(148.-max(0.,abs(y)-320.) if back else front(y,z))
        v=bm.verts.new((.01*x,-.01*y,.01*z))
        vertices[key]=v
        anchors[v]=0. if back else max(0.,min(1.,(320.-abs(y))/24.,(960.-z)/24.,max(abs(y)-134.,z-334.)/22.))
    return vertices[key]
# Share all vertices on the front and rear, then bridge only the exterior
# edges, including both jamb returns and the underside of the header.
for i,y in enumerate(ys[:-1]):
    for j,z in enumerate(zs[:-1]):
        if y>=-134. and ys[i+1]<=134. and z<334.:continue
        loop=[(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
        for side in (0,1):bm.faces.new([point(*a,side) for a in loop])
        for a,b in zip(loop,loop[1:]+loop[:1]):
            if (b,a) in boundary:del boundary[b,a]
            else:boundary[a,b]=True
for a,b in boundary:
    bm.faces.new([point(*a,0),point(*a,1),point(*b,1),point(*b,0)])
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
for f in bm.faces:f.smooth=True
for e in bm.edges:e.smooth=e.is_manifold and e.calc_face_angle(0.)<.64
uv0=bm.loops.layers.uv.new('StoneScale')
uv1=bm.loops.layers.uv.new('ReliefPin')
for f in bm.faces:
    for lp in f.loops:
        p=lp.vert.co
        lp[uv0].uv=(.42*(p.x if abs(f.normal.y)>.73 else p.y),.42*(p.z if abs(f.normal.z)<.7 else p.x))
        lp[uv1].uv=(anchors[lp.vert],0.)
me=bpy.data.meshes.new(name)
bm.to_mesh(me);bm.free();me.update()
me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
me.materials.append(bpy.data.materials.get('Hedge') or bpy.data.materials.new('Hedge'))
ob=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(ob)
bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
bpy.ops.export_scene.fbx(filepath=str(dest/(name+'.fbx')),use_selection=True,apply_unit_scale=True,
    apply_scale_options='FBX_SCALE_ALL',axis_forward='-Z',axis_up='Y',mesh_smooth_type='FACE',
    use_mesh_modifiers=True,add_leaf_bones=False,bake_anim=False,path_mode='STRIP')
me.calc_loop_triangles()

(src/'kit.json').write_text(json.dumps(dict(name=name,triangles=len(me.loop_triangles)),indent=2),encoding='utf8')
bpy.ops.wm.save_as_mainfile(filepath=str(src/'HM53_SentinelReturn.blend'),compress=True)
print('HM53 exported',name,len(me.loop_triangles),flush=True)
