"""Author the equipment folio's open case in the shared reader's centimetre space.
Blender 5.1 background argument: -- <ArtProduction root>. No changes to either source book.
"""
import bpy
import bmesh
import json
import math
import sys
from pathlib import Path

root = Path(sys.argv[sys.argv.index('--') + 1])
source = root / 'SourceAssets'
folio = source / 'Items/EquipmentBlueprint'
dest = folio / '20261212-OpenCase'
dest.mkdir(exist_ok=True, parents=True)
closed = folio / '20261212-V1/EquipmentBlueprint.blend'
reader = source / 'UI/CookingManual20261208/CookingManual_Master.blend'
name = 'SM_EquipmentDraft_Open'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = .01

# Append the actual V1 PBR material (embedded atlas, no new maps).
with bpy.data.libraries.load(str(closed), link=False) as (_, data):
    data.materials = ['M_EquipmentDraft_Binding']
binding = data.materials[0]
with bpy.data.libraries.load(str(reader), link=False) as (_, data):
    data.objects = ['SM_CookingManual_Binding']
reference = data.objects[0]
W, H = (max(v.co[i] for v in reference.data.vertices) for i in (0, 1))
parts = []

def part(label, bm, mat):
    mesh = bpy.data.meshes.new(label)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    mesh.uv_layers.active.name = 'Atlas'
    obj = bpy.data.objects.new(label, mesh)
    scene.collection.objects.link(obj)
    mesh.materials.append(mat)
    parts.append(obj)

# Keep the six resting page packets with their source UVs, including their central relief.
# The old raised cover, separate corner rails and gutter have no role in the new case.
sheets = bmesh.new()
sheets.from_mesh(reference.data)
page_index = reference.data.materials.find('CookingPageEdges')
remove = [v for v in sheets.verts if v.co.z < 2.94 or
          not any(f.material_index == page_index for f in v.link_faces)]
bmesh.ops.delete(sheets, geom=remove, context='VERTS')
for f in sheets.faces:
    f.material_index = 0
part('Resting leaves', sheets, reference.data.materials[page_index])

# Pixel windows in the closed book's bottom-up 2048 atlas.
def clamp(x):
    return min(max(x, 0.), 1.)

def leather(u, v):
    return 39 + 514*u, 1044 + 985*v

def brass(u, v):
    return 743 + 254*u, 16 + 357*v

def edges(u, v):
    return 605 + 178*u, 1050 + 961*v

def board(u, v):
    # Bring both printed gold fillets into the visible margin outside the moving leaves.
    # The short edge nearest the silk clasps has a smaller projected reveal.
    return 1024 + 43 + 934*u, 319 + 1378*v

def finish(label, bm, stock, top=None):
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.normal_update()
    layer = bm.loops.layers.uv.new('Atlas')
    low = [min(v.co[k] for v in bm.verts) for k in range(3)]
    span = [max(v.co[k] for v in bm.verts)-low[k] for k in range(3)]
    for face in bm.faces:
        axis = max(range(3), key=lambda k: abs(face.normal[k]))
        axes = [(1,2), (0,2), (0,1)][axis]
        zone = top if top and face.normal.z > .96 else stock
        face.smooth = abs(face.normal[axis]) < .993
        for loop in face.loops:
            uv = zone(*(clamp((loop.vert.co[k]-low[k])/span[k]) for k in axes))
            loop[layer].uv = (uv[0]/2048, uv[1]/2048)
    for edge in bm.edges:
        edge.smooth = edge.calc_face_angle(0.) < 1.05
    part(label, bm, binding)

def shape(label, profile, z0, z1, stock, radius, top=None, segments=3):
    bm = bmesh.new()
    a, b = [[bm.verts.new((x, y, z)) for x,y in profile] for z in (z0,z1)]
    bm.faces.new(a[::-1])
    bm.faces.new(b)
    for i in range(len(a)):
        bm.faces.new((a[i-1], a[i], b[i], b[i-1]))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bmesh.ops.bevel(bm, geom=list(bm.verts)+list(bm.edges), offset=radius,
                    segments=segments, affect='EDGES', profile=.52, clamp_overlap=True)
    finish(label, bm, stock, top)

def panel(label, x0, x1, y0, y1, z0, z1, stock, radius, top=None, segments=3):
    shape(label, [(x0,y0),(x1,y0),(x1,y1),(x0,y1)], z0,z1,stock,radius,top,segments)

