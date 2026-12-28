"""Blender 5.1 Precision Hard-Surface Architectural Kit & Conformed WorkGround Builder for SulfurMine-R1 (Site A).

Generates 9 watertight AAA FBX assets + Cycles QA renders in:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/SulfurMine-R1/BlenderFBX/
  1. SM_SM_WorkGround_Terrain         (200x200 conformed + physically micro-displaced ground from H_SulfurMine_R1.png, NoCollision)
  2. SM_SM_CondenserPipeRig_Restored  (5-pipe cast-iron/terracotta fumarole array, A-frames, basalt drip troughs, sulfur cakes, catwalk)
  3. SM_SM_CondenserPipeRig_Ruined    (collapsed fumarole pipes, tilted A-frames, cracked dry sulfur troughs)
  4. SM_SM_KilnChargeBridge           (8.5m elevated timber charging bridge w/ iron rails & trestle legs spanning Upper Bench -> Kiln hatch)
  5. SM_SM_CrushingShed_Restored      (10.4x6.8m open tarred-timber shed, sinusoidal corrugated rusted-iron roof + vent dormer, inclined sieve)
  6. SM_SM_CrushingShed_Ruined        (sagged roof truss, torn rusted corrugated sheets, damaged ore hopper)
  7. SM_SM_RetainingWall_4m           (4.0x3.8m battered coursed volcanic basalt ashlar retaining wall w/ soldier piles & iron tie-plates)
  8. SM_SM_TerraceStairs              (3.2x6.4x3.4m heavy timber-cribbed basalt stairs w/ smooth walkable ramp collider + handrails)
  9. SM_SM_AcidPoolSurface            (organic 14.5x13.0m geothermal turquoise acid pool water disc + mineral crust shore skirt)

STRICT COLLISION STANDARD:
  Every enterable/walkable structure emits exact per-post, per-deck, and per-wall KBoxElem metadata in
  `arch_kit_manifest.json` (zero solid-box air-walls; 100% walkable interiors, stairs, catwalks & bridges).
"""
from __future__ import annotations

import json
import math
import random
import struct
import zlib
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

TER_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsForestPath\SulfurMine-R1\TerrainBuild\Terrain")
ATLAS_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsForestPath\IronMine-R2\GroundAtlas")
OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsForestPath\SulfurMine-R1\BlenderFBX")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\SulfurMine_R1")

SM_DATUM_M = -2.20
HM_SPAN_M  = 76.0

# Preview sRGB-to-linear helper for Cycles studio QA renders
def srgb_lin(r, g, b, a=1.0):
    def f(v): return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return (f(r), f(g), f(b), a)

MAT_PRESETS = {
    "TarredTimber":   ((0.15, 0.11, 0.08), 0.78, 0.00, "/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_Timber_Tarred"),
    "CharredTimber":  ((0.07, 0.06, 0.05), 0.85, 0.00, "/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_Timber_Charred"),
    "ForgedIron":     ((0.17, 0.14, 0.12), 0.56, 0.82, "/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_ForgedRustIron"),
    "CorrugatedRust": ((0.28, 0.14, 0.09), 0.68, 0.45, "/Game/ForestPathStudy/VillageRegion/SteamWorkshop/Materials/MI_M_SW_Ruined_CorrugatedRust"),
    "TerracottaPipe": ((0.40, 0.21, 0.14), 0.74, 0.00, "/Game/ForestPathStudy/VillageRegion/SulfurMine/Materials/MI_SM_TerracottaPipe"),
    "BasaltMasonry":  ((0.14, 0.14, 0.15), 0.86, 0.00, "/Game/ForestPathStudy/VillageRegion/SteamWorkshop/Materials/MI_M_SW_V32_AshlarPlinth"),
    "SulfurCake":         ((0.86, 0.76, 0.14), 0.46, 0.00, "/Game/ForestPathStudy/VillageRegion/SulfurMine/Materials/MI_SM_NativeSulfur"),
    "MoltenSulfur":       ((0.92, 0.44, 0.05), 0.22, 0.00, "/Game/ForestPathStudy/VillageRegion/SulfurMine/Materials/M_SM_MoltenSulfurPool"),
    "MoltenSulfurStream": ((0.96, 0.48, 0.05), 0.18, 0.65, "/Game/ForestPathStudy/VillageRegion/SulfurMine/Materials/M_SM_MoltenSulfurStream"),
    "MoltenSulfurPool":   ((0.92, 0.36, 0.03), 0.22, 0.62, "/Game/ForestPathStudy/VillageRegion/SulfurMine/Materials/M_SM_MoltenSulfurPool"),
    "AcidWater":          ((0.10, 0.58, 0.56), 0.12, 0.00, "/Game/ForestPathStudy/VillageRegion/SulfurMine/Materials/M_SM_AcidPoolWater"),
    "SulfurCrust":    ((0.76, 0.74, 0.34), 0.78, 0.00, "/Game/ForestPathStudy/VillageRegion/SulfurMine/Materials/MI_SM_SulfurCrust"),
    "WorkGround":     ((0.26, 0.24, 0.19), 0.88, 0.00, "/Game/ForestPathStudy/VillageRegion/SulfurMine/Materials/M_SM_WorkGround"),
}


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0


def get_mat(key: str):
    m = bpy.data.materials.get(key)
    if m is not None:
        return m
    col, rough, metal, _ = MAT_PRESETS[key]
    m = bpy.data.materials.new(name=key)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = srgb_lin(*col)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        if key in ("MoltenSulfur", "MoltenSulfurStream", "MoltenSulfurPool"):
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = srgb_lin(1.0, 0.42, 0.03)
                bsdf.inputs["Emission Strength"].default_value = 3.2 if "Stream" in key else 2.2
        elif key == "AcidWater":
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = srgb_lin(0.08, 0.46, 0.42)
                bsdf.inputs["Emission Strength"].default_value = 0.28
    return m


def apply_box_uv(obj, scale_m: float = 1.6, skip_mat_indices=()):
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        if f.material_index in skip_mat_indices:
            continue
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                u, v = co.x / scale_m, co.y / scale_m
            elif ax >= ay:
                u, v = co.y / scale_m, co.z / scale_m
            else:
                u, v = co.x / scale_m, co.z / scale_m
            lp[uv_layer].uv = (u, v)
    bm.to_mesh(me)
    bm.free()


def export_fbx(objs, out_path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        bake_space_transform=False,
        object_types={"MESH"},
        add_leaf_bones=False,
    )


def add_box(bm, center, size, mat_idx=0, rot=(0.0, 0.0, 0.0), bevel=0.012, segs=1):
    m = (Matrix.Translation(center)
         @ Matrix.Rotation(rot[2], 4, "Z")
         @ Matrix.Rotation(rot[1], 4, "Y")
         @ Matrix.Rotation(rot[0], 4, "X")
         @ Matrix.Diagonal((size[0], size[1], size[2], 1.0)))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    verts = ret["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx
    if bevel > 0.0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=min(bevel, min(size) * 0.25), segments=segs, affect="EDGES", clamp_overlap=True)
    return verts


def add_cyl(bm, center, r1, r2, depth, segs=14, mat_idx=0, rot=(0.0, 0.0, 0.0), smooth=True):
    m = (Matrix.Translation(center)
         @ Matrix.Rotation(rot[2], 4, "Z")
         @ Matrix.Rotation(rot[1], 4, "Y")
         @ Matrix.Rotation(rot[0], 4, "X"))
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth, matrix=m)
    for v in ret["verts"]:
        for f in v.link_faces:
            f.material_index = mat_idx
            f.smooth = smooth
    return ret["verts"]


def add_pipe_between(bm, p0, p1, r0, r1, segs=16, mat_idx=0, collars=0, collar_mat=2):
    """Create a flanged pipe cleanly spanning from p0 to p1 with optional bolted coupling collars."""
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    L = dv.length
    if L < 1e-4:
        return
    mid = (v0 + v1) * 0.5
    q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
    m = Matrix.Translation(mid) @ q.to_matrix().to_4x4()
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=L, matrix=m)
    for v in ret["verts"]:
        for f in v.link_faces:
            f.material_index = mat_idx
            f.smooth = True
    if collars > 0:
        for k in range(1, collars + 1):
            t = k / (collars + 1)
            cp = v0.lerp(v1, t)
            rr = (r0 * (1.0 - t) + r1 * t) * 1.18
            mc = Matrix.Translation(cp) @ q.to_matrix().to_4x4()
            rc = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=rr, radius2=rr, depth=0.14, matrix=mc)
            for v in rc["verts"]:
                for f in v.link_faces:
                    f.material_index = collar_mat
                    f.smooth = True
            # 6 bolt nubs around collar ring
            u_ax = q @ Vector((1, 0, 0))
            v_ax = q @ Vector((0, 1, 0))
            for bi in range(6):
                ang = bi * math.pi / 3.0
                bp = cp + (u_ax * math.cos(ang) + v_ax * math.sin(ang)) * (rr + 0.015)
                mb = Matrix.Translation(bp) @ q.to_matrix().to_4x4() @ Matrix.Diagonal((0.036, 0.036, 0.06, 1.0))
                rb = bmesh.ops.create_cube(bm, size=1.0, matrix=mb)
                for v in rb["verts"]:
                    for f in v.link_faces:
                        f.material_index = collar_mat


