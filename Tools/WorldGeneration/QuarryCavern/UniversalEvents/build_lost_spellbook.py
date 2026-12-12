"""Blender 5.1 background. Reuse the original shrine and evildeer book2 (CC BY 4.0).
See SourceAssets/SpellbookEvildeer20261009/ATTRIBUTION.md. Keep both originals intact.
"""
from pathlib import Path
import math
import bpy
import bmesh
from mathutils import Matrix, Vector

PROJECT = Path(__file__).resolve().parents[4]
EVENTS = PROJECT.joinpath("Content").resolve().parent / "ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents"
OUT = EVENTS / "LostSpellbook"
OUT.mkdir(parents=True, exist_ok=True)
NAME = "SM_DungeonEvent_LostSpellbook"
bpy.ops.wm.read_factory_settings(use_empty=True)


def append_object(path, name):
    with bpy.data.libraries.load(str(path), link=False) as (_, loaded):
        loaded.objects = [name]
    obj = loaded.objects[0]
    bpy.context.collection.objects.link(obj)
    return obj


def activate(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def export(obj, name):
    activate(obj)
    obj.name = name
    bpy.ops.export_scene.fbx(filepath=str(OUT / (name + ".fbx")), use_selection=True,
                             object_types={"MESH"}, axis_forward="-Y", axis_up="Z",
                             mesh_smooth_type="FACE", colors_type="LINEAR", path_mode="STRIP",
                             use_tspace=True, bake_anim=False, add_leaf_bones=False)


shrine = append_object(EVENTS / "BrokenCrystalDagger/SM_DungeonEvent_BrokenCrystalDagger_Master.blend",
                       "SM_DungeonEvent_BrokenCrystalDagger")
bm = bmesh.new()
bm.from_mesh(shrine.data)
remove = {i for i, mat in enumerate(shrine.data.materials)
          if mat.name.split(".")[0] in {"DaggerBody", "FractureGlow"}}
if len(remove) != 2:
    raise ValueError("Original pedestal material layout changed")
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in remove], context="FACES")
bm.to_mesh(shrine.data)
bm.free()
activate(shrine)
bpy.ops.object.material_slot_remove_unused()
export(shrine, NAME)

# The static export is in cm with its origin on the spine. Center the cover on the
# cap, scaled up for the display, and follow the original stone's -0.014 X slope.
book = append_object(PROJECT / "SourceAssets/SpellbookEvildeer20261009/Spellbook_Alchemy.blend",
                     "SM_Spellbook_Alchemy_Closed")
book.data.materials.clear()
book.data.materials.append(bpy.data.materials.new("BookCover"))
book.matrix_world = Matrix.Identity(4)
book.data.transform(Matrix.Scale(.0155, 4))
lo = Vector([min(v.co[i] for v in book.data.vertices) for i in range(3)])
hi = Vector([max(v.co[i] for v in book.data.vertices) for i in range(3)])
book.data.transform(Matrix.Translation(-(lo + hi) * .5))
top = (hi.z - lo.z) * .5
width = hi.x - lo.x
backing = bpy.data.materials.new("IndigoLeather")
gold = bpy.data.materials.new("GoldInscription")
line_y = -(hi.y - lo.y) * .275
parts = [book]


def ribbon(w, h, z, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, line_y, z))
    obj = bpy.context.object
    obj.dimensions = (w, h, .0012)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    bevel = obj.modifiers.new("Rolled edge", "BEVEL")
    bevel.width, bevel.segments = .00052, 2
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    parts.append(obj)


ribbon(width * .94, .043, top + .00005, gold)
ribbon(width * .926, .040, top + .00056, backing)
bpy.ops.object.text_add()
letters = bpy.context.object
curve = letters.data
curve.font = bpy.data.fonts.load(str(PROJECT / "Content/UI/CookingManual/Fonts/LXGWWenKai-Medium.ttf"))
curve.body = "给我亲爱的帕维尔"
curve.align_x = "CENTER"
curve.align_y = "CENTER"
curve.resolution_u = 4
curve.extrude = .007
curve.materials.append(gold)
bpy.ops.object.convert(target="MESH")
letters = bpy.context.object
scale = width * .85 / letters.dimensions.x
letters.scale = (scale,) * 3
letters.location = (0, line_y, top + .00124)
parts.append(letters)
activate(book)
for obj in parts:
    obj.select_set(True)
bpy.ops.object.join()
book.data.transform(Matrix.Translation((0, 0, .643 + top)) @
                    Matrix.Rotation(math.atan(.014), 4, "Y") @ Matrix.Rotation(math.radians(86), 4, "Z"))
export(book, NAME + "_Book")
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / (NAME + "_Master.blend")))
