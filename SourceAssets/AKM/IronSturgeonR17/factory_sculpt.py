"""Fit the Red Ridge's ornamental return directly to its existing factory wood artwork."""
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


HERE = Path(__file__).resolve().parent
SOURCES = HERE.parents[1]
STEM = "SM_AKM_RedRidge_FactoryWoodStock"
WOOD_SLOT = "RedRidgeFactoryWood"
LAYER_SLOT = "RR_ReferenceLayers"
BODY_PARTS = ("R15 | Inline graphite stock collar", "Continuous rolled silhouette",
              "04 Back crest and ruby arch")
ROLE_PATHS = {
    WOOD_SLOT: "/Game/Weapons/AKMIntegration/SovietFab/M_AKM_Soviet_PBR",
    LAYER_SLOT: "/Game/Weapons/AKMIronSturgeon/R6/ReferenceR16/M_RR_ReferenceLayers_R16",
}


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def mix(a, b, t):
    return a + (b - a) * t


def ease(lo, hi, value):
    t = min(1., max(0., (value - lo) / (hi - lo)))
    return t * t * (3. - 2. * t)


def surface(obj, transform):
    mesh = obj.data
    points = [transform @ v.co for v in mesh.vertices]
    return BVHTree.FromPolygons(points, [tuple(p.vertices) for p in mesh.polygons])


def outside(trees, center, direction):
    start = center + .09 * direction
    distances = [t.ray_cast(start, -direction, .09)[3] for t in trees]
    return max((.09 - hit for hit in distances if hit is not None), default=None)


# Shoulder, lower roll, and bevels in the sculptor's cross section. Angles are
# measured from the middle of each flank. The continuous wood blend below
# takes over this drawing throughout the rear of the cheeks.
LANES = (
    (-math.pi/2, 0., "graphite"), (-.85, .00003, "graphite"),
    (-.56, .00014, "weave"), (-.375, .00020, "graphite"),
    (-.342, .00011, "wine"), (-.299, .00034, "wine"),
    (-.235, .00068, "wine"), (-.173, .00049, "wine"),
    (-.150, .00018, "graphite"), (-.135, .00002, "copper"),
    (-.110, .00002, "graphite"), (-.081, .00010, "graphite"),
    (-.052, .00064, "weave"), (.008, .00072, "weave"),
    (.89, .00023, "weave"), (1.14, .00008, "graphite"),
    (math.pi/2, 0., "graphite"),
)


def circumferential_samples():
    # Each side gets identical art registration, with the resampled wood
    # supplying the subtle asymmetry of its real perimeter.
    half = []
    for (a, h, lane), (b, k, _) in zip(LANES, LANES[1:]):
        count = math.ceil((b-a)/.062)
        for i in range(count):
            half.append((mix(a, b, i/count), mix(h, k, i/count), lane))
    half.append(LANES[-1])
    right = [(a, h, lane, 1) for a, h, lane in half]
    left = [(half[i][0], half[i][1], half[i-1][2], -1) for i in range(len(half)-2, 0, -1)]
    # The edge leaving the crown uses the lane below it on the left flank.
    right[-1] = (*half[-1][:2], half[-2][2], 1)
    return right + left


def drawn_radius(angle, shoulder, top, bottom, center_z):
    # Half-outline from the center of the sole to the center of the roof.
    breadth_height = ((0., 0.), (.46, .010), (.72, .040), (.88, .105),
                      (.97, .193), (1., .285), (1., .64), (.988, .755),
                      (.94, .865), (.835, .951), (.70, .990), (.58, 1.), (0., 1.))
    points = [(x*shoulder, mix(bottom, top, z)-center_z) for x, z in breadth_height]
    dx, dz = math.cos(angle), math.sin(angle)
    for (ax, az), (bx, bz) in zip(points, points[1:]):
        ex, ez = bx-ax, bz-az
        det = dx*ez - dz*ex
        if abs(det) < 1.e-9:
            continue
        along = (ax*dz - az*dx)/det
        if -.000001 <= along <= 1.000001:
            return (ax*ez - az*ex)/det
    raise ValueError("Missing ornamental outline")