def add_beam_between(bm, p0, p1, w, h, mat_idx=0, bevel=0.012):
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    L = dv.length
    if L < 1e-4:
        return
    mid = (v0 + v1) * 0.5
    q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
    m = Matrix.Translation(mid) @ q.to_matrix().to_4x4() @ Matrix.Diagonal((w, h, L, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    verts = ret["verts"]
    for f in {f for v in verts for f in v.link_faces}:
        f.material_index = mat_idx
    if bevel > 0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=min(bevel, min(w, h) * 0.22), segments=1, affect="EDGES", clamp_overlap=True)


def finalize_asset(name: str, bm, mat_keys: list[str], colliders: list[dict], uv_scale=1.6, nanite=False, skip_uv_mats=()) -> dict:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    for k in mat_keys:
        obj.data.materials.append(get_mat(k))
    apply_box_uv(obj, scale_m=uv_scale, skip_mat_indices=skip_uv_mats)
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    fbx_path = OUT_DIR / f"{name}.fbx"
    export_fbx([obj], fbx_path)
    print(f"[SM-ARCH] Exported {name}.fbx  tris={tris:,}  colliders={len(colliders)}", flush=True)
    return {
        "name": name,
        "fbx": str(fbx_path),
        "materials": [MAT_PRESETS[k][3] for k in mat_keys],
        "mat_keys": mat_keys,
        "colliders": colliders,
        "no_collision": len(colliders) == 0,
        "nanite": nanite,
        "tris": tris,
    }


def load_u16_png_m(path: Path) -> np.ndarray:
    data = path.read_bytes()
    pos = 8
    w = h = 0
    idat = bytearray()
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        ct = data[pos + 4:pos + 8]
        ck = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if ct == b"IHDR":
            w, h = struct.unpack(">II", ck[:8])
        elif ct == b"IDAT":
            idat.extend(ck)
        elif ct == b"IEND":
            break
    raw = zlib.decompress(bytes(idat))
    stride = w * 2
    rows = [raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)] for y in range(h)]
    u16 = np.frombuffer(b"".join(rows), dtype=">u2").reshape(h, w)
    return (u16.astype(np.float64) - 32768.0) * 0.001


def load_rgba_png(path: Path) -> np.ndarray:
    img = bpy.data.images.load(str(path), check_existing=False)
    w, h = img.size[0], img.size[1]
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1, :, :].copy()
    bpy.data.images.remove(img)
    return px


