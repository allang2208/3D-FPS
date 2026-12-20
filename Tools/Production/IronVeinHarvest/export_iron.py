"""Convert the four UV-baked IronVein models to grounded, 1.25x stone-matched scale,
-45 cm flared underground root, and multi-hull UCX UE FBX source files.
"""
import bpy, bmesh, math, json, sys
from mathutils import Vector, Matrix
from pathlib import Path

out = Path(sys.argv[sys.argv.index("--") + 1])
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0
gallery = bpy.data.collections.new("IronVein | harvest slots 00A-03A")
scene.collection.children.link(gallery)

# Match HillsRiverHarvest_20261220 1.25x harvestable granite stone dimensions & -45 cm underground root!
# (slot_idx, variant_key, target_span_cm, collar_fraction, yaw_deg, use_tall_spire_scale)
# Stone reference spans (1.25x): 00A=354.7cm, 01A=310.1cm, 02A(tall fin)=215.6cm total / 170.6cm exposed, 03A=368.1cm
SLOTS = [
    (0, "A_RidgeLode",  354.72, 0.080,   0, False),
    (1, "B_BandedSlab", 310.14, 0.075,   0, False),
    (2, "C_SpireVein",  287.19, 0.070,  90, True),   # Uses same (z-heel)*165/98 formula as B_Fin -> ~171 cm exposed, ~216 cm total!
    (3, "D_ShearBlock", 348.00, 0.085, -90, False),
]
ROOT_DEPTH_M = 0.45   # -45 cm solid underground root matching HillsRiverHarvest_20261220
ROOT_FLARE   = 0.07   # +7% gentle outward flare at root base so steep mine slopes never expose bottom gaps


def material_for(key: str):
    material = bpy.data.materials.new("Mat_IronVein_" + key)
    material.use_nodes = True
    nt = material.node_tree
    p = nt.nodes.get("Principled BSDF")

    def sample(suffix, y):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(out / "Textures" / f"T_HillsIronVeinMV_{key}_{suffix}.png"))
        t.image.colorspace_settings.name = "sRGB" if suffix == "BC" else "Non-Color"
        t.image.pack()
        t.location = (-980, y)
        return t.outputs[0]

    nt.links.new(sample("BC", 460), p.inputs["Base Color"])

    orm_sep = nt.nodes.new("ShaderNodeSeparateColor")
    orm_sep.location = (-600, 120)
    nt.links.new(sample("ORM", 120), orm_sep.inputs["Color"])
    nt.links.new(orm_sep.outputs["Green"], p.inputs["Roughness"])
    nt.links.new(orm_sep.outputs["Blue"], p.inputs["Metallic"])

    normal = nt.nodes.new("ShaderNodeNormalMap")
    normal.location = (-260, -280)
    curve = nt.nodes.new("ShaderNodeRGBCurve")
    curve.location = (-620, -280)
    curve.mapping.curves[1].points[0].location = (0, 1)
    curve.mapping.curves[1].points[-1].location = (1, 0)
    curve.mapping.update()
    nt.links.new(sample("N", -240), curve.inputs["Color"])
    nt.links.new(curve.outputs["Color"], normal.inputs["Color"])
    nt.links.new(normal.outputs["Normal"], p.inputs["Normal"])
    return material


def bounds(me):
    return [Vector([fn(v.co[i] for v in me.vertices) for i in range(3)]) for fn in (min, max)]