def dome(label, x, y, z, r):
    bm = bmesh.new()
    n = 16
    rows = []
    for radius,h in [(1,-.11),(1,.05),(.88,.23),(.60,.37),(.24,.44)]:
        rows.append([bm.verts.new((x+r*radius*math.cos(2*math.pi*j/n),
                                  y+r*radius*math.sin(2*math.pi*j/n), z+r*h)) for j in range(n)])
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    for a,b in zip(rows, rows[1:]):
        for j in range(n):
            bm.faces.new((a[j-1],a[j],b[j],b[j-1]))
    finish(label, bm, brass)

# The right and left boards sit against the same physical anchor as the interactive bookmarks.
seat = .484875
for sx in (-1,1):
    panel('Indigo case', sx*.12, sx*(W-.018), -H+.018, H-.018, 0,seat,leather,.072,board,4)
    panel('Gatherings', sx*.56,sx*14.737,-11.29,11.29,seat-.056,2.946,edges,.062)
    for sy in (-1,1):
        # Upper arms end just before the clasp foot at |x|=14.233 cm. Bottom pair follow
        # the full long-arm silhouette of the V1 cover. Each guard wraps both board edges.
        arm = 1.193 if sy > 0 else 2.315
        width = .405 if sy > 0 else .573
        foot = 2.44
        def corner(dx,dy):
            return sx*(W-dx),sy*(H-dy)
        def hardware(label, poly, low, high, radius):
            shape(label, [corner(*p) for p in poly],low,high,brass,radius)
        silhouette = [(0,.103),(.103,0),(arm,0),(arm,width*.70),
                      (arm-.186,width),(.795,width),(.58,width+.245),
                      (.58,foot-.24),(.403,foot),(0,foot)]
        hardware('Mitred corner shoe',silhouette,.409,.591,.038)
        hardware('Turned corner return',
                 [(0,.103),(.103,0),(arm-.033,0),(arm-.033,.105),(.169,.105),
                  (.106,.17),(.106,foot-.036),(0,foot-.036)],.069,.463,.024)
        for a,b,r in [(.293,.217 if sy>0 else .289,.122),
                      (arm-.295,width*.46,.086),(.275,foot-.447,.094)]:
            dome('Hammered cap pin', *corner(a,b), .589, r)

# A turned indigo hinge and paired gilt lines on the five cords echo the closed spine.
panel('Rounded spine core',-.69,.69,-H+.078,H-.078,.025,2.842,leather,.19)
panel('Goatskin gutter',-.255,.255,-11.978,11.978,2.786,2.927,leather,.057)
for y in (-10.11,-5.055,0,5.055,10.11):
    panel('Sewn spine rib',-.252,.252,y-.154,y+.154,2.887,2.982,leather,.043)
    for sign in (-1,1):
        mid = y + sign*.164
        panel('Gilt spine cord',-.249,.249,mid-.021,mid+.021,2.904,2.963,brass,.011,segments=2)

# Save editable parts and an aligned, triangulated reader mesh in one FBX.
bpy.context.view_layer.update()
for obj in parts:
    obj.select_set(True)
bpy.context.view_layer.objects.active = parts[1]
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            sp = area.spaces.active
            sp.region_3d.view_location = (0,0,1.5)
            sp.region_3d.view_rotation = (1,0,0,0)
            sp.region_3d.view_distance = 46
            sp.overlay.show_floor = False
            sp.overlay.show_axis_x = sp.overlay.show_axis_y = False
bpy.ops.wm.save_as_mainfile(filepath=str(dest/'OpenCase.blend'),compress=True)
bpy.ops.object.join()
item = bpy.context.object
item.name = item.data.name = name
bm = bmesh.new()
bm.from_mesh(item.data)
bmesh.ops.triangulate(bm, faces=list(bm.faces),quad_method='BEAUTY')
bm.to_mesh(item.data)
bm.free()
item.data.update()
for i,mat in enumerate(item.data.materials):
    item.data.materials[i] = bpy.data.materials.new('LeafEdges' if mat.name == 'CookingPageEdges' else 'DraftBinding')
bpy.ops.export_scene.fbx(filepath=str(dest/(name+'.fbx')), use_selection=True,object_types={'MESH'},
    axis_forward='-Y',axis_up='Z',apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',
    mesh_smooth_type='FACE',use_tspace=True,bake_anim=False,path_mode='STRIP')
recipe = dict(mesh=name,source=[str(closed),str(reader)],triangles=len(item.data.polygons),
              atlas='M_EquipmentDraft_Binding',bookmark_seat_cm=seat)
(dest/'geometry.json').write_text(json.dumps(recipe,indent=2),encoding='utf8')
print('OPEN_CASE_AUTHORED',recipe)