def sample_bilin(arr: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    h, w = arr.shape[:2]
    fx = np.clip(u * w - 0.5, 0.0, w - 1.0001)
    fy = np.clip(v * h - 0.5, 0.0, h - 1.0001)
    x0, y0 = np.floor(fx).astype(np.int32), np.floor(fy).astype(np.int32)
    x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
    tx, ty = fx - x0, fy - y0
    if arr.ndim == 3:
        tx, ty = tx[..., None], ty[..., None]
    return (arr[y0, x0] * (1 - tx) + arr[y0, x1] * tx) * (1 - ty) + (arr[y1, x0] * (1 - tx) + arr[y1, x1] * tx) * ty


# =============================================================================
# 1. CONFORMED SITE A WORKGROUND TERRAIN (SM_SM_WorkGround_Terrain)
# =============================================================================
def build_workground() -> dict:
    clear_scene()
    hm_m = load_u16_png_m(TER_DIR / "H_SulfurMine_R1.png")
    zmask = load_rgba_png(TER_DIR / "T_SM_GroundZoneMask.png")
    h_rock = load_rgba_png(ATLAS_DIR / "H_IronstoneBedrock_1K.png")[:, :, 0]
    h_grav = load_rgba_png(ATLAS_DIR / "H_CoalSlag_1K.png")[:, :, 0]

    N = 192
    HALF = 36.0
    xs = np.linspace(-HALF, HALF, N + 1)
    ys = np.linspace(-HALF, HALF, N + 1)
    yy, xx = np.meshgrid(ys, xs, indexing="ij")
    u = (xx + HM_SPAN_M * 0.5) / HM_SPAN_M
    v = (yy + HM_SPAN_M * 0.5) / HM_SPAN_M

    base_z = sample_bilin(hm_m, u, v) - SM_DATUM_M
    zm = sample_bilin(zmask, u, v)
    w_a, w_r, w_s, w_p = zm[:, :, 0], zm[:, :, 1], zm[:, :, 2], zm[:, :, 3]

    d_r = sample_bilin(h_rock, np.mod(xx / 2.8, 1.0), np.mod(yy / 2.8, 1.0))
    d_g = sample_bilin(h_grav, np.mod(xx / 2.2, 1.0), np.mod(yy / 2.2, 1.0))
    disp = (0.032 * w_r * d_r + 0.015 * (1.0 - w_r) * d_g) * (1.0 - w_p)

    # V5.0: Wider organic skirt feather so outer rim hugs ReferenceSurface smoothly with ZERO visible lip!
    alpha_sm = np.clip((w_a - 0.08) / 0.68, 0.0, 1.0)
    alpha_sm = alpha_sm * alpha_sm * (3.0 - 2.0 * alpha_sm)
    skirt_z = -0.14 * (1.0 - alpha_sm) + 0.048 * alpha_sm
    final_z = base_z + skirt_z + disp * alpha_sm

    # Negate Y for Blender FBX (-Y forward) -> UE (+X North, +Y East) exact 1:1 coordinate fidelity!
    bm = bmesh.new()
    vg = [[bm.verts.new((float(xx[j, i]), float(-yy[j, i]), float(final_z[j, i]))) for i in range(N + 1)] for j in range(N + 1)]
    uv_l = bm.loops.layers.uv.verify()
    fcnt = 0
    for j in range(N):
        for i in range(N):
            if max(w_a[j, i], w_a[j, i + 1], w_a[j + 1, i + 1], w_a[j + 1, i]) < 0.03:
                continue
            f = bm.faces.new((vg[j][i], vg[j + 1][i], vg[j + 1][i + 1], vg[j][i + 1]))
            f.smooth = True
            for lp, (uu, vv) in zip(f.loops, [(u[j, i], v[j, i]), (u[j + 1, i], v[j + 1, i]), (u[j + 1, i + 1], v[j + 1, i + 1]), (u[j, i + 1], v[j, i + 1])]):
                lp[uv_l].uv = (float(uu), float(1.0 - vv))
            fcnt += 1
    unused = [vt for vt in bm.verts if not vt.link_faces]
    if unused:
        bmesh.ops.delete(bm, geom=unused, context="VERTS")
    for f in bm.faces:
        f.normal_update()
        if f.normal.z < 0.0:
            f.normal_flip()
    me = bpy.data.meshes.new("SM_SM_WorkGround_Terrain")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("SM_SM_WorkGround_Terrain", me)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(get_mat("WorkGround"))
    fbx_path = OUT_DIR / "SM_SM_WorkGround_Terrain.fbx"
    export_fbx([obj], fbx_path)
    print(f"[SM-ARCH] Exported SM_SM_WorkGround_Terrain.fbx  tris={fcnt*2:,}  Z=[{final_z.min():.2f}..{final_z.max():.2f}]m", flush=True)
    return {
        "name": "SM_SM_WorkGround_Terrain",
        "fbx": str(fbx_path),
        "materials": [MAT_PRESETS["WorkGround"][3]],
        "mat_keys": ["WorkGround"],
        "colliders": [],
        "no_collision": True,
        "nanite": False,
        "tris": fcnt * 2,
    }


# =============================================================================
# 2 & 3. 5-PIPE FUMAROLE CONDENSER RIG (Restored & Ruined)
# =============================================================================
def build_condenser_rig(ruined: bool = False) -> dict:
    """Local X: +X into cliff face (+2.0 m buried socket), -X toward catwalk (-2.2 m).
    Local Y: 5 pipes arrayed across [-5.2..+5.2 m] (12.4 m total width). Local Z=0: Upper Bench floor.
    V4 Craft Upgrade:
      - Coaxial 24-seg bolted cast-iron end flange collars + 8 hex flange bolts per nozzle
      - Tapered hooded cast-iron pouring chutes w/ hollow recessed bore, side gusset ribs & beveled lip
      - Sculpted organic sulfur mineral crust & lumpy stalactite drips around spout underside & trough corners
      - Continuous gravity-arc FlowUV molten stream + concentric FlowUV molten pool (Blast Furnace shader!)
      - Chamfered stepped-coping basalt receiving troughs + iron corner straps + organic rough sulfur cakes!
    """
    clear_scene()
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    # Materials: 0=TarredTimber, 1=TerracottaPipe, 2=ForgedIron, 3=BasaltMasonry, 4=SulfurCake,
    #            5=MoltenSulfurStream, 6=MoltenSulfurPool
    mats = [
        "TarredTimber" if not ruined else "CharredTimber",
        "TerracottaPipe", "ForgedIron", "BasaltMasonry", "SulfurCake",
        "MoltenSulfurStream", "MoltenSulfurPool",
    ]
    rng = random.Random(901 if not ruined else 902)

    def add_pipe_flange_and_hooded_spout(p_in, p_out, py_c, k_idx):
        v_in, v_out = Vector(p_in), Vector(p_out)
        d_vec = (v_out - v_in).normalized()
        r_vec = Vector((0.0, 1.0, 0.0))
        u_vec = r_vec.cross(d_vec).normalized()
        rot_m = Matrix((
            (u_vec.x, r_vec.x, d_vec.x, 0.0),
            (u_vec.y, r_vec.y, d_vec.y, 0.0),
            (u_vec.z, r_vec.z, d_vec.z, 0.0),
            (0.0,     0.0,     0.0,     1.0),
        ))

        def add_coaxial_ring(s_off, r_out_0, r_out_1, r_in_0, r_in_1, length, segs=24, mat_i=2):
            c0 = v_out + d_vec * (s_off - length * 0.5)
            c1 = v_out + d_vec * (s_off + length * 0.5)
            ro0, ro1, ri0, ri1 = [], [], [], []
            for j in range(segs):
                a = j * math.tau / segs
                radial = u_vec * math.cos(a) + r_vec * math.sin(a)
                ro0.append(bm.verts.new(c0 + radial * r_out_0))
                ro1.append(bm.verts.new(c1 + radial * r_out_1))
                ri0.append(bm.verts.new(c0 + radial * r_in_0))
                ri1.append(bm.verts.new(c1 + radial * r_in_1))
            for j in range(segs):
                jn = (j + 1) % segs
                for quad in (
                    (ro0[j], ro0[jn], ro1[jn], ro1[j]),
                    (ri0[j], ri1[j], ri1[jn], ri0[jn]),
                    (ro0[j], ri0[j], ri0[jn], ro0[jn]),
                    (ro1[j], ro1[jn], ri1[jn], ri1[j]),
                ):
                    f = bm.faces.new(quad)
                    f.material_index = mat_i
                    f.smooth = True

        # 1) Bolted cast-iron collar flange + 8 hex bolts cleanly hugging ceramic pipe mouth
        add_coaxial_ring(-0.08, 0.215, 0.215, 0.140, 0.140, 0.11, segs=24, mat_i=2)
        add_coaxial_ring(-0.01, 0.252, 0.246, 0.135, 0.135, 0.058, segs=24, mat_i=2)
        for bi in range(8):
            ba = bi * math.tau / 8.0 + 0.2
            b_rad = u_vec * math.cos(ba) + r_vec * math.sin(ba)
            b_pos = v_out + d_vec * 0.024 + b_rad * 0.216
            bm_b = Matrix.Translation(b_pos) @ rot_m
            vs_b = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=6,
                                         radius1=0.018, radius2=0.016, depth=0.044, matrix=bm_b)["verts"]
            for f in {f for v in vs_b for f in v.link_faces}:
                f.material_index = 2
                f.smooth = False

        # 2) Tapered cast-iron reducer cone -> beveled U-section cast-iron pouring chute with hollow bore!
        add_coaxial_ring(0.085, 0.198, 0.146, 0.132, 0.098, 0.14, segs=24, mat_i=2)
        lip_start = v_out + d_vec * 0.13
        n_lip, arc_segs = 8, 12
        ch_dir = Vector((-0.93, 0.0, -0.36)).normalized()
        ch_up  = Vector((-0.36, 0.0,  0.93)).normalized()
        ch_r   = Vector((0.0, 1.0, 0.0))
        lip_outer, lip_inner = [], []
        for si in range(n_lip):
            t = si / (n_lip - 1)
            c_pt = lip_start + ch_dir * (t * 0.26) - Vector((0.0, 0.0, 0.03 * t * t))
            ro_s = 0.134 * (1.0 - 0.34 * t)
            ri_s = ro_s - 0.025
            row_o, row_i = [], []
            a_lo = -math.pi * 1.12 + t * 0.22
            a_hi =  math.pi * 0.12 - t * 0.22
            for ai in range(arc_segs + 1):
                a = a_lo + (a_hi - a_lo) * (ai / arc_segs)
                radial = ch_r * math.cos(a) + ch_up * math.sin(a)
                row_o.append(bm.verts.new(c_pt + radial * ro_s))
                row_i.append(bm.verts.new(c_pt + radial * ri_s))
            lip_outer.append(row_o)
            lip_inner.append(row_i)
        for si in range(n_lip - 1):
            for ai in range(arc_segs):
                f1 = bm.faces.new((lip_outer[si][ai], lip_outer[si + 1][ai], lip_outer[si + 1][ai + 1], lip_outer[si][ai + 1]))
                f2 = bm.faces.new((lip_inner[si][ai], lip_inner[si][ai + 1], lip_inner[si + 1][ai + 1], lip_inner[si + 1][ai]))
                f1.material_index = f2.material_index = 2
                f1.smooth = f2.smooth = True
            fe0 = bm.faces.new((lip_outer[si][0], lip_inner[si][0], lip_inner[si + 1][0], lip_outer[si + 1][0]))
            fe1 = bm.faces.new((lip_outer[si][-1], lip_outer[si + 1][-1], lip_inner[si + 1][-1], lip_inner[si][-1]))
            fe0.material_index = fe1.material_index = 2
            fe0.smooth = fe1.smooth = False
        for ai in range(arc_segs):
            ff = bm.faces.new((lip_outer[-1][ai], lip_inner[-1][ai], lip_inner[-1][ai + 1], lip_outer[-1][ai + 1]))
            ff.material_index = 2
            ff.smooth = False
        # Side stiffening gusset ribs bracing the spout collar
        for side_s in (-1.0, 1.0):
            add_box(bm, tuple(lip_start + ch_dir * 0.08 + ch_r * (side_s * 0.125) - ch_up * 0.04),
                    (0.18, 0.022, 0.085), mat_idx=2, rot=(0.0, 0.38, 0.0), bevel=0.004)

        # 3) Organic solidified sulfur mineral crust & lumpy drip beads hugging spout underside
        tip_pt = lip_start + ch_dir * 0.25 - Vector((0.0, 0.0, 0.03))
        for si_c in range(6):
            ang_c = rng.uniform(-2.35, -0.75)
            cr_rad = rng.uniform(0.088, 0.116)
            cp = tip_pt - ch_dir * rng.uniform(0.02, 0.15) + (ch_r * math.cos(ang_c) + ch_up * math.sin(ang_c)) * cr_rad
            drop_h = rng.uniform(0.045, 0.125)
            bm_s = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)["verts"]
            sx_r = rng.uniform(0.018, 0.030)
            for v in bm_s:
                nx, ny, nz = v.co.x, v.co.y, v.co.z
                n_j = 1.0 + 0.18 * math.sin(nx * 5.0 + k_idx) * math.cos(ny * 4.0 + si_c)
                taper = 0.45 if nz < 0 else 1.05
                v.co = Vector((
                    cp.x + nx * sx_r * taper * n_j,
                    cp.y + ny * sx_r * taper * n_j,
                    cp.z + (nz * drop_h * 0.52 - drop_h * 0.32),
                ))
            for f in {f for v in bm_s for f in v.link_faces}:
                f.material_index = 4
                f.smooth = True

        # 4) Continuous Blast-Furnace Style Gravity-Arc Molten Pour Stream (`FlowUV` mapped!)
        p_s0 = lip_start + ch_dir * 0.04 - ch_up * 0.055
        p_lip = tip_pt - ch_up * 0.048
        pool_z = 0.555
        t_ch = 0.18
        drop_dz = max(0.18, p_lip.z - pool_z)
        g_m = 6.0
        t_fall = math.sqrt(2.0 * drop_dz / g_m)
        vx_fall = (-0.88 - p_lip.x) / max(t_fall, 0.08)
        t_tot = t_ch + t_fall
        n_rings, n_sides = 34, 14
        s_rings = []
        for ri in range(n_rings + 1):
            frac = ri / n_rings
            tt = frac * t_tot
            if tt <= t_ch:
                u_c = tt / t_ch
                ctr = p_s0.lerp(p_lip, u_c)
                tan = (p_lip - p_s0).normalized()
                rad_s = 0.036 - 0.004 * u_c
            else:
                tf = tt - t_ch
                ctr = Vector((p_lip.x + vx_fall * tf, py_c, p_lip.z - 0.5 * g_m * tf * tf))
                vel = Vector((vx_fall, 0.0, -g_m * tf))
                tan = vel.normalized()
                spd = max(0.45, vel.length)
                rad_s = max(0.019, 0.033 * math.sqrt(abs(vx_fall) / spd))
                if frac > 0.92:
                    rad_s *= 1.0 + 0.55 * ((frac - 0.92) / 0.08) ** 2
            ax_a = Vector((0.0, 1.0, 0.0))
            ax_b = tan.cross(ax_a).normalized()
            row = []
            for j in range(n_sides):
                ang = j * math.tau / n_sides
                row.append(bm.verts.new(ctr + (ax_a * math.cos(ang) + ax_b * math.sin(ang)) * rad_s))
            s_rings.append((frac, row))
        for ri in range(n_rings):
            u0, r0 = s_rings[ri]
            u1, r1 = s_rings[ri + 1]
            for j in range(n_sides):
                jn = (j + 1) % n_sides
                f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
                f.material_index = 5
                f.smooth = True
                v0, v1 = j / n_sides, (j + 1) / n_sides
                for lp, uv in zip(f.loops, ((u0, v0), (u0, v1), (u1, v1), (u1, v0))):
                    lp[uv_layer].uv = uv

    def add_molten_trough_pool(cx, cy, z_surf, hx, hy, mat_i=6):
        segs, rings = 32, 6
        v_ctr = bm.verts.new((cx, cy, z_surf + 0.012))
        ring_vs = []
        for r_i in range(1, rings + 1):
            rf = r_i / rings
            row = []
            for j in range(segs):
                a = j * math.tau / segs
                ca, sa = math.cos(a), math.sin(a)
                px = hx * math.copysign(abs(ca) ** 0.55, ca) * rf
                py = hy * math.copysign(abs(sa) ** 0.55, sa) * rf
                dz = 0.012 * (1.0 - rf * rf) + 0.004 * math.sin(rf * 14.0) * (1.0 - rf)
                row.append((bm.verts.new((cx + px, cy + py, z_surf + dz)), 0.5 + px / (2.0 * hx), 0.5 + py / (2.0 * hy)))
            ring_vs.append(row)
        for j in range(segs):
            jn = (j + 1) % segs
            v1, u1, w1 = ring_vs[0][j]
            v2, u2, w2 = ring_vs[0][jn]
            f = bm.faces.new((v_ctr, v1, v2))
            f.material_index = mat_i
            f.smooth = True
            for lp, uv in zip(f.loops, ((0.5, 0.5), (u1, w1), (u2, w2))):
                lp[uv_layer].uv = uv
        for r_i in range(rings - 1):
            for j in range(segs):
                jn = (j + 1) % segs
                a_v, au, aw = ring_vs[r_i][j]
                b_v, bu, bw = ring_vs[r_i][jn]
                c_v, cu, cw = ring_vs[r_i + 1][jn]
                d_v, du, dw = ring_vs[r_i + 1][j]
                f = bm.faces.new((a_v, d_v, c_v, b_v))
                f.material_index = mat_i
                f.smooth = True
                for lp, uv in zip(f.loops, ((au, aw), (du, dw), (cu, cw), (bu, bw))):
                    lp[uv_layer].uv = uv

    def add_rough_sulfur_cake(cx, cy, z0, rad=0.22, h=0.14, seed_c=1):
        r_local = random.Random(seed_c)
        vs_c = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=18,
                                     radius1=rad, radius2=rad * 0.94, depth=h,
                                     matrix=Matrix.Translation((cx, cy, z0 + h * 0.5)))["verts"]
        for v in vs_c:
            ang = math.atan2(v.co.y - cy, v.co.x - cx)
            dr = 1.0 + 0.06 * math.sin(ang * 5.0 + seed_c) + 0.03 * math.cos(ang * 9.0 - seed_c)
            v.co.x = cx + (v.co.x - cx) * dr
            v.co.y = cy + (v.co.y - cy) * dr
            if v.co.z > z0 + h * 0.7:
                r_n = math.hypot(v.co.x - cx, v.co.y - cy) / max(rad, 0.01)
                v.co.z += -0.016 * (1.0 - r_n * r_n) + r_local.uniform(-0.005, 0.006)
        for f in {f for v in vs_c for f in v.link_faces}:
            f.material_index = 4
            f.smooth = False

    # 5 Individual battered volcanic basalt fumarole vent piers embedded into cliff face
    for k in range(5):
        py = -4.6 + k * 2.30
        broken = ruined and k in (1, 2)
        for ci in range(6):
            zc = 0.25 + ci * 0.48
            bw_x = 1.65 - ci * 0.06
            bw_y = 1.48 - ci * 0.05
            add_box(bm, (1.72 + ci * 0.04, py, zc), (bw_x, bw_y, 0.46), mat_idx=3, bevel=0.03)
        add_box(bm, (1.92, py, 3.04), (1.38, 1.28, 0.16), mat_idx=3, bevel=0.025)
        add_cyl(bm, (1.82, py, 3.42), 0.16, 0.14, 0.68, segs=16, mat_idx=2)
        add_cyl(bm, (1.02, py, 2.75), 0.34, 0.34, 0.24, segs=20, mat_idx=2, rot=(0.0, math.pi * 0.5, 0.0))
        p_in = (1.10, py, 2.75)
        p_out = (-0.54, py, 1.30) if not broken else (0.12, py + 0.12, 1.92)
        add_pipe_between(bm, p_in, p_out, 0.22, 0.175, segs=22, mat_idx=1, collars=3 if not broken else 1, collar_mat=2)
        if not broken:
            add_pipe_flange_and_hooded_spout(p_in, p_out, py, k)
        else:
            add_pipe_between(bm, (-0.30, py - 0.25, 0.45), (-0.95, py + 0.30, 0.32), 0.18, 0.17, segs=16, mat_idx=1, collars=1, collar_mat=2)

        tilt = 0.14 if broken else 0.0
        add_beam_between(bm, (0.22, py - 0.52, -0.35), (0.22 + tilt, py - 0.16, 1.98), 0.16, 0.16, mat_idx=0)
        add_beam_between(bm, (0.22, py + 0.52, -0.35), (0.22 + tilt, py + 0.16, 1.98), 0.16, 0.16, mat_idx=0)
        add_box(bm, (0.22 + tilt * 0.6, py, 1.15), (0.14, 0.78, 0.14), mat_idx=0, bevel=0.01)
        add_box(bm, (0.22 + tilt, py, 1.94), (0.22, 0.48, 0.08), mat_idx=2, bevel=0.008)

        # Carved chamfered basalt receiving trough with stepped stone coping rim & iron tie-straps
        add_box(bm, (-0.88, py, 0.16), (1.22, 1.36, 0.52), mat_idx=3, bevel=0.035)
        for sx in (-0.51, 0.51):
            add_box(bm, (-0.88 + sx, py, 0.55), (0.20, 1.36, 0.36), mat_idx=3, bevel=0.028)
            add_box(bm, (-0.88 + sx, py, 0.72), (0.23, 1.40, 0.07), mat_idx=3, bevel=0.018)
        for sy in (-0.58, 0.58):
            add_box(bm, (-0.88, py + sy, 0.55), (0.86, 0.20, 0.36), mat_idx=3, bevel=0.028)
            add_box(bm, (-0.88, py + sy, 0.72), (0.90, 0.23, 0.07), mat_idx=3, bevel=0.018)
        for sx in (-0.61, 0.61):
            add_box(bm, (-0.88 + sx, py, 0.48), (0.025, 1.38, 0.06), mat_idx=2, bevel=0.004)
        for sy in (-0.68, 0.68):
            add_box(bm, (-0.88, py + sy, 0.48), (1.24, 0.025, 0.06), mat_idx=2, bevel=0.004)

        add_molten_trough_pool(-0.88, py, 0.555, 0.42, 0.49, mat_i=6 if not ruined else 4)
        # Organic clustered solidified sulfur mineral crust hugging trough inner corners (ZERO boxy blocks!)
        for cr_i in range(4):
            sx_c = -0.88 + (-0.34 if cr_i % 2 == 0 else 0.34)
            sy_c = py + (-0.41 if cr_i < 2 else 0.41)
            vs_cr = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)["verts"]
            for v in vs_cr:
                nj = 1.0 + 0.25 * math.sin(v.co.x * 6.0 + k + cr_i) * math.cos(v.co.y * 5.0)
                v.co = Vector((sx_c + v.co.x * 0.085 * nj, sy_c + v.co.y * 0.095 * nj, 0.575 + v.co.z * 0.034 * nj))
            for f in {f for v in vs_cr for f in v.link_faces}:
                f.material_index = 4
                f.smooth = False
        for ci in range(2 if not ruined else 1):
            add_rough_sulfur_cake(-0.92, py + 0.90, 0.01 + ci * 0.142, rad=0.22, h=0.14, seed_c=400 + k * 17 + ci)

    # Front timber inspection catwalk
    for bi in range(7):
        by = -5.5 + bi * 1.83
        add_box(bm, (-2.00, by, 0.02), (1.15, 0.16, 0.36), mat_idx=0, bevel=0.01)
    for pi in range(5):
        px = -2.42 + pi * 0.21
        add_box(bm, (px, 0.0, 0.23), (0.19, 11.8, 0.06), mat_idx=0, bevel=0.008)
    for bi in range(7):
        by = -5.5 + bi * 1.83
        h_post = 1.05 if not (ruined and bi == 3) else 0.45
        add_box(bm, (-2.46, by, 0.22 + h_post * 0.5), (0.11, 0.11, h_post), mat_idx=0, bevel=0.008)
        add_box(bm, (-2.46, by, 0.24), (0.14, 0.14, 0.08), mat_idx=2, bevel=0.005)
    if not ruined:
        add_box(bm, (-2.46, 0.0, 1.18), (0.09, 11.4, 0.07), mat_idx=0, bevel=0.008)
        add_box(bm, (-2.46, 0.0, 0.72), (0.07, 11.4, 0.06), mat_idx=0, bevel=0.006)
    else:
        add_box(bm, (-2.46, -3.2, 1.18), (0.09, 4.6, 0.07), mat_idx=0, bevel=0.008)
        add_box(bm, (-2.46, +3.2, 1.18), (0.09, 4.6, 0.07), mat_idx=0, bevel=0.008)

    colliders = [
        {"center": [-200, 0, 12], "size": [110, 1180, 28]},
        {"center": [-246, 0, 72], "size": [14, 1140, 96]},
        {"center": [-88, 0, 36],  "size": [126, 1080, 74]},
        {"center": [125, 0, 180], "size": [180, 1180, 320]},
    ]
    name = "SM_SM_CondenserPipeRig_Ruined" if ruined else "SM_SM_CondenserPipeRig_Restored"
    return finalize_asset(name, bm, mats, colliders, uv_scale=1.6, nanite=False, skip_uv_mats=(5, 6))