def collider(name: str, cloud: list[Vector]):
    # Sample support vertices along 104 golden-spiral + cardinal directions -> tight convex hull, no air-wall corners
    normals = [Vector(d) for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
    for i in range(98):
        z = 2.0 * (i + 0.5) / 98.0 - 1.0
        a = 2.39996323 * i
        r = math.sqrt(max(0.0, 1.0 - z * z))
        normals.append(Vector((math.cos(a) * r, math.sin(a) * r, z)))
    coords = {tuple(max(cloud, key=axis.dot)) for axis in normals}
    bm = bmesh.new()
    for co in sorted(coords):
        bm.verts.new(co)
    bmesh.ops.convex_hull(bm, input=bm.verts[:], use_existing_faces=False)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    gallery.objects.link(o)
    return o


def regions(key: str, x: float, y: float, z: float):
    if key == "A_RidgeLode":
        # Left tall crest, central sloped main vein ridge, right stepped ore pocket
        return [x <= 0.42, 0.36 <= x <= 0.72, x >= 0.66]
    if key == "B_BandedSlab":
        # Low wedge prow, central banded body, lower right bluff, upper right bluff
        return [x <= 0.28, 0.24 <= x <= 0.62, x >= 0.58 and z <= 0.54, x >= 0.58 and z >= 0.48]
    if key == "C_SpireVein":
        # Solid base, lower-left rock shoulder, mid spire trunk, beveled upper peak
        return [z <= 0.34, z >= 0.30 and x <= 0.38 and z <= 0.64, z >= 0.30 and z <= 0.72 and x >= 0.32, z >= 0.66]
    # D_ShearBlock: left planar shear wall, central tall ridge, front-right exposed ore cluster
    return [x <= 0.40, 0.35 <= x <= 0.68, x >= 0.62]


def export_slot(i: int, key: str, target_cm: float, embed: float, yaw: float, tall_spire: bool):
    with bpy.data.libraries.load(str(out / f"{key}_UV.blend"), link=False) as (lib, borrow):
        borrow.objects = [f"{key}  |  IronVein 1536"]
    ob = borrow.objects[0]
    if not ob or ob.get("variant") != key:
        raise ValueError(f"Missing or mismatched UV object for {key}")
    gallery.objects.link(ob)
    ob.matrix_world = Matrix.Identity(4)

    name = f"SM_LS_Rock_0{i}A_Iron"
    ob.name = ob.data.name = name
    me = ob.data
    me.materials.clear()
    me.materials.append(material_for(key))

    lo, hi = bounds(me)
    dims = hi - lo
    mid_xy = Vector((0.5 * (lo.x + hi.x), 0.5 * (lo.y + hi.y)))
    heel = dims.z * embed

    if tall_spire:
        denom = max(dims.x, dims.y, (dims.z - heel) * (165.0 / 98.0))
    else:
        denom = max(dims.x, dims.y)
    scale = (target_cm / 100.0) / denom
    rot = Matrix.Rotation(math.radians(yaw), 3, "Z")

    sections = [[] for _ in regions(key, 0.0, 0.0, 0.0)]
    for v in me.vertices:
        pt = v.co.copy()
        nx, ny, nz = [(pt[j] - lo[j]) / max(dims[j], 1e-6) for j in range(3)]
        rel = pt.z - lo.z
        pt.z = rel - heel
        if rel < heel:
            t = 1.0 - rel / max(heel, 1e-6)  # 0 at Z=0 groundline collar, 1 at deepest root bottom
            pt.z -= (ROOT_DEPTH_M / scale - heel) * (t * t)
            # Gentle outward bedrock root flare below groundline (zero visible crease above Z=0!)
            flare = 1.0 + ROOT_FLARE * (t * t)
            pt.x = mid_xy.x + (pt.x - mid_xy.x) * flare
            pt.y = mid_xy.y + (pt.y - mid_xy.y) * flare
        v.co = rot @ (pt * scale)
        for active, cloud in zip(regions(key, nx, ny, nz), sections):
            if active:
                cloud.append(v.co.copy())
    me.update()

    ob["root_depth_cm"] = 45
    ob["collar_fraction"] = embed
    ob["mesh_yaw_deg"] = yaw
    ob["uniform_scale"] = 1.25
    hulls = [collider(f"UCX_{name}_{k:02d}", cloud) for k, cloud in enumerate(sections)]

    bpy.ops.object.select_all(action="DESELECT")
    for piece in (ob, *hulls):
        piece.select_set(True)
    bpy.context.view_layer.objects.active = ob

    fbx = out / "FBX" / f"{name}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx),
        use_selection=True,
        object_types={"MESH"},
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE",
        use_tspace=True,
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="STRIP",
        use_custom_props=False,
    )
    low, high = bounds(me)
    for piece in (ob, *hulls):
        piece.location = ((i - 1.5) * 4.2, 0.0, 0.0)
        if piece != ob:
            piece.hide_render = True
            piece.hide_set(True)

    print(
        f"IRONVEIN_EXPORT {name} ({key}) tris={len(me.polygons)} hulls={len(hulls)} "
        f"size_cm={[round(t*100, 1) for t in (high - low)]} min_z={round(low.z*100, 2)} max_z={round(high.z*100, 2)}",
        flush=True,
    )
    return dict(
        name=name,
        shape=f"0{i}A",
        variant=key,
        mineral="Iron",
        slots=1,
        source_job=ob["job"],
        yaw=yaw,
        tris=len(me.polygons),
        ucx_tris=sum(len(c.data.polygons) for c in hulls),
        hulls=len(hulls),
        size_cm=[round(t * 100.0, 4) for t in (high - low)],
        min_z_cm=round(low.z * 100.0, 4),
        max_z_cm=round(high.z * 100.0, 4),
        collar_fraction=embed,
        uniform_scale=1.25,
        fbx=str(fbx),
    )


variants = [export_slot(*slot) for slot in SLOTS]
(out / "variants.json").write_text(json.dumps(variants, indent=2), encoding="utf-8")
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(out / "IronVein_Harvest.blend"), compress=True)
print("IRONVEIN_EXPORT ALL 4 DONE", flush=True)
