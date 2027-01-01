"""Keep the wood, feather and nock materials intact. Coalesce constant PBR regions into one steel/binding slot."""
import bpy, bmesh, math
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1

# Linear albedo values also consumed by the Unreal material authoring script.
SPECS = {
    'ArrowSteelForged': ([.42, .44, .46], .9, .32),
    'ArrowSteelEdge': ([.55, .57, .59], .95, .23),
    'ArrowBindingSteel': ([.09, .075, .046], 0., .73),
    'ArrowBindingPoison': ([.035, .09, .026], 0., .77),
    'ArrowBindingSerrated': ([.16, .028, .018], 0., .75),
    'ArrowVenomCoat': ([.028, .11, .009], 0., .27),
}
materials = {}
for name, (color, metal, rough) in SPECS.items():
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1)
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*color, 1)
    shader.inputs['Metallic'].default_value = metal
    shader.inputs['Roughness'].default_value = rough
    materials[name] = mat

with bpy.data.libraries.load(str(SOURCE), link=False) as (available, selected):
    selected.objects = ['SM_Bow_WoodArrow']
wood = selected.objects[0]
scene.collection.objects.link(wood)
wood.hide_render = True
# Author-source shaft color predates the live ash finish; use its current stain
# for the icon scene. UE meshes reuse the actual existing scan-based material.
for mat in wood.data.materials:
    if mat and mat.name.startswith('ArrowWood'):
        shader = mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value = (.9, .68, .38, 1)

def mesh(name, vertices, faces, material):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    data.materials.append(materials[material])
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(data)
    bm.free()
    return obj

def bevel(obj, width=.00018):
    bpy.context.view_layer.objects.active = obj
    mod = obj.modifiers.new('Fine ground edges', 'BEVEL')
    mod.width = width
    mod.segments = (2,1,1)[LOD]
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(28)
    mod.use_clamp_overlap = True
    bpy.ops.object.modifier_apply(modifier=mod.name)

def cylinder(name, x, radius, length, material, y=0., z=0., sides=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=min(sides,[24,16,10][LOD]), radius=radius, depth=length,
        location=(x, y, z), rotation=(0, math.pi / 2, 0))
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(materials[material])
    for poly in obj.data.polygons:
        poly.use_smooth = len(poly.vertices) == 4
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bevel(obj, .00012)
    return obj

def diamond_head(name, rings, material):
    vertices = []
    for x, width, ridge in rings:
        vertices.extend([(x, -width, 0), (x, 0, ridge), (x, width, 0), (x, 0, -ridge)])
    faces = [(3, 2, 1, 0)]
    for r in range(len(rings) - 1):
        for i in range(4):
            faces.append((r * 4 + i, r * 4 + (i + 1) % 4,
                (r + 1) * 4 + (i + 1) % 4, (r + 1) * 4 + i))
    start = (len(rings) - 1) * 4
    faces.append(tuple(start + i for i in range(4)))
    obj = mesh(name, vertices, faces, material)
    bevel(obj, .00009)
    return obj

def body_without_head():
    obj = wood.copy()
    obj.data = wood.data.copy()
    scene.collection.objects.link(obj)
    obj.hide_render = False
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    indices = [i for i, m in enumerate(obj.data.materials) if m and 'Steel' in m.name]
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in indices], context='FACES')
    unused = [v for v in bm.verts if not v.link_faces]
    if unused:
        bmesh.ops.delete(bm, geom=unused, context='VERTS')
    bm.to_mesh(obj.data)
    bm.free()
    return obj

def binding(material):
    # Individual waxed thread turns around the retained shaft, below the socket.
    result = []
    if LOD==2:
        return [cylinder('Binding sleeve',.30142,.00348,.00954,material)]
    # Keep the serrated head's silhouette and spend fewer corners on its sub-mm cord.
    turns=(12 if material=='ArrowBindingSerrated' else 16) if LOD==0 else 10
    for i in range(14):
        bpy.ops.mesh.primitive_torus_add(major_segments=turns, minor_segments=(5,4)[LOD],
            location=(.297 + i * .00068, 0, 0), rotation=(0, math.pi / 2, 0),
            major_radius=.00313, minor_radius=.00035)
        obj = bpy.context.object
        obj.name = 'WaxedBinding'
        obj.data.materials.append(materials[material])
        for f in obj.data.polygons:
            f.use_smooth = True
        result.append(obj)
    return result