# =============================================================================
# 4. ELEVATED KILN ORE-CHARGING BRIDGE (SM_SM_KilnChargeBridge)
# =============================================================================
def build_kiln_charge_bridge() -> dict:
    """Spans X in [0.0..8.6 m] (0 = Calcarone Kiln hatch edge, +8.6 = Upper Bench edge), Z=0 = bridge deck top!
    Trestle support legs extend down to Z = -5.6 m (seated securely on Mid Terrace / retaining footing!).
    """
    clear_scene()
    bm = bmesh.new()
    mats = ["TarredTimber", "ForgedIron"]
    L = 8.60
    W = 2.20

    # Twin longitudinal heavy oak stringers (Z = -0.34..-0.06 m)
    for sy in (-0.82, 0.82):
        add_box(bm, (L * 0.5, sy, -0.20), (L + 0.30, 0.22, 0.28), mat_idx=0, bevel=0.015)
        # Iron bolted splice plates at mid-span
        add_box(bm, (L * 0.5, sy + (0.12 if sy > 0 else -0.12), -0.20), (0.85, 0.03, 0.22), mat_idx=1, bevel=0.005)
    # Cross floor joists every 0.85 m
    for i in range(11):
        jx = 0.15 + i * 0.83
        add_box(bm, (jx, 0.0, -0.10), (0.14, W + 0.12, 0.14), mat_idx=0, bevel=0.01)
    # Individual beveled heavy deck planks (Z = -0.06..0.00 m)
    n_planks = 32
    pw = L / n_planks
    for i in range(n_planks):
        px = (i + 0.5) * pw
        add_box(bm, (px, 0.0, -0.03), (pw - 0.016, W, 0.06), mat_idx=0, bevel=0.007)
    # Twin wheel-guide kerbs along deck edges
    for sy in (-0.98, 0.98):
        add_box(bm, (L * 0.5, sy, 0.06), (L, 0.14, 0.12), mat_idx=0, bevel=0.01)
    # Heavy safety handrails (Y = +-1.08 m, H = 1.04 m -> 2.02 m clear open walkable interior!)
    for sy in (-1.08, 1.08):
        for i in range(7):
            px = 0.20 + i * 1.36
            add_box(bm, (px, sy, 0.50), (0.12, 0.12, 1.08), mat_idx=0, bevel=0.008)
            add_box(bm, (px, sy, 0.02), (0.16, 0.16, 0.09), mat_idx=1, bevel=0.005)
        add_box(bm, (L * 0.5, sy, 1.02), (L, 0.10, 0.08), mat_idx=0, bevel=0.008)
        add_box(bm, (L * 0.5, sy, 0.56), (L, 0.07, 0.07), mat_idx=0, bevel=0.006)

    # 2 Heavy X-braced timber trestle support bents at X=2.8 and X=5.8 reaching down Z = -5.8 m
    for bx in (2.8, 5.8):
        add_box(bm, (bx, 0.0, -0.44), (0.28, W + 0.30, 0.24), mat_idx=0, bevel=0.015)  # cap beam
        for sy in (-1, 1):
            # Battered trestle leg
            add_beam_between(bm, (bx, sy * 0.88, -0.42), (bx, sy * 1.38, -5.80), 0.24, 0.24, mat_idx=0)
            # Knee brace up to longitudinal stringer
            add_beam_between(bm, (bx, sy * 0.92, -1.65), (bx - 1.10, sy * 0.82, -0.26), 0.16, 0.16, mat_idx=0)
            add_beam_between(bm, (bx, sy * 0.92, -1.65), (bx + 1.10, sy * 0.82, -0.26), 0.16, 0.16, mat_idx=0)
        # X-bracing between legs
        add_beam_between(bm, (bx, -0.98, -0.70), (bx, +1.18, -3.40), 0.14, 0.14, mat_idx=0)
        add_beam_between(bm, (bx, +0.98, -0.70), (bx, -1.18, -3.40), 0.14, 0.14, mat_idx=0)
        add_box(bm, (bx, 0.0, -3.40), (0.18, 2.55, 0.18), mat_idx=0, bevel=0.01)

    # Exact walkable colliders (deck + 2 handrails + 2 trestle leg pairs)
    colliders = [
        {"center": [430, 0, -16],   "size": [865, 224, 34]},   # Walkable bridge deck (top at Z=0!)
        {"center": [430, -108, 52], "size": [865, 16, 104]},   # West handrail
        {"center": [430, +108, 52], "size": [865, 16, 104]},   # East handrail
        {"center": [280, -110, -310], "size": [34, 42, 540]},  # Trestle bent 1 W
        {"center": [280, +110, -310], "size": [34, 42, 540]},  # Trestle bent 1 E
        {"center": [580, -110, -310], "size": [34, 42, 540]},  # Trestle bent 2 W
        {"center": [580, +110, -310], "size": [34, 42, 540]},  # Trestle bent 2 E
    ]
    return finalize_asset("SM_SM_KilnChargeBridge", bm, mats, colliders, uv_scale=1.6, nanite=False)