def artwork_uv(lane, xyz, side, center_x):
    x, y, z = xyz
    if lane == "weave":
        # A registered patch in the upper rear R16 scute. Preserve lateral
        # and crown texture density as the skin turns over the profile.
        px = 1748. + (y-.056)*2630.
        py = 279. + (.051-z)*1670. + .48*(.022-abs(x-center_x))*1100.
        return px/2172., 1.-(py-240.)/543.
    if lane == "wine":
        return (1220.+(y-.056)*2420.)/2172., 1.-(426.+(.034-z)*1150.-240.)/543.
    v = .163 if lane == "copper" else .091
    return .408+(y-.056)*2.07, v + (z-.028)*.35 + abs(x-center_x)*.16


def new_wrap(wood, body_surfaces, stock_surface, native_roof, body_tail, material):
    cx, end_y, roof_z = native_roof
    mid_z = roof_z-.0224
    start_y = body_tail-.0052
    # Place the front edge inside the sloping illustrated shell. Toward the
    # wood, the side tips extend farther than the roof or sole. The final
    # folded edge crosses the donor skin, so it sits down along its contour.
    us = (0., .045, .10, .16, .22, .28, .34, .40, .46, .52, .58, .64,
          .69, .735, .78, .82, .86, .90, .935, .956, .970, .982, .993, 1.)
    samples = circumferential_samples()
    vertices, faces, face_uvs = [], [], []
    for u in us:
        for angle, scute_height, _, side in samples:
            sweep = (-.080+.21*math.sin(math.pi*u)-.028*u) * math.exp(-((angle+.16)/.57)**4)
            theta = angle + sweep
            tip = math.exp(-((angle-.056)/.75)**2)*math.cos(angle)**2
            rear = end_y + .0033 + .0147*tip + .0008*math.sin(angle)
            y = mix(start_y, rear, u)
            center = Vector((cx, y, mid_z))
            direction = Vector((side*math.cos(theta), 0., math.sin(theta)))
            track = ease(start_y, end_y-.006, y)
            guide = drawn_radius(theta, mix(.0190, .0215, track),
                                 mix(roof_z-.0014, roof_z-.00053, track),
                                 mix(.0030, .0068, track), mid_z)
            exposed = ease(start_y, body_tail+.004, y)
            if exposed < 1.:
                anchor = outside(body_surfaces, center, direction)
                if anchor is not None:
                    guide = mix(min(guide, anchor-.00065), guide, exposed)
            sample_center = Vector((cx, max(end_y-.0010, y), mid_z))
            wood_radius = outside((stock_surface,), sample_center, direction)
            if wood_radius is None:
                raise ValueError(f"No wood surface along {angle} at {sample_center.y}")
            blend = ease(end_y-.0148, end_y-.0024, y)
            # Flat shaded pull of the wood material stays visible beyond the
            # very short return. Its original vertices and UVs are untouched.
            rim = .00043 + .00017*math.cos(theta)**2
            edge = mix(rim, .00019, ease(.95, .980, u))
            edge = mix(edge, -.00052, ease(.982, 1., u))
            relief = scute_height*exposed*(1.-ease(.91, .976, u))
            radius = mix(guide, wood_radius+edge, blend) + relief
            vertices.append(tuple(center+radius*direction))
    n = len(samples)
    for i, u in enumerate(us[:-1]):
        for j, (_, _, lane, side) in enumerate(samples):
            k = (j+1) % n
            face = (i*n+j, (i+1)*n+j, (i+1)*n+k, i*n+k)
            if u >= .956 or (lane == "copper" and not .22 <= u < .82):
                lane = "graphite"
            faces.append(face)
            face_uvs.append([artwork_uv(lane, vertices[index], side, cx) for index in face])
    mesh = bpy.data.meshes.new("Factory wood | sculpted carbon cheeks and wine return")
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(material)
    mesh.update()
    uv = mesh.uv_layers.new(name=wood.data.uv_layers.active.name)
    for face, corners in zip(mesh.polygons, face_uvs, strict=True):
        face.use_smooth = True
        for loop, point in zip(face.loop_indices, corners, strict=True):
            uv.data[loop].uv = point
    obj = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def load_material(source, name):
    with bpy.data.libraries.load(str(source), link=False) as (_, target):
        target.materials = [name]
    material, = target.materials
    if not material:
        raise ValueError(f"Missing material {name} in {source}")
    return material


