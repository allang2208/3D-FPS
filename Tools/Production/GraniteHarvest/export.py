"""Export four PCG-compatible rotations of the chosen multiview model. Preserve per-slot footprints."""
import bpy,bmesh,sys,math,json
from pathlib import Path
from mathutils import Vector,Matrix
out=Path(sys.argv[sys.argv.index('--')+1])
scene=bpy.context.scene
src=next(o for o in scene.objects if o.type=='MESH' and 'job' in o)
base=src.data
srcjob=src['job']
bpy.data.objects.remove(src,do_unlink=True)
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=1
gallery=bpy.data.collections.new("Granite | Four harvest slots")
scene.collection.children.link(gallery)
material=bpy.data.materials.new("Mat_HostRock")
material.use_nodes=True
nt=material.node_tree
p=nt.nodes.get('Principled BSDF')
def sample(suffix,y):
    t=nt.nodes.new("ShaderNodeTexImage")
    t.image=bpy.data.images.load(str(out/'Textures'/('T_HillsGraniteMV_'+suffix+'.png')))
    t.image.colorspace_settings.name='sRGB' if suffix=='BC' else 'Non-Color'
    t.image.pack()
    t.location=(-960,y)
    return t.outputs[0]
nt.links.new(sample('BC',460),p.inputs['Base Color'])
nt.links.new(sample('R',120),p.inputs['Roughness'])
normal=nt.nodes.new('ShaderNodeNormalMap')
normal.location=(-260,-300)
curve=nt.nodes.new('ShaderNodeRGBCurve')
curve.location=(-625,-300)
curve.mapping.curves[1].points[0].location=(0,1)
curve.mapping.curves[1].points[-1].location=(1,0)
curve.mapping.update()
nt.links.new(sample('N',-220),curve.inputs['Color'])
nt.links.new(curve.outputs['Color'],normal.inputs['Color'])
nt.links.new(normal.outputs['Normal'],p.inputs['Normal'])
def bounds(data):
    return [Vector([fn(v.co[i] for v in data.vertices) for i in range(3)]) for fn in (min,max)]
# Convex supports sampled from three adjoining sections. No collision across empty upper silhouette.
def hull(name,points):
    bm=bmesh.new()
    coords=set()
    for i in range(74):
        z=2*(i+.5)/74-1
        a=2.39996323*i
        xy=math.sqrt(1-z*z)
        axis=Vector((math.cos(a)*xy,math.sin(a)*xy,z))
        coords.add(tuple(max(points,key=axis.dot)))
    for pt in sorted(coords):bm.verts.new(pt)
    bmesh.ops.convex_hull(bm,input=bm.verts[:],use_existing_faces=False)
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context="VERTS")
    bmesh.ops.triangulate(bm,faces=bm.faces[:])
    mesh=bpy.data.meshes.new(name)
    bm.to_mesh(mesh);bm.free()
    ob=bpy.data.objects.new(name,mesh)
    gallery.objects.link(ob)
    return ob
records=[]
# Centimetres taken from the live mesh bounds. Keep the old size-based yield split.
for i,(width,yaw) in enumerate(((283.77550,0),(248.10995,180),(229.75379,90),(294.44724,-90))):
    name=f"SM_LS_Rock_0{i}A_Stone"
    me=base.copy()
    me.name=name
    me.materials.clear()
    me.materials.append(material)
    lo,hi=bounds(me)
    scale=(width/100)/(hi.x-lo.x)
    rotation=Matrix.Rotation(math.radians(yaw),3,'Z')
    foot=(hi.z-lo.z)*.115
    sections=[[],[],[]]
    for v in me.vertices:
        q=v.co.copy()
        f=(q.x-lo.x)/(hi.x-lo.x)
        h=q.z-lo.z
        q.z=(h-foot) if h>=foot else ((h/foot)-1)*(.36/scale)
        v.co=rotation@(q*scale)
        for k,(left,right) in enumerate([(-.01,.435),(.40,.705),(.67,1.01)]):
            if left<=f<=right:sections[k].append(v.co.copy())
    me.update()
    ob=bpy.data.objects.new(name,me)
    gallery.objects.link(ob)
    ob['source_job']=srcjob
    ob['mesh_yaw_deg']=yaw
    colliders=[hull(f"UCX_{name}_{k:02}",pts) for k,pts in enumerate(sections)]
    bpy.ops.object.select_all(action='DESELECT')
    for q in [ob,*colliders]:q.select_set(True)
    bpy.context.view_layer.objects.active=ob
    lo,hi=bounds(me)
    fbx=out/'FBX'/(name+'.fbx')
    bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={'MESH'},apply_unit_scale=True,
            apply_scale_options='FBX_SCALE_ALL',mesh_smooth_type='FACE',use_tspace=True,
            add_leaf_bones=False,bake_anim=False,path_mode='STRIP',use_custom_props=False)
    records.append(dict(name=name,shape=f"0{i}A",mineral="Stone",slots=1,source_job=srcjob,yaw=yaw,
                tris=len(me.polygons),ucx_tris=sum(len(q.data.polygons) for q in colliders),
                size_cm=[round(x*100,4) for x in hi-lo],min_z_cm=round(lo.z*100,4),max_z_cm=round(hi.z*100,4),fbx=str(fbx)))
    for q in [ob,*colliders]:
        q.location=(3.5*(i%2),3.5*(i//2),0)
        if q!=ob:q.hide_render=True;q.hide_set(True)
    print("GRANITE exported",name,len(me.polygons),flush=True)
(out/'variants.json').write_text(json.dumps(records,indent=2),encoding='utf8')
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Granite_Harvest.blend'),compress=True)