# =============================================================================
# 5 & 6. CRUSHING & SCREENING SHED (Restored & Ruined)
# =============================================================================
def add_corrugated_panel(bm, center, span_y, slope_x, amp=0.024, period=0.16, thick=0.014, mat_idx=2, pitch_y=0.0):
    """Build true sinusoidal corrugated sheet-iron roof panel: waves ripple along Y (eave length),
    sheet slopes cleanly along X by pitch_y around Y axis (zero Euler order twist!).
    """
    n_waves = max(8, int(round(span_y / (period * 0.5))))
    ys = np.linspace(-span_y * 0.5, span_y * 0.5, n_waves + 1)
    m = Matrix.Translation(center) @ Matrix.Rotation(pitch_y, 4, "Y")
    top_l, top_r, bot_l, bot_r = [], [], [], []
    hx = slope_x * 0.5
    for y in ys:
        z = amp * math.sin(2.0 * math.pi * y / period)
        top_l.append(bm.verts.new(m @ Vector((-hx, y, z + thick * 0.5))))
        top_r.append(bm.verts.new(m @ Vector((+hx, y, z + thick * 0.5))))
        bot_l.append(bm.verts.new(m @ Vector((-hx, y, z - thick * 0.5))))
        bot_r.append(bm.verts.new(m @ Vector((+hx, y, z - thick * 0.5))))
    for i in range(n_waves):
        for quad in (
            (top_l[i], top_r[i], top_r[i + 1], top_l[i + 1]),
            (bot_l[i + 1], bot_r[i + 1], bot_r[i], bot_l[i]),
            (top_l[i], top_l[i + 1], bot_l[i + 1], bot_l[i]),
            (top_r[i + 1], top_r[i], bot_r[i], bot_r[i + 1]),
        ):
            f = bm.faces.new(quad)
            f.material_index = mat_idx
            f.smooth = True