arrows = {}
for variant, bind in [('ArmorPiercing', 'Steel'), ('Poison', 'Poison'), ('Serrated', 'Serrated')]:
    body = body_without_head()
    objects = [body, cylinder('TaperSocket', .317, .00365, .025, 'ArrowSteelForged')]
    objects += binding('ArrowBinding' + bind)
    objects.append(cylinder('SocketLip', .305, .0039, .0014, 'ArrowSteelEdge'))
    if variant == 'ArmorPiercing':
        # Compact bodkin: four pronounced ridges, a continuous tapered tip.
        objects.append(diamond_head('FourRidgeBodkin', [(.326,.0038,.0038),
            (.342,.0043,.0043),(.375,.001,.001),(.38,.00005,.00005)], 'ArrowSteelEdge'))
    elif variant == 'Poison':
        head = diamond_head('VenomLeaf', [(.326,.0033,.0023),(.334,.010,.0028),
            (.346,.0125,.003),(.360,.0087,.0024),(.38,.00005,.00005)], 'ArrowSteelForged')
        # Shallow rounded channels in the two faces; recessed green coating is
        # separate material and follows the cut instead of coloring all the metal.
        for y in (-.004, .004):
            for z in (-.0028, .0028):
                bpy.ops.mesh.primitive_uv_sphere_add(segments=[16,10,8][LOD], ring_count=[9,6,5][LOD], location=(.347,y,z))
                cutter = bpy.context.object
                cutter.scale = (.012, .00115, .0015)
                bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
                bpy.context.view_layer.objects.active = head
                mod = head.modifiers.new('RecessedVenomChannel', 'BOOLEAN')
                mod.operation = 'DIFFERENCE'
                mod.solver = 'EXACT'
                mod.object = cutter
                bpy.ops.object.modifier_apply(modifier=mod.name)
                bpy.data.objects.remove(cutter, do_unlink=True)
                bpy.ops.mesh.primitive_uv_sphere_add(segments=[14,10,8][LOD], ring_count=[8,6,5][LOD],
                    location=(.347,y,math.copysign(.00148,z)))
                coat = bpy.context.object
                coat.name = 'RecessedVenomCoating'
                coat.scale = (.0105,.00065,.00026)
                coat.data.materials.append(materials['ArrowVenomCoat'])
                for face in coat.data.polygons:
                    face.use_smooth = True
                objects.append(coat)
        objects.append(head)
    else:
        # A continuous broadhead with backwards-facing saw teeth, solid sidewalls.
        half = [(.326,.0033),(.329,.008),(.329,.017),(.337,.012),
                (.338,.018),(.346,.012),(.347,.0165),(.354,.010),
                (.355,.013),(.362,.0078),(.364,.009),(.38,.00005)]
        outline = half + [(x,-y) for x,y in reversed(half)]
        vertices = [(x,y,z) for z in (-.0014,.0014) for x,y in outline]
        n = len(outline)
        faces = [tuple(reversed(range(n))), tuple(n+i for i in range(n))]
        faces += [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        head = mesh('ReverseSerrationBroadhead', vertices, faces, 'ArrowSteelEdge')
        bevel(head, .00035)
        objects.append(head)
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    arrow = bpy.context.object
    arrow.name = 'SM_Arrow_' + variant
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    me=arrow.data
    old=list(me.materials)
    main=[m for m in old if m and m.name not in SPECS and 'Steel' not in m.name]
    if len(main)!=3:raise RuntimeError([m.name for m in main])
    finish=bpy.data.materials.get('ArrowHeadFinish') or bpy.data.materials.new('ArrowHeadFinish')
    colors=me.color_attributes
    while len(colors):colors.remove(colors[0])
    colors.new(name='ArrowColor',domain='CORNER',type='BYTE_COLOR')
    if not len(me.uv_layers):me.uv_layers.new(name='UVMap')
    while len(me.uv_layers)>1:me.uv_layers.remove(me.uv_layers[-1])
    me.uv_layers.new(name='Response')
    rgb=me.color_attributes.active_color;response=me.uv_layers[1];uv=me.uv_layers[0]
    mapped=[]
    for face in me.polygons:
        mat=old[face.material_index]
        if mat in main:
            mapped.append(main.index(mat))
            continue
        color,metal,rough=SPECS[mat.name]
        mapped.append(3)
        # Reuse native wrap UVs. For unwrapped metal, project each contiguous
        # planar group together so a new tangent frame is not split at every face.
        i=max(range(3),key=lambda axis:abs(face.normal[axis]))
        a,b=(i+1)%3,(i+2)%3
        ll=list(face.loop_indices)
        native=abs(sum(uv.data[j].uv.x*uv.data[k].uv.y-uv.data[k].uv.x*uv.data[j].uv.y
                       for j,k in zip(ll,ll[1:]+ll[:1])))>1.e-8
        for j in face.loop_indices:
            xyz=me.vertices[me.loops[j].vertex_index].co
            rgb.data[j].color=(*color,1.)
            response.data[j].uv=(metal,rough)
            if not native:
                uv.data[j].uv=((xyz[a]-(.34 if a==0 else 0))*16,
                               (xyz[b]-(.34 if b==0 else 0))*16)
    me.materials.clear()
    for m in main+[finish]:me.materials.append(m)
    for f,m in zip(me.polygons,mapped):f.material_index=m
    me.uv_layers.active_index=0
    target=EXPORT/(arrow.name+('_LOD'+str(LOD) if LOD else '')+'.fbx')
    bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',
        bake_anim=False,mesh_smooth_type='FACE',colors_type='SRGB',path_mode='STRIP',use_triangles=True)
    print('ARROW',LOD,variant,[m.name for m in me.materials],flush=True)
