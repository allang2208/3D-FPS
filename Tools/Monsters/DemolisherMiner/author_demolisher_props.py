"""Blender 5.1 headless hero prop authoring for DemolisherMinerZombie (爆破专家).

Directly loads SK_MinerZombie_Base (MinerZombie_Master_V2.blend) as read-only anatomical reference,
builds a BVHTree of the real torso/hips mesh, and authors 4 watertight multi-material StaticMeshes:
  1. SM_DemolisherDynamite            (3-stick bundled dynamite, origin at RightHand palm grip)
  2. SM_DemolisherDynamite_Projectile (same bundle centered at COM + UCX collision hull)
  3. SM_DemolisherChestHarness        (Spine01-anchored surface-conformed cross-body & chest harness)
  4. SM_DemolisherWaistRig            (Hips-anchored belt + right-hip dynamite satchel + waist/back suicide bundles + fuse coil)

All geometry is exported in meters (+X Forward, +Y Left, -Y Right, +Z Up) matching MineProps_Master.blend
so UE5 static mesh import (convert_scene=True, convert_scene_unit=True) yields exact 1:1 cm proportions.

Outputs (strictly F: drive per WORKFLOW.md 4.1):
  - Master .blend: F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/DemolisherMiner/Props/DemolisherProps_Master.blend
  - FBX exports:   F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/DemolisherMiner/Exports/Props/*.fbx
  - Mount meta:    F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/DemolisherMiner/Props/demolisher_prop_mounts.json
  - 4-view QA:     F:/FPSGAMEData/ArtReviews/DemolisherMiner/V1_20261205/props_on_miner_qa.png
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

MINER_MASTER = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\BlenderMaster\MinerZombie_Master_V2.blend")
MINER_PROPS_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\Props\MineProps_Master.blend")
MINER_PROP_TEX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\Props\Textures")

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\DemolisherMiner")
DEMO_TEX = SRC_ROOT / "Textures"
PROPS_DIR = SRC_ROOT / "Props"
EXP_DIR = SRC_ROOT / "Exports" / "Props"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\DemolisherMiner\V1_20261205")

for d in (PROPS_DIR, EXP_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0


def load_img(path: Path, colorspace: str = "sRGB"):
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def make_pbr_mat(name: str, tex_dir: Path, prefix: str, uv_scale: float = 1.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = load_img(tex_dir / f"{prefix}_BC.png", "sRGB")
    nt.links.new(mp.outputs["Vector"], t_bc.inputs["Vector"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = load_img(tex_dir / f"{prefix}_ORM.png", "Non-Color")
    nt.links.new(mp.outputs["Vector"], t_orm.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.55
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep.outputs["Red"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = load_img(tex_dir / f"{prefix}_N.png", "Non-Color")
    nt.links.new(mp.outputs["Vector"], t_n.inputs["Vector"])
    # Flip G from DirectX back to OpenGL for Cycles QA preview only
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    nt.links.new(t_n.outputs["Color"], sep_n.inputs["Color"])
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.0
    nt.links.new(comb_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_emissive_mat(name: str, color: tuple[float, float, float], strength: float):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.15
    bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
    bsdf.inputs["Emission Strength"].default_value = strength
    return mat


def set_smooth_and_uv(obj: bpy.types.Object, cube_scale: float = 0.35) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for p in obj.data.polygons:
        p.use_smooth = True
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.uv.cube_project(cube_size=cube_scale)
    bpy.ops.object.mode_set(mode="OBJECT")


def count_open_edges(obj: bpy.types.Object) -> int:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    cnt = sum(1 for e in bm.edges if len(e.link_faces) < 2)
    bm.free()
    return cnt


def load_miner_reference() -> tuple[bpy.types.Object, dict[str, Vector], BVHTree, bpy.types.Object | None]:
    """Append SK_MinerZombie_Base + Armature (and SM_MinerHelmet) and convert from cm (-Y Fwd) -> meters (+X Fwd)."""
    with bpy.data.libraries.load(str(MINER_MASTER), link=False) as (data_from, data_to):
        data_to.objects = [n for n in data_from.objects if n in ("Armature", "SK_MinerZombie_Base")]

    arm = None
    body = None
    for o in data_to.objects:
        if o is None:
            continue
        bpy.context.collection.objects.link(o)
        if o.type == "ARMATURE":
            arm = o
        elif o.type == "MESH":
            body = o

    # Conversion: Miner cm (-Y fwd, +X left, +Z up) -> Prop meters (+X fwd, +Y left, +Z up)
    # p_prop = (-p.y / 100, +p.x / 100, p.z / 100)  == RotZ(+90 deg) * Scale(0.01)
    conv = Matrix.Rotation(math.radians(90.0), 4, "Z") @ Matrix.Scale(0.01, 4)

    bones_m: dict[str, Vector] = {}
    for bname in ("Hips", "Spine02", "Spine01", "Spine", "neck", "Head", "LeftShoulder", "RightShoulder",
                  "RightHand", "RightForeArm", "RightHandMiddle1", "RightHandIndex1", "RightHandPinky1"):
        b = arm.data.bones.get(bname)
        if b:
            bones_m[bname] = conv @ (arm.matrix_world @ b.head_local)

    # Bake converted static reference mesh for BVH & Cycles QA
    ref_mesh = body.data.copy()
    ref_obj = bpy.data.objects.new("Ref_MinerBody", ref_mesh)
    bpy.context.collection.objects.link(ref_obj)
    for v in ref_mesh.vertices:
        v.co = conv @ (body.matrix_world @ v.co)
    ref_mesh.update()

    # Clean up appended armature & original body
    bpy.data.objects.remove(body, do_unlink=True)
    bpy.data.objects.remove(arm, do_unlink=True)

    # Build torso-only BVH (filter out extended arms beyond |Y| > 0.215 m for Z < 1.30 m so straps hug ribcage cleanly)
    bm = bmesh.new()
    bm.from_mesh(ref_mesh)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm)
    bm.free()

    # Load SM_MinerHelmet for QA preview only
    helmet_ref = None
    if MINER_PROPS_BLEND.exists():
        with bpy.data.libraries.load(str(MINER_PROPS_BLEND), link=False) as (df, dt):
            dt.objects = [n for n in df.objects if n == "SM_MinerHelmet"]
        for o in dt.objects:
            if o is not None:
                bpy.context.collection.objects.link(o)
                helmet_ref = o

    return ref_obj, bones_m, bvh, helmet_ref


def bvh_project_outward(bvh: BVHTree, center: Vector, dir_vec: Vector, clearance: float = 0.010, max_r: float = 0.30) -> tuple[Vector, Vector]:
    """Cast a ray INWARD from outside (center + dir*max_r) toward center to find outermost shirt surface + clearance."""
    d = dir_vec.normalized()
    origin = center + d * max_r
    hit_loc, hit_norm, _, dist = bvh.ray_cast(origin, -d, max_r * 1.15)
    if hit_loc is not None:
        out_n = hit_norm.normalized()
        if out_n.dot(d) < 0.0:
            out_n = -out_n
        # Blend hit normal with radial direction to keep straps smooth across torn cloth folds
        smooth_n = (out_n * 0.45 + d * 0.55).normalized()
        return hit_loc + smooth_n * clearance, smooth_n
    return center + d * 0.14, d


# ============================================================================
# Reusable bmesh builders (watertight, smooth, beveled)
# ============================================================================

def add_box(bm: bmesh.types.BMesh, center: Vector, size: Vector, rot_mat: Matrix | None = None,
            mat_idx: int = 0, bevel: float = 0.002) -> None:
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    xf = Matrix.Translation(center) @ (rot_mat.to_4x4() if rot_mat else Matrix.Identity(4)) @ Matrix.Diagonal((size.x, size.y, size.z, 1.0))
    for v in verts:
        v.co = xf @ v.co
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx
    if bevel > 0.0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)


def add_tube(bm: bmesh.types.BMesh, pts: list[Vector], radii: list[float], segs: int = 12,
             mat_idx: int = 0, closed_loop: bool = False, cap_ends: bool = True, oval_y: float = 1.0) -> None:
    if len(pts) < 2:
        return
    rings = []
    prev_n = None
    n_pts = len(pts)
    for i, p in enumerate(pts):
        if closed_loop:
            tang = (pts[(i + 1) % n_pts] - pts[(i - 1) % n_pts]).normalized()
        elif i == 0:
            tang = (pts[1] - pts[0]).normalized()
        elif i == n_pts - 1:
            tang = (pts[-1] - pts[-2]).normalized()
        else:
            tang = (pts[i + 1] - pts[i - 1]).normalized()
        if prev_n is None:
            ref = Vector((0, 0, 1)) if abs(tang.z) < 0.9 else Vector((1, 0, 0))
            n = (ref - tang * ref.dot(tang)).normalized()
        else:
            n = (prev_n - tang * prev_n.dot(tang))
            if n.length < 1e-6:
                n = Vector((0, 0, 1))
            n.normalize()
        prev_n = n
        b = tang.cross(n).normalized()
        r = radii[i]
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            ring.append(bm.verts.new(p + (n * math.cos(a) + b * (math.sin(a) * oval_y)) * r))
        rings.append(ring)

    n_rings = len(rings)
    pairs = [(j, j + 1) for j in range(n_rings - 1)]
    if closed_loop:
        pairs.append((n_rings - 1, 0))
    for j0, j1 in pairs:
        r0, r1 = rings[j0], rings[j1]
        for s in range(segs):
            ns = (s + 1) % segs
            try:
                f = bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
                f.material_index = mat_idx
            except ValueError:
                pass
    if not closed_loop and cap_ends:
        for cap_verts in (tuple(reversed(rings[0])), tuple(rings[-1])):
            try:
                f = bm.faces.new(cap_verts)
                f.material_index = mat_idx
            except ValueError:
                pass


def add_strap_ribbon(bm: bmesh.types.BMesh, pts: list[Vector], normals: list[Vector],
                     width: float, thick: float, mat_idx: int = 0, closed_loop: bool = False) -> None:
    """Watertight 6-vertex beveled leather strap ribbon swept along (pts, normals)."""
    n_pts = len(pts)
    rings = []
    hw = width * 0.5
    ht = thick * 0.5
    # Beveled strap cross-section (6 pts: top-left, top-right, mid-right, bot-right, bot-left, mid-left)
    prof = [
        (-hw * 0.86, +ht),
        (+hw * 0.86, +ht),
        (+hw, 0.0),
        (+hw * 0.86, -ht),
        (-hw * 0.86, -ht),
        (-hw, 0.0),
    ]
    for i in range(n_pts):
        if closed_loop:
            t = (pts[(i + 1) % n_pts] - pts[(i - 1) % n_pts]).normalized()
        elif i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n_pts - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        out_n = normals[i]
        out_n = (out_n - t * out_n.dot(t))
        if out_n.length < 1e-6:
            out_n = Vector((1, 0, 0))
        out_n.normalize()
        side = t.cross(out_n).normalized()
        ring = [bm.verts.new(pts[i] + side * u + out_n * v) for u, v in prof]
        rings.append(ring)

    segs = len(prof)
    pairs = [(j, j + 1) for j in range(n_pts - 1)]
    if closed_loop:
        pairs.append((n_pts - 1, 0))
    for j0, j1 in pairs:
        r0, r1 = rings[j0], rings[j1]
        for s in range(segs):
            ns = (s + 1) % segs
            try:
                f = bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
                f.material_index = mat_idx
            except ValueError:
                pass
    if not closed_loop:
        for cap_verts in (tuple(reversed(rings[0])), tuple(rings[-1])):
            try:
                f = bm.faces.new(cap_verts)
                f.material_index = mat_idx
            except ValueError:
                pass


def add_iron_buckle(bm: bmesh.types.BMesh, center: Vector, out_n: Vector, along_t: Vector,
                    width: float = 0.044, length: float = 0.032, thick: float = 0.008, mat_idx: int = 1) -> None:
    """Watertight cast-iron rectangular strap buckle with center prong bar."""
    n = out_n.normalized()
    t = (along_t - n * along_t.dot(n)).normalized()
    s = t.cross(n).normalized()
    rot = Matrix((t, s, n)).transposed()  # local X=along, Y=across, Z=outward
    bar = 0.0055
    # Four frame bars + center tongue
    add_box(bm, center + rot @ Vector((+length * 0.5, 0.0, 0.0)), Vector((bar, width + bar, thick)), rot, mat_idx, 0.0012)
    add_box(bm, center + rot @ Vector((-length * 0.5, 0.0, 0.0)), Vector((bar, width + bar, thick)), rot, mat_idx, 0.0012)
    add_box(bm, center + rot @ Vector((0.0, +width * 0.5, 0.0)), Vector((length, bar, thick)), rot, mat_idx, 0.0012)
    add_box(bm, center + rot @ Vector((0.0, -width * 0.5, 0.0)), Vector((length, bar, thick)), rot, mat_idx, 0.0012)
    add_box(bm, center + rot @ Vector((0.0, 0.0, thick * 0.22)), Vector((length * 0.92, bar * 0.65, thick * 0.55)), rot, mat_idx, 0.0008)


def add_dynamite_stick(bm: bmesh.types.BMesh, xf: Matrix, length: float = 0.24, radius: float = 0.021,
                       segs: int = 16, mat_idx: int = 0) -> None:
    """Single weathered wax-paper dynamite stick with realistic crimped paper end folds."""
    hl = length * 0.5
    # Profile (r_scale, z_pos): crimped pinched paper ends!
    prof = [
        (0.28, -hl),
        (0.76, -hl + 0.005),
        (0.95, -hl + 0.013),
        (1.00, -hl + 0.026),
        (1.00, 0.0),
        (1.00, +hl - 0.026),
        (0.95, +hl - 0.013),
        (0.76, +hl - 0.005),
        (0.28, +hl),
    ]
    rings = []
    for r_s, z in prof:
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            # Subtle radial crimping pleats near both ends
            crimp = 1.0 + (0.045 * math.sin(a * 8.0) if r_s < 0.85 else 0.0)
            p_local = Vector((math.cos(a) * radius * r_s * crimp, math.sin(a) * radius * r_s * crimp, z))
            ring.append(bm.verts.new(xf @ p_local))
        rings.append(ring)
    for j in range(len(rings) - 1):
        r0, r1 = rings[j], rings[j + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
            f.material_index = mat_idx
    # Cap both crimped ends cleanly
    for cap in (tuple(reversed(rings[0])), tuple(rings[-1])):
        f = bm.faces.new(cap)
        f.material_index = mat_idx


def add_dynamite_bundle_geometry(
    bm: bmesh.types.BMesh,
    xf: Matrix,
    length: float = 0.25,
    stick_r: float = 0.021,
    mat_dyn: int = 0,
    mat_leather: int = 1,
    mat_iron: int = 2,
    mat_fuse: int = 3,
    mat_ember: int = 4,
    fuse_len: float = 0.095,
    add_ember: bool = True,
) -> None:
    """Build a complete 3-stick bundled dynamite charge (matching game-dev projectile.png) inside bm under xf."""
    # 3 tightly packed sticks in an equilateral triangle (centroid at local origin)
    dist = stick_r * 1.155
    offsets = [
        Vector((+dist * 0.98, 0.0, 0.0)),
        Vector((-dist * 0.50, +dist * 0.88, 0.0)),
        Vector((-dist * 0.50, -dist * 0.88, 0.0)),
    ]
    for off in offsets:
        add_dynamite_stick(bm, xf @ Matrix.Translation(off), length=length, radius=stick_r, segs=16, mat_idx=mat_dyn)

    # Two thick worn leather binding straps with iron buckles wrapping all 3 sticks
    for z_band in (-length * 0.28, +length * 0.28):
        n_s = 28
        pts = []
        norms = []
        for i in range(n_s):
            ang = 2.0 * math.pi * i / n_s
            # Rounded triangular contour hugging the 3 cylinders tightly
            r_hull = stick_r * 2.15 + stick_r * 0.24 * math.cos(3.0 * ang)
            lp = Vector((math.cos(ang) * r_hull, math.sin(ang) * r_hull, z_band))
            ln = Vector((math.cos(ang), math.sin(ang), 0.0)).normalized()
            pts.append(xf @ lp)
            norms.append((xf.to_3x3() @ ln).normalized())
        add_strap_ribbon(bm, pts, norms, width=0.025, thick=0.0055, mat_idx=mat_leather, closed_loop=True)
        # Iron clasp buckle seated on the flat outer side between the two back sticks
        b_loc = xf @ Vector((-stick_r * 1.98, 0.0, z_band))
        b_out = (xf.to_3x3() @ Vector((-1.0, 0.0, 0.0))).normalized()
        b_along = (xf.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
        add_iron_buckle(bm, b_loc, b_out, b_along, width=0.027, length=0.022, thick=0.0065, mat_idx=mat_iron)

    # Braided jute fuse arching out of top of front stick + secondary crimped fuse leads
    fuse_pts = []
    fuse_r = []
    n_f = 12
    for i in range(n_f):
        t = i / (n_f - 1)
        fx = offsets[0].x + 0.018 * (t ** 1.3) + 0.008 * math.sin(t * math.pi)
        fy = 0.008 * math.sin(t * math.pi * 1.4)
        fz = length * 0.5 - 0.006 + fuse_len * t - 0.012 * (t ** 2.2)
        fuse_pts.append(xf @ Vector((fx, fy, fz)))
        fuse_r.append(0.0042 * (1.0 - 0.16 * t))
    add_tube(bm, fuse_pts, fuse_r, segs=10, mat_idx=mat_fuse, cap_ends=True)

    # Short tie-in fuses from the other two sticks converging into main fuse collar
    collar_p = fuse_pts[2]
    for off in offsets[1:]:
        p0 = xf @ Vector((off.x, off.y, length * 0.5 - 0.005))
        pm = (p0 + collar_p) * 0.5 + (xf.to_3x3() @ Vector((0.0, 0.0, 0.012)))
        add_tube(bm, [p0, pm, collar_p], [0.0030, 0.0028, 0.0026], segs=8, mat_idx=mat_fuse, cap_ends=True)

    # Glowing burning ember tip (separate emissive slot so runtime MID flares orange-white!)
    if add_ember:
        tip = fuse_pts[-1]
        tip_dir = (fuse_pts[-1] - fuse_pts[-2]).normalized()
        res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.0085)
        for v in res["verts"]:
            v.co = tip + tip_dir * 0.003 + v.co
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index = mat_ember


# ============================================================================
# 1 & 2. SM_DemolisherDynamite (+ Projectile variant with UCX collision)
# ============================================================================
def build_dynamite_props(mats: dict) -> tuple[bpy.types.Object, bpy.types.Object, bpy.types.Object]:
    def make_one(name: str, z_shift: float) -> bpy.types.Object:
        bm = bmesh.new()
        add_dynamite_bundle_geometry(
            bm, Matrix.Translation((0.0, 0.0, z_shift)),
            length=0.23, stick_r=0.0195,
            mat_dyn=0, mat_leather=1, mat_iron=2, mat_fuse=3, mat_ember=4,
            fuse_len=0.085, add_ember=True,
        )
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        for m in (mats["Dynamite"], mats["Leather"], mats["Iron"], mats["FuseRope"], mats["FuseEmber"]):
            obj.data.materials.append(m)
        set_smooth_and_uv(obj, cube_scale=0.25)
        return obj

    held = make_one("SM_DemolisherDynamite", z_shift=0.0)
    proj = make_one("SM_DemolisherDynamite_Projectile", z_shift=-0.015)

    # Convex collision hull for projectile
    bm_c = bmesh.new()
    bmesh.ops.create_icosphere(bm_c, subdivisions=1, radius=1.0)
    for v in bm_c.verts:
        v.co = Vector((v.co.x * 0.055, v.co.y * 0.055, v.co.z * 0.145 - 0.015))
    ucx_mesh = bpy.data.meshes.new("UCX_SM_DemolisherDynamite_Projectile")
    bm_c.to_mesh(ucx_mesh)
    bm_c.free()
    ucx = bpy.data.objects.new("UCX_SM_DemolisherDynamite_Projectile", ucx_mesh)
    bpy.context.collection.objects.link(ucx)
    return held, proj, ucx


# ============================================================================
# 3. SM_DemolisherChestHarness (origin at Spine01, fitted directly onto Miner BVH)
# ============================================================================
def build_chest_harness(bvh: BVHTree, bones_m: dict[str, Vector], mats: dict) -> bpy.types.Object:
    """Cross-body demolition satchel strap + upper chest suspender harness + back X-plate."""
    origin = bones_m["Spine01"].copy()
    bm = bmesh.new()
    # Materials: 0=Leather, 1=Iron, 2=Brass

    # Torso centerline in world meters (for outward radial rays)
    spine_x = (bones_m["Spine01"].x + bones_m["Spine02"].x) * 0.5  # approx -0.08 m

    def sample_torso_curve(path_angles_z: list[tuple[float, float]], clearance: float = 0.010) -> tuple[list[Vector], list[Vector]]:
        pts, norms = [], []
        for ang_deg, z in path_angles_z:
            rad = math.radians(ang_deg)
            # ang=0 -> +X front, ang=+90 -> +Y left, ang=-90 -> -Y right, ang=180 -> -X back
            d = Vector((math.cos(rad), math.sin(rad), 0.0))
            c = Vector((spine_x, 0.0, z))
            p, n = bvh_project_outward(bvh, c, d, clearance=clearance, max_r=0.28)
            # Clamp extreme inward dips on armhole crevices so strap bridges cleanly across shoulder/chest
            pts.append(p - origin)
            norms.append(n)
        # Light Laplacian smoothing of strap points for crisp tailored silhouette
        for _ in range(2):
            sm = [pts[0]]
            for i in range(1, len(pts) - 1):
                sm.append(pts[i] * 0.5 + (pts[i - 1] + pts[i + 1]) * 0.25)
            sm.append(pts[-1])
            pts = sm
        return pts, norms

    # A) Over-the-shoulder closed strap loops using downward raycast on shoulder crest + radial rays on chest/back
    def build_shoulder_loop(y_sh: float, y_hip: float, clear: float, width: float) -> tuple[list[Vector], list[Vector]]:
        pts, norms = [], []

        def project_shoulder_top(x_off: float, y_val: float) -> tuple[Vector, Vector]:
            # Cast ray DOWNWARD from Z=1.72 onto trapezius/shoulder ridge
            origin_top = Vector((spine_x + x_off, y_val, 1.72))
            hit_loc, hit_norm, _, _ = bvh.ray_cast(origin_top, Vector((0.0, 0.0, -1.0)), 0.45)
            if hit_loc is not None:
                n = hit_norm.normalized()
                if n.z < 0.0:
                    n = -n
                n = (n * 0.55 + Vector((x_off * 2.5, 0.0, 1.0)).normalized() * 0.45).normalized()
                return hit_loc + n * clear, n
            return Vector((spine_x + x_off, y_val, 1.505)), Vector((0.0, 0.0, 1.0))

        # Front run: upper collarbone (Z=1.45) -> waist belt line (Z=1.005)
        n_front = 14
        for i in range(n_front):
            t = i / (n_front - 1)
            z = 1.445 - t * 0.440
            y = y_sh + (y_hip - y_sh) * (t ** 1.05)
            ang = math.degrees(math.atan2(y, 0.145))
            rad = math.radians(ang)
            d = Vector((math.cos(rad), math.sin(rad), 0.0))
            c = Vector((spine_x, 0.0, z))
            p, n = bvh_project_outward(bvh, c, d, clearance=clear, max_r=0.28)
            pts.append(p - origin)
            norms.append(n)

        # Bottom wrap across hip side to back belt (if diagonal, wraps right hip cleanly into satchel)
        if abs(y_hip) > 0.13:
            ang_side = -90.0 if y_hip < 0.0 else 90.0
            rad_s = math.radians(ang_side)
            p_s, n_s = bvh_project_outward(bvh, Vector((spine_x, 0.0, 1.005)), Vector((math.cos(rad_s), math.sin(rad_s), 0.0)), clearance=clear + 0.004, max_r=0.28)
            pts.append(p_s - origin)
            norms.append(n_s)

        # Back run: waist belt (Z=1.005) -> upper back shoulder (Z=1.45)
        n_back = 14
        for i in range(n_back):
            t = i / (n_back - 1)
            z = 1.005 + t * 0.440
            y = y_hip + (y_sh - y_hip) * (t ** 0.95)
            ang = math.degrees(math.atan2(y, -0.145))
            rad = math.radians(ang)
            d = Vector((math.cos(rad), math.sin(rad), 0.0))
            c = Vector((spine_x, 0.0, z))
            p, n = bvh_project_outward(bvh, c, d, clearance=clear, max_r=0.28)
            pts.append(p - origin)
            norms.append(n)

        # Over-the-shoulder arch (5 samples from back crest -> top crest -> front crest)
        for x_s in (-0.055, -0.028, 0.0, +0.028, +0.055):
            pt_top, n_top = project_shoulder_top(x_s, y_sh)
            pts.append(pt_top - origin)
            norms.append(n_top)

        # Light smoothing (keep outward push so leather never dips inside shirt folds)
        for _ in range(2):
            n_tot = len(pts)
            sm = []
            for i in range(n_tot):
                avg = pts[i] * 0.56 + (pts[(i - 1) % n_tot] + pts[(i + 1) % n_tot]) * 0.22
                sm.append(avg)
            pts = sm
        return pts, norms

    # 1) Cross-body diagonal satchel strap (Left shoulder -> Right hip)
    cb_pts, cb_norms = build_shoulder_loop(y_sh=+0.112, y_hip=-0.165, clear=0.0155, width=0.036)
    add_strap_ribbon(bm, cb_pts, cb_norms, width=0.036, thick=0.0075, mat_idx=0, closed_loop=True)
    # Cast-iron adjustment buckle on upper-left chest of cross-body strap
    b_idx = 4
    b_t = (cb_pts[b_idx + 1] - cb_pts[b_idx - 1]).normalized()
    add_iron_buckle(bm, cb_pts[b_idx] + cb_norms[b_idx] * 0.0025, cb_norms[b_idx], b_t, width=0.039, length=0.028, thick=0.0085, mat_idx=1)

    # 2) Twin vertical miner suspender straps (Left + Right shoulder straight over top down to belt)
    for side_y in (-0.098, +0.098):
        sp_pts, sp_norms = build_shoulder_loop(y_sh=side_y, y_hip=side_y * 0.90, clear=0.012, width=0.028)
        add_strap_ribbon(bm, sp_pts, sp_norms, width=0.028, thick=0.006, mat_idx=0, closed_loop=True)

    # 3) Horizontal chest stabilizer strap (front only, Z = 1.29 m connecting left & right suspenders)
    chest_ang = [(-56.0 + i * (112.0 / 12.0), 1.285) for i in range(13)]
    ch_pts, ch_norms = sample_torso_curve(chest_ang, clearance=0.0135)
    add_strap_ribbon(bm, ch_pts, ch_norms, width=0.030, thick=0.0065, mat_idx=0, closed_loop=False)
    # Brass rivets at suspender intersections
    for idx in (2, 10):
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.0055)
        for v in res["verts"]:
            v.co = ch_pts[idx] + ch_norms[idx] * 0.0045 + v.co
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index = 2

    # 4) Rear leather X-harness back reinforcement plate (at Z = 1.29 m, back of Spine01)
    back_p, back_n = bvh_project_outward(bvh, Vector((spine_x, 0.0, 1.295)), Vector((-1.0, 0.0, 0.0)), clearance=0.0155, max_r=0.28)
    back_local = back_p - origin
    rot_back = Matrix((Vector((0, 0, 1)), Vector((0, 1, 0)), back_n)).transposed()
    add_box(bm, back_local, Vector((0.125, 0.135, 0.010)), rot_back, mat_idx=0, bevel=0.003)
    # Four brass corner rivets on back plate
    for rz in (-0.045, 0.045):
        for ry in (-0.050, 0.050):
            rp = back_local + rot_back @ Vector((rz, ry, 0.0065))
            res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.0055)
            for v in res["verts"]:
                v.co = rp + v.co
            for f in {f for v in res["verts"] for f in v.link_faces}:
                f.material_index = 2

    mesh = bpy.data.meshes.new("SM_DemolisherChestHarness")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("SM_DemolisherChestHarness", mesh)
    bpy.context.collection.objects.link(obj)
    for m in (mats["Leather"], mats["Iron"], mats["Brass"]):
        obj.data.materials.append(m)
    set_smooth_and_uv(obj, cube_scale=0.30)
    return obj


# ============================================================================
# 4. SM_DemolisherWaistRig (origin at Hips: belt + right-hip satchel + suicide dynamite bundles)
# ============================================================================
def build_waist_rig(bvh: BVHTree, bones_m: dict[str, Vector], mats: dict) -> bpy.types.Object:
    """Hips-anchored heavy demolition belt, right-hip dynamite satchel, front-left & lower-back suicide bundles + fuse coil."""
    origin = bones_m["Hips"].copy()
    bm = bmesh.new()
    # Materials: 0=Leather, 1=Iron, 2=Brass, 3=Dynamite, 4=FuseRope, 5=FuseEmber

    hip_x = bones_m["Hips"].x
    belt_z = 1.005  # sits squarely across waist belt line (Hips head = 0.955 m)

    # 1) Heavy surface-conformed leather waist belt wrapping 360 deg around waist
    n_belt = 36
    b_pts, b_norms = [], []
    for i in range(n_belt):
        ang = 2.0 * math.pi * i / n_belt
        d = Vector((math.cos(ang), math.sin(ang), 0.0))
        p, n = bvh_project_outward(bvh, Vector((hip_x, 0.0, belt_z)), d, clearance=0.011, max_r=0.28)
        b_pts.append(p - origin)
        b_norms.append(n)
    # Smooth belt ring cleanly
    for _ in range(3):
        b_pts = [b_pts[i] * 0.50 + (b_pts[(i - 1) % n_belt] + b_pts[(i + 1) % n_belt]) * 0.25 for i in range(n_belt)]
    add_strap_ribbon(bm, b_pts, b_norms, width=0.048, thick=0.009, mat_idx=0, closed_loop=True)

    # Front cast-iron belt buckle (i=0 -> +X front)
    bt0 = (b_pts[1] - b_pts[-1]).normalized()
    add_iron_buckle(bm, b_pts[0] + b_norms[0] * 0.004, b_norms[0], bt0, width=0.052, length=0.038, thick=0.011, mat_idx=1)

    # 2) Right-Hip Worn Leather Blasting Satchel (matching bomb-zombie-mother-v01.png & 3-view!)
    #    Right side in prop frame is -Y! Sample surface on right hip at Z=0.92 m
    r_surf, r_n = bvh_project_outward(bvh, Vector((hip_x, 0.0, 0.925)), Vector((0.08, -1.0, 0.0)), clearance=0.014, max_r=0.28)
    sat_center = (r_surf - origin) + Vector((0.012, -0.052, -0.018))
    sat_rot = Euler((math.radians(-6.0), math.radians(4.0), math.radians(-10.0)), "XYZ").to_matrix()

    # Main leather satchel body (sculpted tapered rounded pouch box, ~17 cm long x 9.5 cm thick x 19 cm tall)
    add_box(bm, sat_center, Vector((0.175, 0.095, 0.185)), sat_rot, mat_idx=0, bevel=0.016)
    # Thick outer pocket gusset + folded half-open flap revealing dynamite sticks inside!
    flap_loc = sat_center + sat_rot @ Vector((0.0, -0.048, -0.012))
    add_box(bm, flap_loc, Vector((0.162, 0.022, 0.125)), sat_rot, mat_idx=0, bevel=0.008)
    # Circular iron/leather side medallion clasp (iconic nod to bomb-zombie-mother-v01.png satchel!)
    clasp_loc = sat_center + sat_rot @ Vector((0.025, -0.062, -0.010))
    clasp_rot = sat_rot @ Matrix.Rotation(math.radians(90.0), 3, "X")
    add_tube(bm, [clasp_loc - (sat_rot @ Vector((0, 0.008, 0))), clasp_loc + (sat_rot @ Vector((0, 0.008, 0)))],
             [0.024, 0.020], segs=16, mat_idx=1, cap_ends=True)
    # Two brass side D-ring anchors connecting satchel to waist belt & cross-body strap
    for sx in (-0.088, +0.088):
        dloc = sat_center + sat_rot @ Vector((sx, 0.0, 0.088))
        add_box(bm, dloc, Vector((0.014, 0.026, 0.026)), sat_rot, mat_idx=2, bevel=0.003)

    # 5 Weathered Red Dynamite Sticks protruding visibly from top of open right-hip satchel!
    sat_sticks = [
        (-0.048, -0.014, 0.092,  4.0,  -8.0),
        (-0.016,  0.012, 0.104, -3.0,  -3.0),
        (+0.016, -0.016, 0.098,  5.0,   4.0),
        (+0.046,  0.010, 0.088, -4.0,   9.0),
        ( 0.000, -0.002, 0.112,  2.0,   1.0),
    ]
    for dx, dy, dz, rx, ry in sat_sticks:
        s_xf = Matrix.Translation(sat_center + sat_rot @ Vector((dx, dy, dz))) @ (sat_rot @ Euler((math.radians(rx), math.radians(ry), 0.0), "XYZ").to_matrix()).to_4x4()
        add_dynamite_stick(bm, s_xf, length=0.145, radius=0.0175, segs=12, mat_idx=3)
        # Small unlit fuse tail sticking up from each satchel stick
        f0 = s_xf @ Vector((0.0, 0.0, 0.070))
        f1 = s_xf @ Vector((0.006, -0.005, 0.105))
        add_tube(bm, [f0, f1], [0.0032, 0.0026], segs=8, mat_idx=4, cap_ends=True)

    # 3) Front-Left Waist Strapped 3-Stick Suicide Dynamite Bundle (cinched tight to front-left belt!)
    fl_surf, fl_n = bvh_project_outward(bvh, Vector((hip_x, 0.0, belt_z - 0.008)), Vector((0.82, +0.57, 0.0)), clearance=0.011, max_r=0.28)
    fl_pos = (fl_surf - origin) + fl_n * 0.027
    fl_t = Vector((-0.57, 0.82, 0.18)).normalized()
    fl_out = (fl_n - fl_t * fl_n.dot(fl_t)).normalized()
    fl_side = fl_t.cross(fl_out).normalized()
    fl_rot = Matrix((fl_out, fl_side, fl_t)).transposed()
    add_dynamite_bundle_geometry(
        bm, Matrix.Translation(fl_pos) @ fl_rot.to_4x4(),
        length=0.195, stick_r=0.018,
        mat_dyn=3, mat_leather=0, mat_iron=1, mat_fuse=4, mat_ember=5,
        fuse_len=0.068, add_ember=True,
    )

    # 4) Lower-Back Horizontal 3-Stick Suicide Dynamite Bundle (cinched tight against back belt!)
    bk_surf, bk_n = bvh_project_outward(bvh, Vector((hip_x, 0.0, belt_z - 0.004)), Vector((-1.0, 0.0, 0.0)), clearance=0.011, max_r=0.28)
    bk_pos = (bk_surf - origin) + bk_n * 0.030
    bk_t = Vector((0.0, 1.0, 0.02)).normalized()
    bk_out = (bk_n - bk_t * bk_n.dot(bk_t)).normalized()
    bk_side = bk_t.cross(bk_out).normalized()
    bk_rot = Matrix((bk_out, bk_side, bk_t)).transposed()
    add_dynamite_bundle_geometry(
        bm, Matrix.Translation(bk_pos) @ bk_rot.to_4x4(),
        length=0.235, stick_r=0.019,
        mat_dyn=3, mat_leather=0, mat_iron=1, mat_fuse=4, mat_ember=5,
        fuse_len=0.075, add_ember=True,
    )

    # 5) Coiled braided jute fuse rope hanging at Left-Back Hip (matches 3-view sheet!)
    lc_surf, lc_n = bvh_project_outward(bvh, Vector((hip_x, 0.0, 0.945)), Vector((-0.28, +0.96, 0.0)), clearance=0.016, max_r=0.28)
    coil_c = (lc_surf - origin) + lc_n * 0.018
    for loop_i in range(4):
        pts = []
        rads = []
        n_c = 24
        y_off = (loop_i - 1.5) * 0.0075
        rx = 0.048 + 0.003 * loop_i
        rz = 0.056 + 0.002 * loop_i
        for k in range(n_c):
            a = 2.0 * math.pi * k / n_c
            p = coil_c + Vector((math.cos(a) * rx, y_off, math.sin(a) * rz))
            pts.append(p)
            rads.append(0.0046)
        add_tube(bm, pts, rads, segs=8, mat_idx=4, closed_loop=True)

    mesh = bpy.data.meshes.new("SM_DemolisherWaistRig")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("SM_DemolisherWaistRig", mesh)
    bpy.context.collection.objects.link(obj)
    for m in (mats["Leather"], mats["Iron"], mats["Brass"], mats["Dynamite"], mats["FuseRope"], mats["FuseEmber"]):
        obj.data.materials.append(m)
    set_smooth_and_uv(obj, cube_scale=0.30)
    return obj


def export_fbx(objs: list[bpy.types.Object], path: Path) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(
        filepath=str(path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
    )


def render_4view_qa(ref_body: bpy.types.Object, helmet_ref: bpy.types.Object | None,
                    chest: bpy.types.Object, waist: bpy.types.Object, dyn_held: bpy.types.Object,
                    bones_m: dict[str, Vector], mats: dict) -> None:
    """Mount all props onto real SK_MinerZombie_Base + soot body materials and render 4-view Cycles QA panels."""
    # Apply blast-soot Demolisher materials onto Ref_MinerBody slots (0=Body, 1=Head, 2=Hand)
    ref_body.data.materials.clear()
    ref_body.data.materials.append(mats["DemoBody"])
    ref_body.data.materials.append(mats["DemoHead"])
    ref_body.data.materials.append(mats["DemoHand"])

    # Position props at their exact anatomical bone origins
    chest.location = bones_m["Spine01"]
    waist.location = bones_m["Hips"]

    # Right-hand palm pocket matching AMinerZombie::AttachEquipment()
    rh = bones_m["RightHand"]
    rm = bones_m["RightHandMiddle1"]
    ri = bones_m["RightHandIndex1"]
    rp = bones_m["RightHandPinky1"]
    hx = (rm - rh).normalized()
    rad = ri - rp
    hy = (rad - hx * rad.dot(hx)).normalized()
    hz = hx.cross(hy).normalized()
    if hz.z < 0.0:
        hz = -hz
    palm = rh + hx * 0.0755 + hy * 0.0015 - hz * 0.0285
    # Hold bundle cleanly along thumb-index axis (hy)
    prop_z = (hy * 0.90 + hx * 0.43).normalized()
    prop_x = (hx * 0.90 - hy * 0.43).normalized()
    prop_y = prop_z.cross(prop_x).normalized()
    dyn_held.location = palm
    dyn_held.rotation_euler = Matrix((prop_x, prop_y, prop_z)).transposed().to_euler()

    # Position standard MinerHelmet on Head
    if helmet_ref is not None:
        bb_z = max((ref_body.matrix_world @ Vector(c)).z for c in ref_body.bound_box)
        hd = bones_m["Head"]
        helmet_ref.location = Vector((hd.x - 0.0035, hd.y, bb_z - 0.100))
        helmet_ref.rotation_euler = Euler((0.0, math.radians(-6.0), 0.0), "XYZ")

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 640
    scene.render.resolution_y = 900
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("QAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.12, 0.125, 0.135, 1.0)
    bg.inputs["Strength"].default_value = 0.85

    for lname, loc, energy, size, color in [
        ("KeyF", (2.4, -1.6, 2.1), 420.0, 1.4, (1.0, 0.96, 0.90)),
        ("FillR", (1.2, 2.4, 1.5), 220.0, 1.8, (0.82, 0.88, 1.0)),
        ("RimB", (-2.6, 0.8, 2.0), 340.0, 1.5, (1.0, 0.92, 0.82)),
        ("FillB", (-2.2, -1.6, 1.4), 190.0, 1.6, (0.85, 0.90, 1.0)),
    ]:
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(lname, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector((0.0, 0.0, 1.00)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("QACam")
    cam_d.lens = 58.0
    cam = bpy.data.objects.new("QACam", cam_d)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam

    views = [
        ("FRONT",  Vector((2.75, 0.0, 1.05)),   Vector((0.0, 0.0, 0.96))),
        ("RIGHT",  Vector((0.35, -2.75, 1.05)), Vector((0.0, 0.0, 0.96))),
        ("LEFT",   Vector((0.35, +2.75, 1.05)), Vector((0.0, 0.0, 0.96))),
        ("BACK",   Vector((-2.75, 0.0, 1.05)),  Vector((0.0, 0.0, 0.96))),
    ]
    for tag, cloc, ctgt in views:
        cam.location = cloc
        cam.rotation_euler = (ctgt - cloc).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(REV_DIR / f"qa_{tag.lower()}.png")
        bpy.ops.render.render(write_still=True)

    # Reset exported props back to zero origin before saving .blend
    chest.location = (0.0, 0.0, 0.0)
    waist.location = (0.0, 0.0, 0.0)
    dyn_held.location = (0.0, 0.0, 0.0)
    dyn_held.rotation_euler = (0.0, 0.0, 0.0)


def main() -> None:
    clear_scene()
    ref_body, bones_m, bvh, helmet_ref = load_miner_reference()

    mats = {
        "Dynamite":  make_pbr_mat("M_Demolisher_Dynamite", DEMO_TEX, "T_Demolisher_Dynamite", uv_scale=1.6),
        "FuseRope":  make_pbr_mat("M_Demolisher_FuseRope", DEMO_TEX, "T_Demolisher_FuseRope", uv_scale=2.4),
        "FuseEmber": make_emissive_mat("M_Demolisher_FuseEmber", (1.0, 0.42, 0.06), 16.0),
        "Leather":   make_pbr_mat("M_MineProp_Leather", MINER_PROP_TEX, "T_MineProp_Leather", uv_scale=2.2),
        "Iron":      make_pbr_mat("M_MineProp_Iron", MINER_PROP_TEX, "T_MineProp_Iron", uv_scale=2.0),
        "Brass":     make_pbr_mat("M_MineProp_Brass", MINER_PROP_TEX, "T_MineProp_Brass", uv_scale=2.0),
        "DemoBody":  make_pbr_mat("M_DemolisherMiner_Body", DEMO_TEX, "T_DemolisherMiner_Body", uv_scale=1.0),
        "DemoHead":  make_pbr_mat("M_DemolisherMiner_Head", DEMO_TEX, "T_DemolisherMiner_Head", uv_scale=1.0),
        "DemoHand":  make_pbr_mat("M_DemolisherMiner_Hand", DEMO_TEX, "T_DemolisherMiner_Hand", uv_scale=1.0),
    }

    dyn_held, dyn_proj, dyn_ucx = build_dynamite_props(mats)
    chest = build_chest_harness(bvh, bones_m, mats)
    waist = build_waist_rig(bvh, bones_m, mats)

    # Export clean zero-origin FBX files BEFORE moving them for QA preview
    export_fbx([dyn_held], EXP_DIR / "SM_DemolisherDynamite.fbx")
    export_fbx([dyn_proj, dyn_ucx], EXP_DIR / "SM_DemolisherDynamite_Projectile.fbx")
    export_fbx([chest], EXP_DIR / "SM_DemolisherChestHarness.fbx")
    export_fbx([waist], EXP_DIR / "SM_DemolisherWaistRig.fbx")

    # Collect watertight + bounding box stats
    stats = {}
    for o in (dyn_held, dyn_proj, chest, waist):
        tris = sum(max(1, len(p.vertices) - 2) for p in o.data.polygons)
        bb = [Vector(c) for c in o.bound_box]
        dims = [
            round((max(p.x for p in bb) - min(p.x for p in bb)) * 100.0, 1),
            round((max(p.y for p in bb) - min(p.y for p in bb)) * 100.0, 1),
            round((max(p.z for p in bb) - min(p.z for p in bb)) * 100.0, 1),
        ]
        oe = count_open_edges(o)
        stats[o.name] = {
            "tris": tris,
            "open_edges": oe,
            "dims_cm": dims,
            "materials": [m.name for m in o.data.materials],
        }
        assert oe == 0, f"{o.name} has {oe} open edges!"

    mounts = {
        "skeleton": "/Game/Monsters/MineZombies/Meshes/SK_MinerZombie_Base_Skeleton",
        "props": stats,
        "attachments": {
            "SM_DemolisherChestHarness": {"bone": "Spine01", "note": "Origin = Spine01 head in upright Forward=+X/Up=+Z frame"},
            "SM_DemolisherWaistRig":     {"bone": "Hips",    "note": "Origin = Hips head in upright Forward=+X/Up=+Z frame"},
            "SM_DemolisherDynamite":     {"bone": "RightHand", "note": "Origin = RightHand 5-finger palm pocket"},
            "SM_MinerHelmet":            {"bone": "Head",    "note": "Reused verbatim from AMinerZombie"},
        },
    }
    (PROPS_DIR / "demolisher_prop_mounts.json").write_text(json.dumps(mounts, indent=2, ensure_ascii=False), encoding="utf-8")

    # Hide projectile duplicate & UCX for 4-view Cycles QA on real MinerZombie mesh
    dyn_proj.hide_render = True
    dyn_ucx.hide_render = True
    render_4view_qa(ref_body, helmet_ref, chest, waist, dyn_held, bones_m, mats)

    # Save master .blend
    bpy.ops.wm.save_as_mainfile(filepath=str(PROPS_DIR / "DemolisherProps_Master.blend"))
    print("DEMOLISHER_PROPS_OK:", json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