def build_crushing_shed(ruined: bool = False) -> dict:
    """10.4 m (Y) x 6.8 m (X) open-sided industrial tarred-timber crushing & screening shed.
    All 4 bays 100% open & walkable; post-by-post + hopper + roof exact colliders!
    """
    clear_scene()
    bm = bmesh.new()
    # 0=Timber, 1=ForgedIron, 2=CorrugatedRust, 3=BasaltMasonry, 4=SulfurCake
    mats = ["TarredTimber" if not ruined else "CharredTimber", "ForgedIron", "CorrugatedRust", "BasaltMasonry", "SulfurCake"]

    post_xs = (-3.10, +3.10)
    post_ys = (-4.80, -1.60, +1.60, +4.80)
    eave_z = 3.40
    ridge_z = 5.05

    colliders = []
    # Basalt foundation plinths + 8 heavy timber posts + iron base straps + knee braces
    for ix, px in enumerate(post_xs):
        for iy, py in enumerate(post_ys):
            # Basalt pier (-0.55..+0.35 m)
            add_box(bm, (px, py, -0.10), (0.56, 0.56, 0.90), mat_idx=3, bevel=0.03)
            lean = 0.10 if (ruined and iy == 3 and ix == 0) else 0.0
            ph = eave_z - 0.30 if not (ruined and iy == 3 and ix == 1) else 1.85
            add_box(bm, (px + lean, py, 0.30 + ph * 0.5), (0.26, 0.26, ph), mat_idx=0, rot=(0.0, lean * 0.4, 0.0), bevel=0.015)
            # Forged iron post anchor collar
            add_box(bm, (px, py, 0.42), (0.30, 0.30, 0.14), mat_idx=1, bevel=0.008)
            colliders.append({"center": [round(px * 100), round(py * 100), round((ph * 0.5 + 0.15) * 100)],
                              "size": [48, 48, round((ph + 0.4) * 100)]})
            # Knee braces at top of intact posts
            if ph > 2.8:
                sign_x = -1.0 if px > 0 else 1.0
                add_beam_between(bm, (px, py, eave_z - 0.95), (px + sign_x * 0.95, py, eave_z - 0.08), 0.14, 0.14, mat_idx=0)
                if iy < 3:
                    add_beam_between(bm, (px, py, eave_z - 0.85), (px, py + 0.85, eave_z - 0.08), 0.14, 0.14, mat_idx=0)
                if iy > 0:
                    add_beam_between(bm, (px, py, eave_z - 0.85), (px, py - 0.85, eave_z - 0.08), 0.14, 0.14, mat_idx=0)

    # Top longitudinal wall plates (along Y)
    for px in post_xs:
        ly_end = 5.15 if not ruined else 2.20
        add_box(bm, (px, (-5.15 + ly_end) * 0.5, eave_z), (0.24, ly_end + 5.15, 0.26), mat_idx=0, bevel=0.015)

    # 4 King-Post Roof Trusses
    for iy, py in enumerate(post_ys):
        if ruined and iy == 3:
            # Collapsed rafter lying on ground
            add_beam_between(bm, (-2.8, 4.4, 0.25), (1.8, 3.9, 1.45), 0.18, 0.20, mat_idx=0)
            continue
        add_box(bm, (0.0, py, eave_z), (6.50, 0.20, 0.22), mat_idx=0, bevel=0.012)  # tie beam
        add_box(bm, (0.0, py, (eave_z + ridge_z) * 0.5), (0.18, 0.18, ridge_z - eave_z), mat_idx=0, bevel=0.01)  # king post
        add_box(bm, (0.0, py, eave_z + 0.08), (0.26, 0.24, 0.22), mat_idx=1, bevel=0.008)  # iron king-post stirrup
        for sx in (-1.0, 1.0):
            add_beam_between(bm, (sx * 3.75, py, eave_z - 0.24), (0.0, py, ridge_z), 0.18, 0.20, mat_idx=0)
            add_beam_between(bm, (0.0, py, eave_z + 0.35), (sx * 1.55, py, (eave_z + ridge_z) * 0.52), 0.14, 0.14, mat_idx=0)

    # Ridge beam & purlins + true sinusoidal corrugated rusted-iron gable roof (flush over trusses!)
    roof_len = 10.60 if not ruined else 7.40
    roof_yc  = 0.0 if not ruined else -1.55
    add_box(bm, (0.0, roof_yc, ridge_z + 0.04), (0.18, roof_len, 0.20), mat_idx=0, bevel=0.01)
    roof_pitch = math.atan2(ridge_z - eave_z, 3.30)
    slope_w = math.hypot(3.85, (ridge_z - eave_z) * (3.85 / 3.30))
    for sx in (-1.0, 1.0):
        # +X side slopes DOWN toward +X -> positive rotation around +Y; -X side slopes DOWN toward -X -> negative!
        cx_r = sx * 1.92
        cz_r = ridge_z + 0.14 - 1.92 * math.tan(roof_pitch)
        add_corrugated_panel(bm, (cx_r, roof_yc, cz_r), roof_len, slope_w, amp=0.028, period=0.20, thick=0.018, mat_idx=2,
                             pitch_y=sx * roof_pitch)
    # Iron ridge flashing cap
    add_box(bm, (0.0, roof_yc, ridge_z + 0.19), (0.34, roof_len + 0.06, 0.06), mat_idx=1, bevel=0.01)
    # Raised clerestory vent dormer along roof ridge (iconic industrial sulfur-fume exhaust monitor!)
    if not ruined:
        for iy in (-3.2, 0.0, 3.2):
            for sx in (-0.58, 0.58):
                add_box(bm, (sx, iy, ridge_z + 0.42), (0.10, 0.10, 0.68), mat_idx=0, bevel=0.006)
        add_box(bm, (0.0, 0.0, ridge_z + 0.78), (0.14, 6.80, 0.14), mat_idx=0, bevel=0.008)
        for sx in (-1.0, 1.0):
            add_corrugated_panel(bm, (sx * 0.52, 0.0, ridge_z + 0.72), 6.90, 1.12, amp=0.018, period=0.18, thick=0.014, mat_idx=2,
                                 pitch_y=sx * 0.30)

    # Built-in Industrial Sulfur Crushing & Inclined Wire-Mesh Screening Station inside (+X/-Y bay)
    # Heavy timber screening trestle frame (X in [+0.4..+2.4], Y in [-3.4..-0.4])
    for sy in (-3.2, -0.6):
        add_box(bm, (2.25, sy, 1.25), (0.18, 0.18, 2.50), mat_idx=0, bevel=0.01)
        add_box(bm, (0.55, sy, 0.62), (0.18, 0.18, 1.24), mat_idx=0, bevel=0.01)
        add_beam_between(bm, (2.25, sy, 2.38), (0.45, sy, 1.05), 0.14, 0.18, mat_idx=0)
    # Inclined iron screening bars (14 crisp parallel steel grizzly bars)
    for bi in range(13):
        by = -3.02 + bi * 0.205
        add_beam_between(bm, (2.20, by, 2.35), (0.48, by, 1.08), 0.032, 0.045, mat_idx=1, bevel=0.004)
    # Upper ore dump hopper box at top of grizzly screen
    add_box(bm, (2.25, -1.90, 2.55), (0.75, 2.75, 0.48), mat_idx=0, bevel=0.015)
    # Mounded crushed yellow sulfur fines accumulating directly beneath the screen!
    add_cyl(bm, (1.20, -1.90, 0.26), 1.05, 0.25, 0.56, segs=12, mat_idx=4, smooth=True)
    # Timber sorting workbench on opposite (+Y) side (X=+1.8, Y=+2.2, Z=0.88 m)
    add_box(bm, (1.80, 2.20, 0.88), (0.92, 2.40, 0.08), mat_idx=0, bevel=0.01)
    for lx in (1.42, 2.18):
        for ly in (1.12, 3.28):
            add_box(bm, (lx, ly, 0.44), (0.10, 0.10, 0.88), mat_idx=0, bevel=0.008)

    # Add non-blocking colliders for screening frame, workbench & overhead roof
    colliders.extend([
        {"center": [135, -190, 125], "size": [190, 275, 250]},  # Grizzly screening hopper frame
        {"center": [180, +220, 46],  "size": [94, 244, 92]},    # Sorting workbench
        {"center": [0, round(roof_yc * 100), 435], "size": [740, round(roof_len * 100), 150]},  # Overhead roof
    ])
    name = "SM_SM_CrushingShed_Ruined" if ruined else "SM_SM_CrushingShed_Restored"
    return finalize_asset(name, bm, mats, colliders, uv_scale=1.6, nanite=False)


