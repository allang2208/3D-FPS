"""Convert the three accepted, UV-baked rocks to surface-rooted, individually collidable UE source files."""
import bpy, bmesh, math, json, sys
from mathutils import Vector, Matrix
from pathlib import Path
out = Path(sys.argv[sys.argv.index('--')+1])
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=1.0
gallery=bpy.data.collections.new('Granite | harvest slots 01A-03A')
scene.collection.children.link(gallery)

# Existing baked instances have a fixed scale. X/Y span >= 165 or exposed height >= 98 cm
# decides large stone rewards. For the tall fin preserve the same switch via its Z extent.
# (slot, source, old horizontal extent cm, groundline as fraction of height, Z rotation)
slots=[(1,'A_Slab',248.10995,.072,0),(2,'B_Fin',229.75379,.068,90),(3,'C_Erratic',294.44724,.117,-90)]

def material_for(key):
    material=bpy.data.materials.new("Mat_HostRock_"+key)
    material.use_nodes=True
    nt=material.node_tree
    p=nt.nodes.get("Principled BSDF")
    def sample(suffix,y):
        t=nt.nodes.new("ShaderNodeTexImage")
        t.image=bpy.data.images.load(str(out/'Textures'/('T_HillsGraniteMV_'+key+'_'+suffix+'.png')))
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
    return material

def bounds(me):
    return [Vector([fn(v.co[i] for v in me.vertices) for i in range(3)]) for fn in (min,max)]

def collider(name,cloud):
    # Sample actual support vertices, including the axis extrema. No box or collision at the
    # extreme corners of the bounding volume. Each section overlaps the next by a small band.
    normals=[Vector((x,y,z)) for x,y,z in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1))]
    for i in range(98):
        z=2*(i+.5)/98-1
        a=2.39996323*i
        r=math.sqrt(1-z*z)
        normals.append(Vector((math.cos(a)*r,math.sin(a)*r,z)))
    coords={tuple(max(cloud,key=axis.dot)) for axis in normals}
    bm=bmesh.new()
    for co in sorted(coords):bm.verts.new(co)
    bmesh.ops.convex_hull(bm,input=bm.verts[:],use_existing_faces=False)
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
    bmesh.ops.triangulate(bm,faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:])
    me=bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o=bpy.data.objects.new(name,me)
    gallery.objects.link(o)
    return o

def regions(key,x,y,z):
    if key=='A_Slab':
        # The thin lip gets its own hull. The broad end consists of two overlapping ledges.
        return [x<=.215, .183<=x<=.565, x>=.531 and z<=.533, x>=.531 and z>=.481]
    if key=='B_Fin':
        # Separate the base, the low shoulder, the peak and the tilted outer blade.
        ridge=x-.19*(z-.45)
        return [z<=.366, z>=.325 and x<=.346, z>=.325 and x>=.31 and ridge<=.788,
                z>=.325 and ridge>=.757]
    # The domed back and chipped right flank have different radii.
    return [x<=.382,.34<=x<=.704,x>=.663]

def export(i,key,cm,embed,yaw):
    with bpy.data.libraries.load(str(out/(key+'_UV.blend')),link=False) as (lib,borrow):
        borrow.objects=[key+'  |  Granite 1536']
    ob=borrow.objects[0]
    if not ob or ob.get('variant')!=key:raise ValueError(key)
    gallery.objects.link(ob)
    ob.matrix_world=Matrix.Identity(4)
    name=f'SM_LS_Rock_0{i}A_Stone'
    ob.name=ob.data.name=name
    me=ob.data
    me.materials.clear()
    me.materials.append(material_for(key))
    lo,hi=bounds(me)
    dims=hi-lo
    heel=dims.z*embed
    scale=(cm/100)/max(dims.x,dims.y,(dims.z-heel)*165/98)
    rot=Matrix.Rotation(math.radians(yaw),3,'Z')
    sections=[[] for _ in regions(key,0,0,0)]
    for v in me.vertices:
        pt=v.co.copy()
        x,y,z=[(pt[j]-lo[j])/dims[j] for j in range(3)]
        # Only reshape the hidden base. This monotone curve is tangent to the visible
        # profile at the collar, avoiding a hard crease. The lowest point goes to -36 cm.
        rel=pt.z-lo.z
        pt.z=rel-heel
        if rel<heel:
            pt.z-=(.36/scale-heel)*(1-rel/heel)**2
        v.co=rot@(pt*scale)
        for active,cloud in zip(regions(key,x,y,z),sections):
            if active:cloud.append(v.co.copy())
    me.update()
    ob["root_depth_cm"]=36
    ob["collar_fraction"]=embed
    ob["mesh_yaw_deg"]=yaw
    hulls=[collider(f'UCX_{name}_{k:02}',cloud) for k,cloud in enumerate(sections)]
    bpy.ops.object.select_all(action='DESELECT')
    for piece in (ob,*hulls):piece.select_set(True)
    bpy.context.view_layer.objects.active=ob
    fbx=out/'FBX'/(name+'.fbx')
    bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={'MESH'},apply_unit_scale=True,
            apply_scale_options='FBX_SCALE_ALL',mesh_smooth_type='FACE',use_tspace=True,
            add_leaf_bones=False,bake_anim=False,path_mode='STRIP',use_custom_props=False)
    low,high=bounds(me)
    for piece in (ob,*hulls):
        piece.location=((i-2)*3.3,0,0)
        if piece!=ob:
            piece.hide_render=True
            piece.hide_set(True)
    print("HARVEST",name,key,len(me.polygons),len(hulls),flush=True)
    return dict(name=name,shape=f'0{i}A',variant=key,mineral='Stone',slots=1,source_job=ob['job'],yaw=yaw,
                tris=len(me.polygons),ucx_tris=sum(len(c.data.polygons) for c in hulls),hulls=len(hulls),
                size_cm=[round(t*100,4) for t in high-low],min_z_cm=round(low.z*100,4),max_z_cm=round(high.z*100,4),
                collar_fraction=embed,fbx=str(fbx))

variants=[export(*slot) for slot in slots]
(out/'variants.json').write_text(json.dumps(variants,indent=2),encoding='utf8')
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/'GraniteABC_Harvest.blend'),compress=True)