def author(archive, batch_root, output):
    output.mkdir(parents=True, exist_ok=True)
    last_art = archive / "R15_InlineMounts"
    r16_master = archive / "R16_LayeredReturn/AKM_RedRidge_R16_Master.blend"
    old_factory = last_art / (STEM+".fbx")
    game_frame = read(batch_root / "R16_Game11_LayeredReturn/root_transform.json")
    anchors = read(last_art / "R15_SurfaceReady.json")
    old_factory_record = read(batch_root / "R15_StockFit/published.json")
    front = next(f for f in old_factory_record["stock_fits"] if f["part"] == "factory")
    x, ue_y, z = anchors["sockets_mesh_local_cm"]["RR_VisualStockRoof"]
    root_roof = Vector((x/100, -ue_y/100, z/100))
    native_roof = Vector((root_roof.x, front["root_rear_m"], front["root_top_m"]))
    placement = root_roof-native_roof
    to_stock = Matrix.Translation(-placement) @ Matrix(game_frame["donor_to_blender_root"])
    body_tail = (to_stock @ Vector((0., anchors["donor_landmarks"]["rear_body_plane_y"], 0.))).y
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(old_factory), use_custom_normals=True)
    wood, = [obj for obj in bpy.context.selected_objects if obj.type == "MESH"]
    old_material = wood.data.materials[0]
    wood_material = load_material(SOURCES / front["source"], "M_AKM_FactoryStock")
    wood.data.materials[0] = wood_material
    bpy.data.materials.remove(old_material)
    wood_material.name = WOOD_SLOT
    with bpy.data.libraries.load(str(r16_master), link=False) as (_, target):
        target.objects = list(BODY_PARTS)
    body_surfaces = [surface(obj, to_stock @ obj.matrix_world) for obj in target.objects]
    for obj in target.objects:
        bpy.data.objects.remove(obj, do_unlink=True)
    material = bpy.data.materials.get(LAYER_SLOT) or load_material(r16_master, LAYER_SLOT)
    wrap = new_wrap(wood, body_surfaces, surface(wood, wood.matrix_world),
                    native_roof, body_tail, material)
    source = output / "AKM_RedRidge_R17_FactoryWood_Master.blend"
    model = output / (STEM+".fbx")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(source), compress=True, relative_remap=True)
    wood_faces, decorative_faces = len(wood.data.polygons), len(wrap.data.polygons)
    bpy.ops.object.select_all(action="DESELECT")
    wood.select_set(True)
    wrap.select_set(True)
    bpy.context.view_layer.objects.active = wood
    bpy.ops.object.join()
    wood.name = wood.data.name = STEM
    for mat in wood.data.materials:
        if mat.node_tree:
            mat.node_tree.nodes.clear()
    bpy.ops.export_scene.fbx(filepath=str(model), use_selection=True, object_types={"MESH"},
                             axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
                             use_tspace=True, bake_anim=False, path_mode="RELATIVE")
    record = dict(revision="R17_FactoryFit", factory_wood_source=old_factory.as_posix(),
                  collar_reference=r16_master.as_posix(), factory_materials=ROLE_PATHS,
                  runtime_placement_source="R15 StockFit factory and RR_VisualStockRoof",
                  stock_frame_translation=list(placement), body_anchors=anchors["sockets_mesh_local_cm"],
                  blend=source.name, fbx=model.name, original_wood_polygons=wood_faces,
                  ornamental_quads=decorative_faces, combined_triangles=sum(len(f.vertices)-2 for f in wood.data.polygons),
                  exported_parts=["original factory wood", "bilateral swept wrap"],
                  intended_combination="Red Ridge exterior with original AKM wood", gameplay_tested=False)
    (output/"factory_ready.json").write_text(json.dumps(record, indent=2)+"\n", encoding="utf8")


if __name__ == "__main__":
    author(*(Path(name).resolve() for name in sys.argv[sys.argv.index("--")+1:]))