# =============================================================================
# 7. BATTERED BASALT ASHLAR & TIMBER RETAINING WALL (SM_SM_RetainingWall_4m)
# =============================================================================
def build_retaining_wall() -> dict:
    """4.0 m wide (Y) x 0.95 m thick (X) x 4.0 m tall (Z=-0.60..+3.45 m) battered volcanic basalt retaining wall."""
    clear_scene()
    bm = bmesh.new()
    mats = ["BasaltMasonry", "TarredTimber", "ForgedIron"]
    rng = random.Random(707)

    # 10 courses of individually beveled volcanic basalt ashlar blocks with slight batter toward +X (hillside)
    n_courses = 10
    ch = 0.39
    for c in range(n_courses):
        zc = -0.42 + c * ch
        batter_x = c * 0.032
        offset_y = (c % 2) * 0.34
        y_cur = -2.00 + offset_y
        while y_cur < 2.00:
            bw = rng.uniform(0.58, 0.84)
            y_end = min(2.00, y_cur + bw)
            if y_end - y_cur < 0.25:
                break
            ym = 0.5 * (y_cur + y_end)
            bx = batter_x + rng.uniform(-0.018, 0.018)
            add_box(bm, (bx, ym, zc), (0.86, (y_end - y_cur) - 0.016, ch - 0.016), mat_idx=0, bevel=0.022)
            y_cur = y_end
    # Heavy basalt coping capstones along top (Z=+3.42 m)
    for k in range(5):
        add_box(bm, (0.28, -1.60 + k * 0.80, 3.46), (0.98, 0.78, 0.16), mat_idx=0, bevel=0.022)
    # 3 Heavy battered tarred-timber soldier piles & forged-iron tie-back anchor plates on front (-X) face
    for sy in (-1.50, 0.0, +1.50):
        add_beam_between(bm, (-0.50, sy, -0.55), (-0.18, sy, 3.55), 0.24, 0.24, mat_idx=1)
        for hz in (0.65, 1.85, 2.95):
            hx = -0.50 + (hz + 0.55) / 4.10 * 0.32 - 0.13
            add_box(bm, (hx, sy, hz), (0.05, 0.32, 0.22), mat_idx=2, bevel=0.006)
            add_cyl(bm, (hx - 0.04, sy, hz), 0.045, 0.045, 0.08, segs=6, mat_idx=2, rot=(0.0, math.pi * 0.5, 0.0))

    colliders = [{"center": [10, 0, 150], "size": [110, 404, 410]}]
    return finalize_asset("SM_SM_RetainingWall_4m", bm, mats, colliders, uv_scale=1.6, nanite=False)


# =============================================================================
# 8. WALKABLE TIMBER-CRIBBED BASALT STAIRS (SM_SM_TerraceStairs)
# =============================================================================
def build_terrace_stairs() -> dict:
    """Connects ΔZ = 3.40 m over 6.40 m run along +X (16 crisp 21.25 cm steps, 3.0 m wide, smooth walkable ramp collider!)."""
    clear_scene()
    bm = bmesh.new()
    mats = ["TarredTimber", "BasaltMasonry", "ForgedIron"]

    n_steps = 16
    run = 6.40
    rise = 3.40
    dx = run / n_steps
    dz = rise / n_steps
    W = 3.00

    # Stepped basalt & timber crib treads (grounded deeply underneath so zero floating on graded slope!)
    for i in range(n_steps):
        xc = (i + 0.5) * dx
        zt = (i + 1) * dz
        # Basalt fill step + heavy timber nosing sleeper
        add_box(bm, (xc, 0.0, zt - 0.45), (dx + 0.04, W - 0.18, 0.86), mat_idx=1, bevel=0.015)
        add_box(bm, (xc - dx * 0.32, 0.0, zt - 0.07), (0.18, W, 0.14), mat_idx=0, bevel=0.012)
    # Twin side stringer walls + iron-bracketed handrails
    for sy in (-W * 0.5 - 0.10, W * 0.5 + 0.10):
        add_beam_between(bm, (0.0, sy, 0.0), (run, sy, rise), 0.22, 0.32, mat_idx=0)
        for pi in range(5):
            t = pi / 4.0
            px = t * run
            pz = t * rise
            add_box(bm, (px, sy, pz + 0.52), (0.14, 0.14, 1.15), mat_idx=0, bevel=0.008)
            add_box(bm, (px, sy, pz + 0.06), (0.18, 0.18, 0.10), mat_idx=2, bevel=0.005)
        add_beam_between(bm, (0.0, sy, 1.06), (run, sy, rise + 1.06), 0.10, 0.10, mat_idx=0)
        add_beam_between(bm, (0.0, sy, 0.58), (run, sy, rise + 0.58), 0.08, 0.08, mat_idx=0)

    # Smooth continuous inclined walkable ramp box collider (UE FRotator: POSITIVE Pitch tilts +X UPWARD!)
    # Top face of 44 cm thick ramp sits flush along the step nosing line so player climbs smoothly w/ ZERO snag!
    pitch_deg = +math.degrees(math.atan2(rise, run))  # +27.98 deg -> +X climbs cleanly +Z in UE!
    ramp_len = math.hypot(run, rise) + 0.24
    cos_p = run / math.hypot(run, rise)
    sin_p = rise / math.hypot(run, rise)
    rcx_cm = round((run * 0.5 + 0.22 * sin_p) * 100.0)
    rcz_cm = round((rise * 0.5 + dz * 0.30 - 0.22 * cos_p) * 100.0)
    hcx_cm = round((run * 0.5 - 0.55 * sin_p) * 100.0)
    hcz_cm = round((rise * 0.5 + 0.55 * cos_p) * 100.0)
    colliders = [
        {"center": [rcx_cm, 0, rcz_cm],
         "size": [round(ramp_len * 100), 300, 44], "rot_deg": [0.0, round(pitch_deg, 2), 0.0]},
        {"center": [hcx_cm, -162, hcz_cm],
         "size": [round(ramp_len * 100), 18, 108], "rot_deg": [0.0, round(pitch_deg, 2), 0.0]},
        {"center": [hcx_cm, +162, hcz_cm],
         "size": [round(ramp_len * 100), 18, 108], "rot_deg": [0.0, round(pitch_deg, 2), 0.0]},
    ]
    return finalize_asset("SM_SM_TerraceStairs", bm, mats, colliders, uv_scale=1.6, nanite=False)


# =============================================================================
# 8B. DEDICATED 1:1 UNSCALED WEST UPPER STAIRS (SM_SM_TerraceStairs_West)
#   Eliminates Chaos rotated-KBoxElem non-uniform scale shear bug (+68.4 cm phantom air wall)!
#   Exact run=8.00 m, rise=5.40 m, 22 crisp steps, pitch=+34.02 deg (< 44.7 deg WalkableFloorAngle), scale=(1,1,1)!
# =============================================================================
def build_terrace_stairs_west() -> dict:
    """Connects Tier 2 (+3.40 m) -> Tier 3 (+8.80 m): exact ΔZ = 5.40 m over 8.00 m run along +X at 1:1 scale=(1,1,1)."""
    clear_scene()
    bm = bmesh.new()
    mats = ["TarredTimber", "BasaltMasonry", "ForgedIron"]

    n_steps = 22
    run = 8.00
    rise = 5.40
    dx = run / n_steps
    dz = rise / n_steps
    W = 3.00

    for i in range(n_steps):
        xc = (i + 0.5) * dx
        zt = (i + 1) * dz
        add_box(bm, (xc, 0.0, zt - 0.52), (dx + 0.04, W - 0.18, 1.00), mat_idx=1, bevel=0.015)
        add_box(bm, (xc - dx * 0.32, 0.0, zt - 0.07), (0.18, W, 0.14), mat_idx=0, bevel=0.012)

    for sy in (-W * 0.5 - 0.10, W * 0.5 + 0.10):
        add_beam_between(bm, (0.0, sy, 0.0), (run, sy, rise), 0.22, 0.34, mat_idx=0)
        for pi in range(6):
            t = pi / 5.0
            px = t * run
            pz = t * rise
            add_box(bm, (px, sy, pz + 0.52), (0.14, 0.14, 1.15), mat_idx=0, bevel=0.008)
            add_box(bm, (px, sy, pz + 0.06), (0.18, 0.18, 0.10), mat_idx=2, bevel=0.005)
        add_beam_between(bm, (0.0, sy, 1.06), (run, sy, rise + 1.06), 0.10, 0.10, mat_idx=0)
        add_beam_between(bm, (0.0, sy, 0.58), (run, sy, rise + 0.58), 0.08, 0.08, mat_idx=0)

    # Exact 1:1 unscaled inclined walkable ramp collider: top surface passes cleanly through (0, 0, +0.06 m)
    # -> step-up at X=0 is <= 6 cm (<< 50 cm StepHeight) -> ZERO air wall, ZERO vault trigger!
    hyp = math.hypot(run, rise)
    pitch_deg = +math.degrees(math.atan2(rise, run))  # +34.02 deg
    ramp_len = hyp + 0.24
    cos_p = run / hyp
    sin_p = rise / hyp
    rcx_cm = round((run * 0.5 + 0.22 * sin_p) * 100.0)
    rcz_cm = round((rise * 0.5 + dz * 0.25 - 0.22 * cos_p) * 100.0)
    hcx_cm = round((run * 0.5 - 0.55 * sin_p) * 100.0)
    hcz_cm = round((rise * 0.5 + 0.55 * cos_p) * 100.0)
    colliders = [
        {"center": [rcx_cm, 0, rcz_cm],
         "size": [round(ramp_len * 100), 300, 44], "rot_deg": [0.0, round(pitch_deg, 2), 0.0]},
        {"center": [hcx_cm, -162, hcz_cm],
         "size": [round(ramp_len * 100), 18, 108], "rot_deg": [0.0, round(pitch_deg, 2), 0.0]},
        {"center": [hcx_cm, +162, hcz_cm],
         "size": [round(ramp_len * 100), 18, 108], "rot_deg": [0.0, round(pitch_deg, 2), 0.0]},
    ]
    return finalize_asset("SM_SM_TerraceStairs_West", bm, mats, colliders, uv_scale=1.6, nanite=False)


# =============================================================================
# 9. GEOTHERMAL ACID POOL WATER SURFACE & CRUST SKIRT (SM_SM_AcidPoolSurface)
# =============================================================================
def build_acid_pool_surface() -> dict:
    """Organic 14.2 x 13.0 m turquoise geothermal pool disc + encrusted yellow sulfur mineral shoreline ring."""
    clear_scene()
    bm = bmesh.new()
    mats = ["AcidWater", "SulfurCrust"]

    n_rad = 48
    n_rings = 8
    rx, ry = 6.2, 6.8
    rings = []
    center_v = bm.verts.new((0.0, 0.0, 0.0))
    # Organic irregular geothermal acid pool + natural jagged crusty mineral shelf
    for ri in range(1, n_rings + 1):
        frac = ri / n_rings
        row = []
        for ai in range(n_rad):
            ang = 2.0 * math.pi * ai / n_rad
            wob = 1.0 + 0.09 * math.sin(3 * ang + 0.6) + 0.06 * math.cos(5 * ang - 1.1) + 0.03 * math.sin(9 * ang + 2.2)
            r_eff = frac * wob
            px = math.cos(ang) * rx * r_eff
            py = math.sin(ang) * ry * r_eff
            if ri <= 5:
                pz = 0.0
            elif ri == 6:
                pz = 0.03 + 0.03 * math.sin(7 * ang)
            elif ri == 7:
                pz = 0.12 + 0.05 * math.cos(6 * ang + 1.0)
            else:
                pz = -0.24
            row.append(bm.verts.new((px, py, pz)))
        rings.append(row)
    for ai in range(n_rad):
        an = (ai + 1) % n_rad
        f = bm.faces.new((center_v, rings[0][ai], rings[0][an]))
        f.material_index = 0
        f.smooth = True
    for ri in range(n_rings - 1):
        mat_i = 0 if ri < 5 else 1  # Outer 2 rings = yellow mineral sulfur crust shelf!
        for ai in range(n_rad):
            an = (ai + 1) % n_rad
            f = bm.faces.new((rings[ri][ai], rings[ri + 1][ai], rings[ri + 1][an], rings[ri][an]))
            f.material_index = mat_i
            f.smooth = True

    return finalize_asset("SM_SM_AcidPoolSurface", bm, mats, colliders=[], uv_scale=2.5, nanite=False)


# =============================================================================
# CYCLES STUDIO QA RENDER OF ALL 8 ARCHITECTURAL MODULES
# =============================================================================
def render_arch_qa_plate(manifest: list[dict]):
    clear_scene()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    device_ok = False
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            enabled = 0
            for d in prefs.devices:
                if d.type == backend:
                    d.use = True
                    enabled += 1
                else:
                    d.use = False
            if enabled > 0:
                sc.cycles.device = "GPU"
                device_ok = True
                print(f"[SM-ARCH-CYCLES] GPU={backend} ({enabled} dev)", flush=True)
                break
        except Exception:
            pass
    if not device_ok:
        sc.cycles.device = "CPU"
        print("[SM-ARCH-CYCLES] Fallback CPU", flush=True)
    sc.cycles.samples = 24
    sc.cycles.max_bounces = 6
    sc.cycles.diffuse_bounces = 3
    sc.cycles.glossy_bounces = 3
    sc.cycles.use_denoising = True
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 768
    sc.view_settings.view_transform = "AgX"

    # World sky lighting
    w = bpy.data.worlds.new("QAWorld")
    sc.world = w
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.18, 0.22, 0.28, 1.0)
        bg.inputs["Strength"].default_value = 0.9

    # Sun key + cool fill
    sun_d = bpy.data.lights.new("Sun", "SUN")
    sun_d.energy = 3.8
    sun_d.angle = math.radians(2.5)
    sun_o = bpy.data.objects.new("Sun", sun_d)
    sun_o.rotation_euler = (math.radians(48), math.radians(15), math.radians(-38))
    sc.collection.objects.link(sun_o)

    # Assemble the full Site A scene in Blender at exact real-world layout coordinates!
    placements = [
        ("SM_SM_WorkGround_Terrain",        (0.0, 0.0, 0.0),      (0, 0, 0)),
        ("SM_SM_AcidPoolSurface",           (-3.0, -5.0, -1.55),  (0, 0, 0)),  # Note Blender Y = -UE Y
        ("SM_SM_CondenserPipeRig_Restored", (25.2, -6.5, 8.80),   (0, 0, 0)),
        ("SM_SM_KilnChargeBridge",          (11.4, -6.5, 8.80),   (0, 0, 0)),
        ("SM_SM_CrushingShed_Restored",     (11.2, +11.5, 3.40),  (0, 0, 0)),
        ("SM_SM_RetainingWall_4m",          (4.6, +2.0, 0.0),     (0, 0, 0)),
        ("SM_SM_RetainingWall_4m",          (4.6, -2.0, 0.0),     (0, 0, 0)),
        ("SM_SM_RetainingWall_4m",          (4.6, -6.0, 0.0),     (0, 0, 0)),
        ("SM_SM_RetainingWall_4m",          (4.6, -10.0, 0.0),    (0, 0, 0)),
        ("SM_SM_RetainingWall_4m",          (18.6, +10.0, 3.40),  (0, 0, 0)),
        ("SM_SM_RetainingWall_4m",          (18.6, +6.0, 3.40),   (0, 0, 0)),
        ("SM_SM_RetainingWall_4m",          (18.6, +2.0, 3.40),   (0, 0, 0)),
        ("SM_SM_RetainingWall_4m",          (18.6, -2.0, 3.40),   (0, 0, 0)),
        ("SM_SM_RetainingWall_4m",          (18.6, -6.0, 3.40),   (0, 0, 0)),
        ("SM_SM_RetainingWall_4m",          (18.6, -10.0, 3.40),  (0, 0, 0)),
        ("SM_SM_TerraceStairs",             (-1.8, -15.5, 0.0),   (0, 0, 0)),
    ]
    by_name = {m["name"]: m["fbx"] for m in manifest}
    for aname, loc, rot in placements:
        bpy.ops.import_scene.fbx(filepath=by_name[aname])
        for o in bpy.context.selected_objects:
            o.location = loc
            o.rotation_euler = rot

    # Save editable master .blend BEFORE rendering so it's always persisted!
    blend_out = OUT_DIR.parent / "SulfurMine_R1_ArchKit_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))

    # Camera looking North-East across all 3 tiers & acid pool
    cam_d = bpy.data.cameras.new("QACam")
    cam_d.lens = 30.0
    cam_o = bpy.data.objects.new("QACam", cam_d)
    cam_o.location = (-34.0, -28.0, 22.5)
    direction = Vector((8.0, -1.0, 4.0)) - cam_o.location
    cam_o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(cam_o)
    sc.camera = cam_o

    out_png = REV_DIR / "SulfurMine_R1_ArchKit_SiteA_CyclesQA.png"
    sc.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    print(f"[SM-ARCH-QA] Rendered {out_png} & saved {blend_out}", flush=True)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REV_DIR.mkdir(parents=True, exist_ok=True)
    manifest = [
        build_workground(),
        build_condenser_rig(ruined=False),
        build_condenser_rig(ruined=True),
        build_kiln_charge_bridge(),
        build_crushing_shed(ruined=False),
        build_crushing_shed(ruined=True),
        build_retaining_wall(),
        build_terrace_stairs(),
        build_terrace_stairs_west(),
        build_acid_pool_surface(),
    ]
    mf_path = OUT_DIR / "arch_kit_manifest.json"
    mf_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    render_arch_qa_plate(manifest)
    print(f"[SM-ARCH-DONE] Built {len(manifest)} FBX assets -> {mf_path}", flush=True)


if __name__ == "__main__":
    main()
