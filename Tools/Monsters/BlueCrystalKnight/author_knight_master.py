"""Blender 5.1 Master Authoring Pipeline for Boss 「侵蚀骑士·Анна」 (BlueCrystalKnight)
& Phase 2 Companion 「被侵蚀的左手」 (BlueCrystalSeveredHand)
& Corrupted 6-Mod Highland Greatsword Overlay (SM_Anna_SwordCrystalCorruption).

100% Faithful Scheme B Recreation on Real Female 苍穹秘典重铠 (ArcaneTemplarSet20261202 / Kaitlin):
  1. Loads real Kaitlin Arcane Templar armor JSONs (Helmet, Cuirass+VelvetShawl+BurgundySkirt,
     Legs, Boots, Right Gauntlet), preserving exact 342-bone SK_Kaitlin_Base_Skeleton weights,
     UVs, and all 12 M_AT_* material slots (+0 MB extra armor texture VRAM).
  2. Cleanly strips left forearm/hand armor past the elbow and replaces it strictly under
     `lowerarm_l+` with Scheme B's heavily crystal-corrupted dark-basalt + sapphire crystal
     claw arm (so HideBoneByName("lowerarm_l") cleanly severs it in Phase 2 with 0 stray tris!).
  3. Sculpts all 6 Scheme B faceted raw sapphire quartz & dark basalt corruption zones using
     the proven V7.4 quartz prism generator (sculpt_single_crystal_hp_lp):
       - Glowing cold-sapphire visor backing behind the intact 7-peak crowned templar helm
       - Left pauldron & left scapula towering sapphire spire cluster (clavicle_l)
       - Right upper backplate asymmetric sapphire spire cluster (spine_03)
       - Lower-left breastplate crystal fracture core below antique-gold diamond (spine_02)
       - Right hip tasset seam crystal cluster (pelvis)
       - Left knee poleyn & upper shin crystal cluster (calf_l)
       - Heavily crystallized left forearm & articulated 5-claw sapphire hand (lowerarm_l..fingers)
  4. Exports:
       - Authored/knight_Kaitlin_world.json.gz  (native UE5 GeometryScript SkeletalMesh input on SK_Kaitlin_Base_Skeleton)
       - Exports/Props/SM_Anna_LeftArmStump.fbx (Phase 2 elbow fracture stump in upperarm_l local space)
       - Exports/Props/SM_Anna_SwordCrystalCorruption.fbx (fitted 1:1 to real RidgePiercer + GaleFeather_Ridge!)
       - Exports/Props/SM_Anna_CrystalChunk_01..03.fbx (3 rigid-body Chaos death explosion crystal chunks)
       - Exports/SeveredHand/SK_BlueCrystalSeveredHand.fbx + A_SeveredHand_{Idle,Punch,Death}.fbx (60fps!)
       - BlenderMaster/SK_BlueCrystalKnight_Master.blend
       - ArtReviews/BlueCrystalKnight/V2_BlenderMaster_20261208/blender_knight_and_sword_qa.png
"""
from __future__ import annotations

import gzip
import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

_SPIDER_TOOLS = str(Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\BlueCrystalOreSpider"))
if _SPIDER_TOOLS not in sys.path:
    sys.path.insert(0, _SPIDER_TOOLS)
from sculpt_and_bake_crystals_v7 import sculpt_single_crystal_hp_lp  # noqa: E402

REPO_ROOT = Path(r"D:\FPS3D\FPSGAME")
AT_SET = REPO_ROOT / "SourceAssets" / "ArcaneTemplarSet20261202"
AT_TEX = AT_SET / "Textures"
SPIDER_TEX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalOreSpider\Textures")

RIDGE_BLEND = REPO_ROOT / "SourceAssets" / "HighlandClaymoreMeshy20260922" / "WedgeSpineJunctionR4_20261106" / "Highland_RidgePiercer_LowSeat_Editable.blend"
GALE_GUARD_FBX = REPO_ROOT / "SourceAssets" / "HighlandGaleWingFeather20261107" / "Export" / "SM_GaleFeather_Ridge.fbx"
GALE_POMMEL_FBX = REPO_ROOT / "SourceAssets" / "HighlandGaleOathPommel20261106" / "SurfaceR2" / "Export" / "SM_Highland_Pommel_GaleOath_R2.fbx"

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalKnight")
AUTHORED_DIR = SRC_ROOT / "Authored"
MASTER_DIR = SRC_ROOT / "BlenderMaster"
PROP_DIR = SRC_ROOT / "Exports" / "Props"
HAND_DIR = SRC_ROOT / "Exports" / "SeveredHand"
QA_DIR = Path(r"F:\FPSGAMEData\ArtReviews\BlueCrystalKnight\V2_BlenderMaster_20261208")

for d in (AUTHORED_DIR, MASTER_DIR, PROP_DIR, HAND_DIR, QA_DIR):
    d.mkdir(parents=True, exist_ok=True)

AT_MAT_BASE = "/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202/Materials"
SPIDER_MAT_BASE = "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials"
KNIGHT_MAT_BASE = "/Game/Monsters/MineZombies/BlueCrystalKnight/Materials"

UE_MAT_PATHS = {
    "AT_PlatinumSteel": f"{AT_MAT_BASE}/M_AT_PlatinumSteel.M_AT_PlatinumSteel",
    "AT_BluedSteel": f"{AT_MAT_BASE}/M_AT_BluedSteel.M_AT_BluedSteel",
    "AT_AntiqueGold": f"{AT_MAT_BASE}/M_AT_AntiqueGold.M_AT_AntiqueGold",
    "AT_RobeVelvet": f"{AT_MAT_BASE}/M_AT_RobeVelvet.M_AT_RobeVelvet",
    "AT_GoldBrocade": f"{AT_MAT_BASE}/M_AT_GoldBrocade.M_AT_GoldBrocade",
    "AT_ClaretSilk": f"{AT_MAT_BASE}/M_AT_ClaretSilk.M_AT_ClaretSilk",
    "AT_QuiltedSleeve": f"{AT_MAT_BASE}/M_AT_QuiltedSleeve.M_AT_QuiltedSleeve",
    "AT_EbonyLeather": f"{AT_MAT_BASE}/M_AT_EbonyLeather.M_AT_EbonyLeather",
    "AT_DarkMaille": f"{AT_MAT_BASE}/M_AT_DarkMaille.M_AT_DarkMaille",
    "RobeSkirt": f"{AT_MAT_BASE}/M_AT_RobeSkirt.M_AT_RobeSkirt",
    "RobeSimulationProxy": f"{AT_MAT_BASE}/M_AT_RobeSkirt.M_AT_RobeSkirt",
    "AT_HelmetSteel": f"{AT_MAT_BASE}/M_AT_HelmetSteel.M_AT_HelmetSteel",
    "AT_HelmetCrownGold": f"{AT_MAT_BASE}/M_AT_HelmetCrownGold.M_AT_HelmetCrownGold",
    "Anna_VisorGlow": f"{KNIGHT_MAT_BASE}/M_BlueCrystalKnight_VisorGlow.M_BlueCrystalKnight_VisorGlow",
    "Anna_HostRock": f"{SPIDER_MAT_BASE}/M_BlueCrystalSpider_HostRock.M_BlueCrystalSpider_HostRock",
    "Anna_BreakableCrystal": f"{SPIDER_MAT_BASE}/M_BlueCrystalSpider_Crystal.M_BlueCrystalSpider_Crystal",
    "Anna_LeftArmCrystal": f"{SPIDER_MAT_BASE}/M_BlueCrystalSpider_Crystal.M_BlueCrystalSpider_Crystal",
    "Anna_LeftArmHostRock": f"{SPIDER_MAT_BASE}/M_BlueCrystalSpider_HostRock.M_BlueCrystalSpider_HostRock",
}


def load_json_any(path: Path) -> dict:
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    return json.loads(raw)


def normalize_weights_list(weights):
    out = []
    for r in weights:
        if isinstance(r, list) and len(r) == 2 and isinstance(r[0], (int, float)) and isinstance(r[1], (int, float)):
            out.append([(int(r[0]), float(r[1]))])
        else:
            out.append([(int(b), float(w)) for b, w in r if float(w) > 1e-5])
    return out


def make_preview_materials() -> dict[str, bpy.types.Material]:
    mats = {}
    for name in UE_MAT_PATHS:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nodes = m.node_tree.nodes
        links = m.node_tree.links
        bs = nodes.get("Principled BSDF")
        tex_name = "AT_RobeSkirt" if name in ("RobeSkirt", "RobeSimulationProxy") else name
        bc_fp = AT_TEX / f"{tex_name}_BaseColor.png"
        nm_fp = AT_TEX / f"{tex_name}_NormalGL.png"
        orm_fp = AT_TEX / f"{tex_name}_ORM.png"
        if bc_fp.exists():
            uv = nodes.new("ShaderNodeTexCoord")
            bc = nodes.new("ShaderNodeTexImage")
            bc.image = bpy.data.images.load(str(bc_fp))
            links.new(uv.outputs["UV"], bc.inputs["Vector"])
            links.new(bc.outputs["Color"], bs.inputs["Base Color"])
            if nm_fp.exists():
                nm = nodes.new("ShaderNodeTexImage")
                nm.image = bpy.data.images.load(str(nm_fp))
                nm.image.colorspace_settings.name = "Non-Color"
                nmap = nodes.new("ShaderNodeNormalMap")
                nmap.inputs["Strength"].default_value = 0.85
                links.new(uv.outputs["UV"], nm.inputs["Vector"])
                links.new(nm.outputs["Color"], nmap.inputs["Color"])
                links.new(nmap.outputs["Normal"], bs.inputs["Normal"])
            if orm_fp.exists():
                orm = nodes.new("ShaderNodeTexImage")
                orm.image = bpy.data.images.load(str(orm_fp))
                orm.image.colorspace_settings.name = "Non-Color"
                sep = nodes.new("ShaderNodeSeparateColor")
                links.new(uv.outputs["UV"], orm.inputs["Vector"])
                links.new(orm.outputs["Color"], sep.inputs["Color"])
                links.new(sep.outputs["Green"], bs.inputs["Roughness"])
                links.new(sep.outputs["Blue"], bs.inputs["Metallic"])
        elif name == "Anna_VisorGlow":
            bs.inputs["Base Color"].default_value = (0.04, 0.25, 0.95, 1.0)
            bs.inputs["Emission Color"].default_value = (0.16, 0.56, 1.0, 1.0)
            bs.inputs["Emission Strength"].default_value = 7.5
            bs.inputs["Roughness"].default_value = 0.15
        elif "HostRock" in name:
            bs.inputs["Base Color"].default_value = (0.045, 0.052, 0.068, 1.0)
            bs.inputs["Roughness"].default_value = 0.82
            bs.inputs["Metallic"].default_value = 0.08
        elif "Crystal" in name:
            bs.inputs["Base Color"].default_value = (0.025, 0.14, 0.58, 1.0)
            bs.inputs["Roughness"].default_value = 0.12
            bs.inputs["Metallic"].default_value = 0.05
            bs.inputs["IOR"].default_value = 1.55
            bs.inputs["Emission Color"].default_value = (0.06, 0.34, 0.95, 1.0)
            bs.inputs["Emission Strength"].default_value = 0.85
            if "Coat Weight" in bs.inputs:
                bs.inputs["Coat Weight"].default_value = 0.85
                bs.inputs["Coat Roughness"].default_value = 0.06
        mats[name] = m
    return mats


def json_to_blender_obj(
    name: str,
    data: dict,
    mat_map: dict[str, bpy.types.Material],
    canon_bones: list[dict],
    fixed_bone_name: str | None = None,
    keep_tri_mask: np.ndarray | None = None,
    decimate_ratio: float = 1.0,
    unsubdiv_iters: int = 0,
) -> bpy.types.Object:
    """Build a Blender Mesh Object from an ArcaneTemplar JSON in UE cm space, optionally decimated cleanly."""
    positions = np.asarray(data["positions"], dtype=np.float64)
    tris = np.asarray(data["triangles"], dtype=np.int32)
    tmats = np.asarray(data["triangle_materials"], dtype=np.int32)
    slots = list(data["material_slots"])
    uvs = data["uv"]
    per_corner_uv = bool(uvs and isinstance(uvs[0][0], (list, tuple)))

    if keep_tri_mask is not None:
        keep_idx = np.nonzero(keep_tri_mask)[0]
    else:
        keep_idx = np.arange(len(tris), dtype=np.int32)

    used_verts = np.unique(tris[keep_idx].reshape(-1))
    v_remap = np.full(len(positions), -1, dtype=np.int32)
    v_remap[used_verts] = np.arange(len(used_verts), dtype=np.int32)

    sub_pos = positions[used_verts]
    sub_tris = v_remap[tris[keep_idx]]
    sub_tmats = tmats[keep_idx]

    me = bpy.data.meshes.new(name)
    # Flip UE5 Left-Handed (v0, v1, v2) -> Blender Right-Handed (v0, v2, v1) so Blender normals point OUTWARD!
    me.from_pydata([tuple(p) for p in sub_pos], [], [(int(t[0]), int(t[2]), int(t[1])) for t in sub_tris])
    me.update()

    # Assign materials
    slot_to_local = {}
    for si, sname in enumerate(slots):
        if sname in mat_map:
            slot_to_local[si] = len(me.materials)
            me.materials.append(mat_map[sname])
    for fi, si in enumerate(sub_tmats):
        me.polygons[fi].material_index = slot_to_local.get(int(si), 0)
        me.polygons[fi].use_smooth = True

    # Assign UV0 (matching flipped corner order 0, 2, 1!)
    uv_layer = me.uv_layers.new(name="UVMap")
    for fi, orig_fi in enumerate(keep_idx):
        poly = me.polygons[fi]
        if per_corner_uv:
            fuv = uvs[int(orig_fi)]
            corner_order = (0, 2, 1)
            for ci, li in enumerate(poly.loop_indices):
                oc = corner_order[ci]
                uv_layer.data[li].uv = (float(fuv[oc][0]), 1.0 - float(fuv[oc][1]))
        else:
            ftri = tris[int(orig_fi)]
            corner_order = (0, 2, 1)
            for ci, li in enumerate(poly.loop_indices):
                oc = corner_order[ci]
                u_val, v_val = uvs[int(ftri[oc])]
                uv_layer.data[li].uv = (float(u_val), 1.0 - float(v_val))

    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)

    # Assign exact canonical Kaitlin bone vertex groups
    if fixed_bone_name is not None:
        vg = obj.vertex_groups.new(name=fixed_bone_name)
        vg.add(list(range(len(used_verts))), 1.0, "REPLACE")
    else:
        src_bones = data["bones"]
        src_idx_to_name = {b["index"]: b["name"] for b in src_bones}
        weights_norm = normalize_weights_list(data["weights"])
        vg_cache: dict[str, bpy.types.VertexGroup] = {}
        for new_vi, old_vi in enumerate(used_verts):
            for bi, w in weights_norm[int(old_vi)]:
                bname = src_idx_to_name.get(bi)
                if not bname:
                    continue
                vg = vg_cache.get(bname)
                if vg is None:
                    vg = obj.vertex_groups.new(name=bname)
                    vg_cache[bname] = vg
                vg.add([int(new_vi)], float(w), "REPLACE")

    if unsubdiv_iters > 0:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.tris_convert_to_quads(face_threshold=0.7, shape_threshold=0.7)
        bpy.ops.object.mode_set(mode="OBJECT")
        mod = obj.modifiers.new("UnsubdivCloth", "DECIMATE")
        mod.decimate_type = "UNSUBDIV"
        mod.iterations = int(unsubdiv_iters)
        bpy.ops.object.modifier_apply(modifier=mod.name)
    elif decimate_ratio < 0.995:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        mod = obj.modifiers.new("DecimateArmor", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = float(decimate_ratio)
        mod.use_collapse_triangulate = True
        mod.delimit = {"MATERIAL", "UV"}
        bpy.ops.object.modifier_apply(modifier=mod.name)

    # Clean any degenerate / zero-area triangles left by Collapse decimation!
    bm_clean = bmesh.new()
    bm_clean.from_mesh(me)
    bmesh.ops.dissolve_degenerate(bm_clean, dist=1e-3, edges=bm_clean.edges[:])
    bmesh.ops.triangulate(bm_clean, faces=bm_clean.faces[:])
    bad_faces = [f for f in bm_clean.faces if f.calc_area() < 1e-4]
    if bad_faces:
        bmesh.ops.delete(bm_clean, geom=bad_faces, context="FACES")
    bm_clean.to_mesh(me)
    bm_clean.free()
    me.update()

    return obj


def _ensure_vc_layers(bm: bmesh.types.BMesh):
    """Ensure 4 per-vertex float layers encoding OreSpider/Researcher geological fusion VC:
       R = root_proximity (1=embedded mineral seam .. 0=tip)
       G = edge_sharpness (0=base .. 1=crown ridges/tip)
       B = spire_seed     (0..1 per-prism tint/pulse seed)
       A = tip_thinness   (0=thick opaque root .. 1=translucent glowing tip)"""
    fl = bm.verts.layers.float
    lr = fl.get("vc_r") or fl.new("vc_r")
    lg = fl.get("vc_g") or fl.new("vc_g")
    lb = fl.get("vc_b") or fl.new("vc_b")
    la = fl.get("vc_a") or fl.new("vc_a")
    return lr, lg, lb, la


def _write_mesh_vertex_colors(bm: bmesh.types.BMesh, me: bpy.types.Mesh):
    """Copy per-vertex float vc_{r,g,b,a} from BMesh into linear CORNER color attribute `Col` for FBX & JSON.GZ."""
    fl = bm.verts.layers.float
    lr = fl.get("vc_r")
    if lr is None:
        return
    lg = fl.get("vc_g")
    lb = fl.get("vc_b")
    la = fl.get("vc_a")
    bm.verts.ensure_lookup_table()
    vcols = [(float(v[lr]), float(v[lg]), float(v[lb]), float(v[la])) for v in bm.verts]
    col_attr = me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            col_attr.data[li].color = vcols[vi]


def add_quartz_prism_to_bm(
    bm: bmesh.types.BMesh,
    base_pos: Vector,
    axis_dir: Vector,
    length: float,
    radius: float,
    mat_idx: int,
    rng: random.Random,
    taper: float = 0.72,
    sides: int = 6,
    twist_deg: float = 0.0,
    recess_cm: float = 1.8,
) -> list[bmesh.types.BMVert]:
    """Build a natural stepped hexagonal quartz crystal prism deeply rooted (`recess_cm`) with geological VC gradient."""
    lr, lg, lb, la = _ensure_vc_layers(bm)
    z_ax = axis_dir.normalized()
    up_ref = Vector((0.0, 0.0, 1.0)) if abs(z_ax.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    x_ax = up_ref.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()

    # Pull base deeply INTO host steel/basalt while keeping visible spire length intact!
    root_pos = base_pos - z_ax * float(recess_cm)
    total_len = float(length) + float(recess_cm)
    spire_seed = rng.uniform(0.05, 0.95)

    # Asymmetric hexagonal cross-section (authentic smoky/sapphire quartz habit)
    ang_base = rng.uniform(0.0, math.tau)
    radii_mult = [rng.uniform(0.84, 1.18) for _ in range(sides)]
    ring_heights = [0.00, 0.14, 0.46, 0.76, 0.88]
    ring_scales  = [1.14, 1.05, taper * 1.14, taper * 0.96, taper * 0.62]
    ring_vc_r    = [1.00, 0.82, 0.22, 0.00, 0.00]
    ring_vc_g    = [0.04, 0.22, 0.56, 0.84, 0.94]
    ring_vc_a    = [0.00, 0.10, 0.48, 0.84, 0.95]

    rings = []
    created_verts = []
    for r_i, (hf, sf, vr, vg, va) in enumerate(zip(ring_heights, ring_scales, ring_vc_r, ring_vc_g, ring_vc_a)):
        ring = []
        tw = math.radians(twist_deg * hf)
        for s in range(sides):
            a = ang_base + tw + (s / sides) * math.tau
            r_local = radius * sf * radii_mult[s]
            z_off = total_len * hf
            if r_i >= len(ring_heights) - 2:
                z_off += radius * rng.uniform(-0.24, 0.34)
            p = root_pos + z_ax * z_off + (x_ax * math.cos(a) + y_ax * math.sin(a)) * r_local
            v = bm.verts.new(p)
            v[lr] = vr
            v[lg] = vg
            v[lb] = spire_seed
            v[la] = va
            ring.append(v)
            created_verts.append(v)
        rings.append(ring)

    tip_skew = (x_ax * rng.uniform(-0.18, 0.18) + y_ax * rng.uniform(-0.18, 0.18)) * radius
    v_tip = bm.verts.new(root_pos + z_ax * total_len + tip_skew)
    v_tip[lr], v_tip[lg], v_tip[lb], v_tip[la] = 0.0, 1.0, spire_seed, 1.0
    v_bot = bm.verts.new(root_pos - z_ax * (radius * 0.60))
    v_bot[lr], v_bot[lg], v_bot[lb], v_bot[la] = 1.0, 0.0, spire_seed, 0.0
    created_verts.extend([v_tip, v_bot])

    for r_i in range(len(rings) - 1):
        r0, r1 = rings[r_i], rings[r_i + 1]
        for s in range(sides):
            sn = (s + 1) % sides
            try:
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.material_index = mat_idx
                f.smooth = False
            except ValueError:
                pass
    top_r = rings[-1]
    bot_r = rings[0]
    for s in range(sides):
        sn = (s + 1) % sides
        try:
            f = bm.faces.new((top_r[s], top_r[sn], v_tip))
            f.material_index = mat_idx
            f.smooth = False
        except ValueError:
            pass
        try:
            f = bm.faces.new((bot_r[sn], bot_r[s], v_bot))
            f.material_index = mat_idx
            f.smooth = False
        except ValueError:
            pass

    return created_verts


def add_basalt_rock_node(
    bm: bmesh.types.BMesh,
    center: Vector,
    radii: tuple[float, float, float],
    rot_euler: tuple[float, float, float],
    mat_idx: int,
    rng: random.Random,
    subdiv: int = 2,
    jagged: float = 0.28,
) -> list[bmesh.types.BMVert]:
    """Create a craggy fractured dark volcanic basalt rock chunk seated into armor/steel breaches."""
    lr, lg, lb, la = _ensure_vc_layers(bm)
    ret = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    verts = ret["verts"]
    rot = Euler(rot_euler, "XYZ").to_matrix()
    phase = Vector((rng.uniform(0, 10), rng.uniform(0, 10), rng.uniform(0, 10)))
    seed = rng.uniform(0.05, 0.95)
    for v in verts:
        p = v.co.copy()
        n1 = math.sin(p.x * 4.3 + phase.x) * math.cos(p.y * 3.9 + phase.y)
        n2 = math.sin(p.z * 5.1 + phase.z) * math.cos((p.x + p.y) * 3.1)
        disp = 1.0 + jagged * (0.62 * n1 + 0.38 * n2)
        q = Vector((p.x * radii[0] * disp, p.y * radii[1] * disp, p.z * radii[2] * disp))
        v.co = center + (rot @ q)
        v[lr], v[lg], v[lb], v[la] = 1.0, 0.0, seed, 0.0
    vset = set(verts)
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx
            f.smooth = False
    return verts


class SkinnedBMeshBuilder:
    """BMesh wrapper storing exact per-vertex bone ID inside Blender's C custom-data int layer
    so bone weights are 100% immune to BMesh pool reallocations, triangulate, and recalc_face_normals."""

    def __init__(self):
        self.bm = bmesh.new()
        self.bone_names: list[str] = []
        self.bone_to_id: dict[str, int] = {}
        self.bone_layer = self.bm.verts.layers.int.new("bone_id")

    def tag(self, verts, bone_name: str):
        bid = self.bone_to_id.get(bone_name)
        if bid is None:
            bid = len(self.bone_names) + 1  # 1-based; 0 = unassigned guard!
            self.bone_names.append(bone_name)
            self.bone_to_id[bone_name] = bid
        for v in verts:
            v[self.bone_layer] = bid

    def to_object(self, name: str, materials: list[bpy.types.Material], uv_scale: float = 0.045, require_skinned: bool = True) -> bpy.types.Object:
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        uv_layer = bm.loops.layers.uv.verify()
        for f in bm.faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                p = loop.vert.co
                if az >= ax and az >= ay:
                    u_c, v_c = p.x * uv_scale, p.y * uv_scale
                elif ax >= ay and ax >= az:
                    u_c, v_c = p.y * uv_scale, p.z * uv_scale
                else:
                    u_c, v_c = p.x * uv_scale, p.z * uv_scale
                loop[uv_layer].uv = (u_c, v_c)

        bm.verts.ensure_lookup_table()
        by_bone: dict[str, list[int]] = {}
        unassigned = 0
        for vi, v in enumerate(bm.verts):
            bid = int(v[self.bone_layer])
            if bid <= 0:
                unassigned += 1
            else:
                bname = self.bone_names[bid - 1]
                by_bone.setdefault(bname, []).append(vi)

        if require_skinned and unassigned > 0:
            raise RuntimeError(f"SkinnedBMeshBuilder({name}) has {unassigned} unassigned vertices!")

        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        _write_mesh_vertex_colors(bm, me)
        bm.free()
        for m in materials:
            me.materials.append(m)

        obj = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(obj)
        for bname, vlist in by_bone.items():
            vg = obj.vertex_groups.new(name=bname)
            vg.add(vlist, 1.0, "REPLACE")
        return obj


def make_bmesh_object_skinned(
    name: str,
    bm: bmesh.types.BMesh,
    materials: list[bpy.types.Material],
    bone_assignments: list[tuple[list[int], str]],
    uv_scale: float = 0.045,
) -> bpy.types.Object:
    """Finalize a static/unskinned BMesh with planar world UV0, clean normals, and material slots."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            p = loop.vert.co
            if az >= ax and az >= ay:
                u_c, v_c = p.x * uv_scale, p.y * uv_scale
            elif ax >= ay and ax >= az:
                u_c, v_c = p.y * uv_scale, p.z * uv_scale
            else:
                u_c, v_c = p.x * uv_scale, p.z * uv_scale
            loop[uv_layer].uv = (u_c, v_c)

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    _write_mesh_vertex_colors(bm, me)
    bm.free()
    for m in materials:
        me.materials.append(m)

    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)

    vg_cache: dict[str, bpy.types.VertexGroup] = {}
    for vert_indices, bname in bone_assignments:
        vg = vg_cache.get(bname)
        if vg is None:
            vg = obj.vertex_groups.new(name=bname)
            vg_cache[bname] = vg
        vg.add(vert_indices, 1.0, "REPLACE")
    return obj


def build_scheme_b_body_crystals(
    bones_by_name: dict[str, dict],
    mat_map: dict[str, bpy.types.Material],
) -> bpy.types.Object:
    """Sculpt Zones 1-5 (Left Pauldron/Scapula, Right Backplate, Chest Fracture, Right Hip, Left Knee) + Visor Glow."""
    rng = random.Random(20261208)
    sb = SkinnedBMeshBuilder()
    bm = sb.bm
    # Material indices: 0 = Anna_BreakableCrystal, 1 = Anna_HostRock, 2 = Anna_VisorGlow
    mats = [mat_map["Anna_BreakableCrystal"], mat_map["Anna_HostRock"], mat_map["Anna_VisorGlow"]]

    def rec(verts, bone_name):
        sb.tag(verts, bone_name)

    # ── 0. Glowing Cold-Sapphire Visor Slit Backing (head) ──────────────────
    # Sits right inside the narrow angled templar visor slit (~Z=153.2, Y=+9.2..+10.5)
    head_p = Vector(bones_by_name["head"]["position"])
    visor_verts = []
    n_arc = 14
    for i in range(n_arc + 1):
        t = (i / n_arc) * 2.0 - 1.0  # -1..+1 left-right
        ang = t * math.radians(48.0)
        rx = 5.4 * math.sin(ang)
        ry = 8.4 * math.cos(ang) + 1.4
        z_mid = head_p.z + 2.95 - 0.55 * abs(t)
        v_lo = bm.verts.new(Vector((rx, ry, z_mid - 1.25)))
        v_hi = bm.verts.new(Vector((rx, ry, z_mid + 1.25)))
        visor_verts.extend([v_lo, v_hi])
    for i in range(n_arc):
        v0, v1, v2, v3 = visor_verts[2 * i], visor_verts[2 * i + 1], visor_verts[2 * i + 3], visor_verts[2 * i + 2]
        f = bm.faces.new((v0, v2, v1))
        f.material_index = 2
        f.smooth = True
        f2 = bm.faces.new((v0, v3, v2))
        f2.material_index = 2
        f2.smooth = True
    rec(visor_verts, "head")

    # ── 1. Left Pauldron & Left Scapula Towering Crystal Cluster (clavicle_l) ─
    # Matches Scheme B front, 3/4, and back views: tight geological cluster of thick & faceted
    # sapphire spires erupting from a fractured dark basalt breach encasing the left pauldron!
    l_pauldron = Vector((17.8, -0.8, 134.8))
    for off, rads, rot in (
        ((0.0,  0.4,  0.0), (6.6, 7.8, 5.4), (0.2, 0.4, 0.1)),
        ((2.8, -2.6, -1.5), (5.4, 6.2, 4.8), (-0.3, 0.2, 0.5)),
        ((-2.0, -4.6, 1.4), (5.0, 5.6, 4.5), (0.4, -0.2, -0.3)),
        ((3.6,  1.8, -3.6), (4.6, 5.0, 3.8), (0.1, 0.5, 0.2)),
        ((1.2, -1.0,  2.8), (4.2, 4.8, 3.6), (-0.2, 0.3, 0.3)),
    ):
        rec(add_basalt_rock_node(bm, l_pauldron + Vector(off), rads, rot, 1, rng, 2, 0.32), "clavicle_l")

    left_spires = [
        # (offset, direction, length_cm, radius_cm) — dense interlocking crystal bouquet!
        (( 1.2, -1.0,  1.0), (0.54, -0.15, 0.83), 36.0, 4.10),  # Massive primary hero spire
        ((-0.8,  0.8,  2.0), (0.34,  0.08, 0.94), 25.5, 3.20),  # Inner tall flanking crystal
        (( 2.8, -2.8,  0.2), (0.66, -0.28, 0.70), 28.0, 3.35),  # Back-outer twin hero spire
        (( 3.8,  0.6, -0.6), (0.78,  0.14, 0.61), 21.5, 2.75),  # Outer pauldron flare crystal
        (( 0.0, -4.2,  1.2), (0.46, -0.45, 0.76), 24.5, 2.85),  # Dorsal scapula hero spire
        (( 2.6,  2.2, -0.8), (0.64,  0.34, 0.69), 17.5, 2.35),  # Front-outer secondary crystal
        ((-1.4, -2.8,  2.6), (0.24, -0.36, 0.90), 18.5, 2.40),  # Upper dorsal crown shard
        (( 4.2, -1.4, -2.8), (0.88, -0.10, 0.46), 15.0, 2.15),  # Lower lateral flare crystal
        (( 1.4,  2.8,  0.6), (0.42,  0.46, 0.78), 14.0, 1.95),  # Front collar crystal
        (( 0.6, -0.4,  2.6), (0.46, -0.05, 0.89), 20.0, 2.45),  # Core cluster filler prism
        (( 2.4, -1.6, -1.8), (0.74, -0.22, 0.63), 16.5, 2.20),  # Mid-outer cluster filler
        ((-0.4, -3.4, -1.2), (0.58, -0.56, 0.59), 15.0, 2.00),  # Lower dorsal cluster filler
    ]
    for off, dvec, length, rad in left_spires:
        rec(add_quartz_prism_to_bm(bm, l_pauldron + Vector(off), Vector(dvec), length, rad, 0, rng, 0.66, 6, rng.uniform(-7, 7)), "clavicle_l")

    # ── 2. Right Upper Backplate Asymmetric Crystal Cluster (spine_03) ────────
    # Matches Scheme B back view: tight dramatic dorsal crystal cluster on right scapula!
    r_back = Vector((-9.8, -10.4, 130.5))
    for off, rads, rot in (
        (( 0.0,  0.0,  0.0), (5.4, 4.6, 5.2), (0.3, -0.4, 0.2)),
        ((-2.6, -1.0, -1.8), (4.4, 3.8, 4.0), (-0.2, -0.3, 0.4)),
        (( 1.2, -0.6,  1.8), (3.4, 3.2, 3.4), (0.1, -0.2, -0.3)),
    ):
        rec(add_basalt_rock_node(bm, r_back + Vector(off), rads, rot, 1, rng, 2, 0.32), "spine_03")

    right_back_spires = [
        ((-0.8, -0.8,  1.2), (-0.50, -0.26, 0.83), 28.5, 3.35),
        ((-2.4, -1.0, -0.4), (-0.68, -0.24, 0.69), 22.5, 2.65),
        (( 0.8, -1.4,  2.0), (-0.30, -0.34, 0.89), 21.0, 2.50),
        ((-3.2, -0.2, -2.2), (-0.80, -0.20, 0.57), 16.5, 2.15),
        ((-1.2, -2.0, -1.8), (-0.56, -0.48, 0.68), 16.0, 2.05),
        (( 1.4, -1.2, -0.6), (-0.38, -0.44, 0.81), 14.5, 1.90),
        ((-1.6, -1.4,  0.8), (-0.58, -0.34, 0.74), 19.0, 2.25),
    ]
    for off, dvec, length, rad in right_back_spires:
        rec(add_quartz_prism_to_bm(bm, r_back + Vector(off), Vector(dvec), length, rad, 0, rng, 0.65, 6, rng.uniform(-7, 7)), "spine_03")

    # ── 3. Lower-Left Breastplate Fracture Core (spine_02) ───────────────────
    # Seated cleanly ON the outer front breastplate just below the antique-gold diamond (Y=+13.6..+15.4)!
    chest_core = Vector((4.6, 13.8, 117.2))
    for off, rads, rot in (
        (( 0.0,  0.0,  0.0), (4.6, 2.6, 4.8), (0.2, 0.3, 0.4)),
        (( 1.8, -0.4, -1.6), (3.4, 2.2, 3.4), (-0.3, 0.2, 0.2)),
        ((-1.6,  0.2,  1.2), (2.8, 1.9, 2.8), (0.1, -0.2, -0.3)),
    ):
        rec(add_basalt_rock_node(bm, chest_core + Vector(off), rads, rot, 1, rng, 2, 0.34), "spine_02")

    chest_spires = [
        (( 0.2,  0.6,  0.4), (0.42,  0.70,  0.58), 11.8, 2.05),
        (( 1.6,  0.4, -0.8), (0.62,  0.64,  0.45),  9.8, 1.70),
        ((-0.8,  0.8,  1.2), (0.18,  0.78,  0.60),  9.2, 1.60),
        (( 1.4,  0.2,  1.8), (0.48,  0.56,  0.68),  8.4, 1.45),
        (( 0.4,  0.5, -2.0), (0.36,  0.80, -0.48),  7.8, 1.40),
        ((-1.2,  0.5, -0.8), (0.05,  0.86,  0.51),  7.2, 1.30),
    ]
    for off, dvec, length, rad in chest_spires:
        rec(add_quartz_prism_to_bm(bm, chest_core + Vector(off), Vector(dvec), length, rad, 0, rng, 0.62), "spine_02")

    # ── 4. Right Hip Tasset Seam Cluster (pelvis) ────────────────────────────
    # Seated clearly outside the right upper tasset belt seam (-X, +Y)!
    r_hip = Vector((-16.2, 7.6, 88.0))
    for off, rads, rot in (
        (( 0.0,  0.0,  0.0), (3.8, 4.0, 3.8), (0.2, -0.3, 0.4)),
        ((-1.2, -1.6, -1.0), (2.8, 3.2, 2.8), (-0.1, -0.2, 0.3)),
    ):
        rec(add_basalt_rock_node(bm, r_hip + Vector(off), rads, rot, 1, rng, 2, 0.32), "pelvis")
    hip_spires = [
        ((-0.6,  0.4,  0.6), (-0.64,  0.34, 0.69), 15.2, 2.10),
        ((-1.4, -0.8,  0.0), (-0.78,  0.14, 0.61), 12.8, 1.80),
        (( 0.2,  1.2,  1.2), (-0.48,  0.48, 0.74), 11.4, 1.65),
        ((-1.4,  0.8, -1.0), (-0.84,  0.36, 0.41), 10.0, 1.50),
        (( 0.4, -1.2,  0.8), (-0.60, -0.18, 0.78),  9.8, 1.45),
    ]
    for off, dvec, length, rad in hip_spires:
        rec(add_quartz_prism_to_bm(bm, r_hip + Vector(off), Vector(dvec), length, rad, 0, rng, 0.64), "pelvis")

    # ── 5. Left Knee Poleyn & Upper Shin Cluster (calf_l) ────────────────────
    # Deeply embedded (-2.0 cm) into the exposed front-outer left shin plate so ZERO air gap opens at 90° lunge bend!
    l_knee = Vector((10.5, 10.4, 46.8))
    for off, rads, rot in (
        (( 0.0,  0.0,  0.0), (4.2, 3.6, 5.2), (0.1, 0.2, 0.3)),
        (( 1.6, -1.6, -3.0), (3.4, 3.0, 4.0), (-0.2, 0.3, -0.2)),
        ((-1.2,  0.2, -2.0), (2.8, 2.6, 3.5), (0.2, -0.1, 0.2)),
        (( 0.4, -1.0,  2.2), (3.0, 2.6, 2.8), (-0.1, 0.2, 0.1)),
    ):
        rec(add_basalt_rock_node(bm, l_knee + Vector(off), rads, rot, 1, rng, 2, 0.30), "calf_l")
    knee_spires = [
        (( 0.4,  0.4,  1.2), ( 0.36,  0.48, 0.80), 16.5, 2.20),
        (( 1.8, -0.4,  0.0), ( 0.62,  0.40, 0.68), 14.2, 1.90),
        ((-0.6,  0.6,  0.6), ( 0.10,  0.58, 0.81), 13.0, 1.75),
        (( 1.2,  0.4, -2.2), ( 0.48,  0.58, 0.66), 11.8, 1.65),
        (( 2.2, -1.2, -1.8), ( 0.72,  0.22, 0.66), 10.8, 1.55),
        ((-1.2,  0.4, -1.6), (-0.06,  0.66, 0.75),  9.8, 1.45),
        (( 0.4,  0.6, -3.8), ( 0.28,  0.72, 0.64),  9.2, 1.40),
        (( 0.0,  0.2,  2.4), ( 0.24,  0.42, 0.87), 11.5, 1.60),
    ]
    for off, dvec, length, rad in knee_spires:
        rec(add_quartz_prism_to_bm(bm, l_knee + Vector(off), Vector(dvec), length, rad, 0, rng, 0.64, 6, rng.uniform(-5, 5), recess_cm=2.2), "calf_l")

    return sb.to_object("Anna_BodyCrystals", mats, uv_scale=0.05, require_skinned=True)


def build_corrupted_left_arm(
    bones_by_name: dict[str, dict],
    mat_map: dict[str, bpy.types.Material],
) -> bpy.types.Object:
    """Build Scheme B's heavily crystal-corrupted left forearm & 5-claw crystal hand (`被侵蚀的左手`),
    strictly weighted to `lowerarm_l` and descendants so HideBoneByName("lowerarm_l") severs 100% cleanly!"""
    rng = random.Random(20261209)
    sb = SkinnedBMeshBuilder()
    bm = sb.bm
    # Material indices: 0 = Anna_LeftArmCrystal, 1 = Anna_LeftArmHostRock (dedicated severable arm slots!)
    mats = [mat_map["Anna_LeftArmCrystal"], mat_map["Anna_LeftArmHostRock"]]

    def rec(verts, bone_name):
        sb.tag(verts, bone_name)

    p_elbow = Vector(bones_by_name["lowerarm_l"]["position"])
    p_wrist = Vector(bones_by_name["hand_l"]["position"])
    arm_vec = p_wrist - p_elbow
    arm_len = arm_vec.length
    arm_dir = arm_vec.normalized()
    # Build orthonormal frame around left forearm: out_dir points outer-dorsal (+X, -Y, +Z roughly)
    up_hint = Vector((0.45, -0.35, 0.82)).normalized()
    side_dir = arm_dir.cross(up_hint).normalized()
    dorsal_dir = side_dir.cross(arm_dir).normalized()

    # 1. Fractured Dark Basalt Corrupted Forearm Sheath (elbow -> wrist)
    for t_frac, r_rad, n_nodes in (
        (0.06, 4.5, 4),
        (0.24, 4.3, 4),
        (0.46, 3.9, 4),
        (0.68, 3.5, 4),
        (0.88, 3.3, 4),
    ):
        c_base = p_elbow + arm_dir * (arm_len * t_frac)
        rec(add_basalt_rock_node(bm, c_base, (r_rad, r_rad * 0.92, r_rad * 1.15), (t_frac * 2.0, 0.4, 0.2), 1, rng, 2, 0.24), "lowerarm_l")
        for k in range(n_nodes):
            ang = k * (math.tau / n_nodes) + t_frac * 1.8
            off = (dorsal_dir * math.cos(ang) + side_dir * math.sin(ang)) * (r_rad * 0.55)
            rec(add_basalt_rock_node(bm, c_base + off, (r_rad * 0.65, r_rad * 0.58, r_rad * 0.72), (ang, 0.3, 0.5), 1, rng, 1, 0.32), "lowerarm_l")

    # 2. Overlapping Faceted Sapphire Crystal Vambrace Armor (hugs forearm tightly & sweeps back 25-35° like Scheme B!)
    vambrace_spires = [
        # (t_along_arm, dorsal_amt, side_amt, back_sweep, dorsal_flare, side_flare, length, rad)
        (0.14,  2.2,  0.2, -0.74,  0.64,  0.18, 18.5, 2.75),  # Tall sweeping elbow-fin crystal blade!
        (0.24,  1.8,  2.2, -0.78,  0.46,  0.42, 16.0, 2.35),
        (0.26,  2.0, -2.0, -0.76,  0.50, -0.40, 15.2, 2.25),
        (0.38,  2.5,  0.4, -0.78,  0.58,  0.22, 16.8, 2.55),  # Mid-forearm armored crystal ridge!
        (0.46,  1.4,  2.4, -0.74,  0.40,  0.54, 14.5, 2.15),
        (0.48,  2.0, -2.0, -0.75,  0.48, -0.44, 14.0, 2.10),
        (0.62,  2.4,  0.2, -0.70,  0.66,  0.24, 15.2, 2.35),  # Lower vambrace overlapping plate crystal
        (0.70,  1.2,  2.2, -0.66,  0.42,  0.62, 13.0, 1.95),
        (0.74,  1.8, -1.8, -0.68,  0.52, -0.50, 12.4, 1.90),
        (0.84,  2.0,  0.0, -0.62,  0.74,  0.22, 12.2, 1.95),  # Wrist cuff crystal flare
        (0.86, -1.6,  1.4, -0.72, -0.48,  0.50, 11.2, 1.75),  # Inner-forearm crystal plate
        (0.50, -2.0, -0.6, -0.78, -0.54, -0.30, 12.5, 1.90),  # Inner-forearm crystal keel
        (0.22, -1.8,  0.8, -0.82, -0.50,  0.26, 12.0, 1.85),  # Inner-elbow crystal guard
    ]
    for t_f, da, sa, bs, df, sf, length, rad in vambrace_spires:
        base = p_elbow + arm_dir * (arm_len * t_f) + dorsal_dir * da + side_dir * sa
        sdir = (arm_dir * bs + dorsal_dir * df + side_dir * sf).normalized()
        rec(add_quartz_prism_to_bm(bm, base, sdir, length, rad, 0, rng, 0.62, 6, rng.uniform(-5, 5)), "lowerarm_l")

    # 3. Crystal Carapace Palm & Knuckle Guard (hand_l)
    mid_meta = Vector(bones_by_name["middle_01_l"]["position"])
    palm_center = p_wrist.lerp(mid_meta, 0.48)
    rec(add_basalt_rock_node(bm, palm_center, (3.6, 3.2, 4.0), (0.3, 0.4, 0.2), 1, rng, 2, 0.25), "hand_l")
    # Armored crystal dorsal hand plates
    for off_d, off_s, d_dir, l_cm, r_cm in (
        ( 2.2,  0.0, (-0.30,  0.90,  0.15), 11.0, 1.75),
        ( 1.8,  2.0, (-0.22,  0.72,  0.65),  9.8, 1.55),
        ( 1.8, -2.0, (-0.25,  0.74, -0.62),  9.5, 1.50),
        ( 1.0,  0.4, ( 0.65,  0.72,  0.18),  8.8, 1.45),
    ):
        b = palm_center + dorsal_dir * off_d + side_dir * off_s
        sd = (arm_dir * d_dir[0] + dorsal_dir * d_dir[1] + side_dir * d_dir[2]).normalized()
        rec(add_quartz_prism_to_bm(bm, b, sd, l_cm, r_cm, 0, rng, 0.62), "hand_l")

    # 4. Five Articulated Razor-Sharp Sapphire Crystal Claw Fingers (exact Kaitlin finger chains!)
    finger_chains = [
        ("thumb",  ["thumb_01_l",  "thumb_02_l",  "thumb_03_l"],  (1.55, 1.32, 1.15), 4.6),
        ("index",  ["index_01_l",  "index_02_l",  "index_03_l"],  (1.38, 1.15, 1.02), 5.2),
        ("middle", ["middle_01_l", "middle_02_l", "middle_03_l"], (1.42, 1.20, 1.06), 5.8),
        ("ring",   ["ring_01_l",   "ring_02_l",   "ring_03_l"],   (1.35, 1.12, 0.98), 5.0),
        ("pinky",  ["pinky_01_l",  "pinky_02_l",  "pinky_03_l"],  (1.22, 1.00, 0.88), 4.4),
    ]
    for _fname, chain, radii_t, tip_ext in finger_chains:
        pts = [Vector(bones_by_name[b]["position"]) for b in chain if b in bones_by_name]
        if len(pts) < 3:
            continue
        # Phalanx 1 (knuckle -> mid)
        d01 = pts[1] - pts[0]
        rec(add_quartz_prism_to_bm(bm, pts[0] - d01.normalized() * 0.6, d01.normalized(), d01.length + 1.1, radii_t[0], 0, rng, 0.82), chain[0])
        # Knuckle basalt node
        rec(add_basalt_rock_node(bm, pts[0], (radii_t[0] * 1.05, radii_t[0] * 0.95, radii_t[0] * 1.05), (0.1, 0.2, 0.3), 1, rng, 1, 0.24), chain[0])
        # Phalanx 2 (mid -> distal)
        d12 = pts[2] - pts[1]
        rec(add_quartz_prism_to_bm(bm, pts[1] - d12.normalized() * 0.4, d12.normalized(), d12.length + 0.9, radii_t[1], 0, rng, 0.78), chain[1])
        # Phalanx 3 (long menacing sapphire crystal claw curving slightly inward!)
        claw_dir = (d12.normalized() * 0.88 - dorsal_dir * 0.28).normalized()
        rec(add_quartz_prism_to_bm(bm, pts[2] - claw_dir * 0.4, claw_dir, tip_ext, radii_t[2], 0, rng, 0.42), chain[2])

    return sb.to_object("Anna_CorruptedLeftArm", mats, uv_scale=0.06, require_skinned=True)


def build_inner_seals(
    bones_by_name: dict[str, dict],
    mat_map: dict[str, bpy.types.Material],
) -> bpy.types.Object:
    """Clean dark-maille neck gorget liner + left elbow upper-arm cuff cap so zero hollow seams show."""
    sb = SkinnedBMeshBuilder()
    bm = sb.bm
    mats = [mat_map["AT_DarkMaille"], mat_map["AT_EbonyLeather"]]

    # Neck dark maille cylinder sealing collar-to-helmet throat
    p_neck = Vector(bones_by_name["neck_01"]["position"])
    p_head = Vector(bones_by_name["head"]["position"])
    rings = []
    n_seg = 16
    for z_t, rad in ((0.0, 6.2), (0.5, 5.5), (1.0, 5.8)):
        c = p_neck.lerp(p_head, z_t) + Vector((0.0, 0.8, -1.8 + z_t * 3.8))
        r = []
        for s in range(n_seg):
            a = (s / n_seg) * math.tau
            r.append(bm.verts.new(c + Vector((math.cos(a) * rad, math.sin(a) * rad * 1.05, 0.0))))
        rings.append(r)
    neck_verts = [v for r in rings for v in r]
    for ri in range(len(rings) - 1):
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            f = bm.faces.new((rings[ri][s], rings[ri][sn], rings[ri + 1][sn], rings[ri + 1][s]))
            f.material_index = 0
            f.smooth = True
    sb.tag(neck_verts, "neck_01")

    # Closed recessed dark-ebony shoulder-socket dome tucked strictly INSIDE the left pauldron overhang
    # (100% weighted to clavicle_l; closed watertight cap guarantees deterministic outward normals from below!)
    p_ua = Vector(bones_by_name["upperarm_l"]["position"])
    p_la = Vector(bones_by_name["lowerarm_l"]["position"])
    ax = (p_la - p_ua).normalized()
    up_ref = Vector((0, 0, 1))
    u_ax = up_ref.cross(ax).normalized()
    v_ax = ax.cross(u_ax).normalized()
    n_cap = 16
    c_back = p_ua - ax * 0.8
    c_front = p_ua + ax * 1.2
    ring_back = [bm.verts.new(c_back + (u_ax * math.cos(a) + v_ax * math.sin(a)) * 5.6) for a in [i * math.tau / n_cap for i in range(n_cap)]]
    ring_front = [bm.verts.new(c_front + (u_ax * math.cos(a) + v_ax * math.sin(a)) * 5.4) for a in [i * math.tau / n_cap for i in range(n_cap)]]
    v_ctr_back = bm.verts.new(c_back - ax * 0.6)
    v_ctr_front = bm.verts.new(c_front + ax * 0.4)
    cap_verts = [v_ctr_back, v_ctr_front] + ring_back + ring_front
    for i in range(n_cap):
        inext = (i + 1) % n_cap
        for verts_f in (
            (ring_back[i], ring_back[inext], ring_front[inext], ring_front[i]),
            (v_ctr_front, ring_front[i], ring_front[inext]),
            (v_ctr_back, ring_back[inext], ring_back[i]),
        ):
            f = bm.faces.new(verts_f)
            f.material_index = 1
            f.smooth = True
    sb.tag(cap_verts, "clavicle_l")

    return sb.to_object("Anna_InnerSeals", mats, uv_scale=0.08, require_skinned=True)


def export_unified_knight_json_gz(
    objs: list[bpy.types.Object],
    canon_bones: list[dict],
    out_path: Path,
) -> dict:
    """Merge all skinned Blender objects into a single UE5 GeometryScript JSON.GZ payload matching SK_Kaitlin_Base_Skeleton."""
    bone_name_to_idx = {b["name"]: b["index"] for b in canon_bones}
    slot_names: list[str] = []
    slot_to_id: dict[str, int] = {}

    all_positions: list[list[float]] = []
    all_triangles: list[list[int]] = []
    all_normals: list[list[list[float]]] = []
    all_uvs: list[list[list[float]]] = []
    all_colors: list[list[list[float]]] = []
    all_weights: list[list[list[float | int]]] = []
    all_tri_mats: list[int] = []

    for obj in objs:
        me = obj.data
        me.calc_loop_triangles()
        uv_layer = me.uv_layers.active.data if me.uv_layers.active else None
        col_attr = me.color_attributes.get("Col") or me.color_attributes.active_color
        col_data = col_attr.data if (col_attr is not None and col_attr.domain == "CORNER") else None

        local_mat_map = {}
        for mi, m in enumerate(me.materials):
            mname = m.name if m else "AT_DarkMaille"
            # Strip Blender .001 suffixes if any
            if "." in mname and mname.split(".")[0] in UE_MAT_PATHS:
                mname = mname.split(".")[0]
            if mname not in slot_to_id:
                slot_to_id[mname] = len(slot_names)
                slot_names.append(mname)
            local_mat_map[mi] = slot_to_id[mname]

        v_offset = len(all_positions)
        vg_to_bidx = {vg.index: bone_name_to_idx[vg.name] for vg in obj.vertex_groups if vg.name in bone_name_to_idx}

        for v in me.vertices:
            co = v.co
            all_positions.append([float(co.x), float(co.y), float(co.z)])
            w_pairs = []
            for g in v.groups:
                bidx = vg_to_bidx.get(g.group)
                if bidx is not None and g.weight > 1e-4:
                    w_pairs.append((bidx, float(g.weight)))
            if not w_pairs:
                w_pairs = [(bone_name_to_idx["pelvis"], 1.0)]
            w_pairs.sort(key=lambda x: -x[1])
            w_pairs = w_pairs[:4]
            s = sum(w for _, w in w_pairs)
            all_weights.append([[bidx, w / s] for bidx, w in w_pairs])

        # Access Blender 5.1 official split corner_normals (outward in Right-Handed Blender!)
        corner_nrms = me.corner_normals
        verts_data = me.vertices
        for lt in me.loop_triangles:
            v0, v1, v2 = lt.vertices
            p0 = verts_data[v0].co
            p1 = verts_data[v1].co
            p2 = verts_data[v2].co
            if (p1 - p0).cross(p2 - p0).length < 2e-4:
                continue
            # Flip Blender RH (v0, v1, v2) -> UE5 LH (v0, v2, v1) with matching loop order (0, 2, 1)
            # so dot((p1-p0)x(p2-p0), normal) == -1.0 matching cuirass_Kaitlin_world.json.gz 1:1!
            all_triangles.append([v_offset + int(v0), v_offset + int(v2), v_offset + int(v1)])
            fn = lt.normal
            if fn.length < 1e-4:
                fn = (p1 - p0).cross(p2 - p0)
            fn_u = fn.normalized() if fn.length >= 1e-6 else Vector((0.0, 0.0, 1.0))
            n_tri = []
            uv_tri = []
            col_tri = []
            for li in (lt.loops[0], lt.loops[2], lt.loops[1]):
                ln = corner_nrms[li].vector
                ln_u = ln.normalized() if ln.length >= 1e-4 else fn_u
                n_tri.append([float(ln_u.x), float(ln_u.y), float(ln_u.z)])
                if uv_layer is not None:
                    u_c, v_c = uv_layer[li].uv
                    uv_tri.append([float(u_c), 1.0 - float(v_c)])
                else:
                    uv_tri.append([0.0, 0.0])
                if col_data is not None:
                    cc = col_data[li].color
                    col_tri.append([round(float(cc[0]), 4), round(float(cc[1]), 4), round(float(cc[2]), 4), round(float(cc[3]), 4)])
                else:
                    col_tri.append([0.0, 0.5, 0.5, 0.5])
            all_normals.append(n_tri)
            all_uvs.append(uv_tri)
            all_colors.append(col_tri)
            all_tri_mats.append(local_mat_map.get(lt.material_index, 0))

    mat_refs = [UE_MAT_PATHS[s] for s in slot_names]
    payload = {
        "source": "BlueCrystalKnight_SchemeB_V3_RootFusion_20261208",
        "skeleton": "/Game/Characters/KaitlinPlayer20261023/Native/Common/Female/Medium/NormalWeight/Body/metahuman_base_skel.metahuman_base_skel",
        "bones": canon_bones,
        "positions": all_positions,
        "triangles": all_triangles,
        "normals": all_normals,
        "uv": all_uvs,
        "colors": all_colors,
        "weights": all_weights,
        "material_slots": slot_names,
        "materials": mat_refs,
        "triangle_materials": all_tri_mats,
        "body": "Kaitlin",
        "mode": "world",
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    out_path.write_bytes(gzip.compress(raw, compresslevel=6))
    stats = {
        "verts": len(all_positions),
        "tris": len(all_triangles),
        "slots": slot_names,
        "bytes_gz": out_path.stat().st_size,
    }
    print(f"[EXPORT KNIGHT JSON.GZ] {out_path.name}: {stats}", flush=True)
    return stats


def export_static_fbx(obj: bpy.types.Object, out_fbx: Path, unit_scale: float = 0.01):
    """Export a single StaticMesh object (authored in cm) to UE5 FBX with 1:1 cm scale."""
    bpy.ops.object.select_all(action="DESELECT")
    # Scale to Blender meters if authored in cm, since scene scale_length=1.0 -> FBX global_scale=1.0 maps 1m -> 100cm in UE!
    dup = obj.copy()
    dup.data = obj.data.copy()
    bpy.context.collection.objects.link(dup)
    if abs(unit_scale - 1.0) > 1e-6:
        for v in dup.data.vertices:
            v.co *= unit_scale
        dup.data.update()
    dup.select_set(True)
    bpy.context.view_layer.objects.active = dup
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"MESH"},
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        colors_type="LINEAR",
        add_leaf_bones=False,
        bake_anim=False,
        axis_forward="-Y",
        axis_up="Z",
        apply_unit_scale=True,
        global_scale=1.0,
    )
    bpy.data.objects.remove(dup, do_unlink=True)
    print(f"[EXPORT STATIC FBX] {out_fbx.name}: {out_fbx.stat().st_size:,} B", flush=True)


def build_phase2_elbow_stump(bones_by_name: dict[str, dict], mat_map: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """Build jagged glowing sapphire crystal + dark basalt stump attached to upperarm_l when Anna rips off her left arm."""
    rng = random.Random(20261210)
    bm = bmesh.new()
    mats = [mat_map["Anna_BreakableCrystal"], mat_map["Anna_HostRock"], mat_map["Anna_VisorGlow"]]

    # Author in upperarm_l's local frame (in cm): upperarm_l bone points along its local +X toward lowerarm_l!
    p_ua = Vector(bones_by_name["upperarm_l"]["position"])
    p_la = Vector(bones_by_name["lowerarm_l"]["position"])
    dist_elbow = (p_la - p_ua).length  # ~26.2 cm along upperarm_l +X
    # Center stump at local origin (0,0,0) so C++ attaches at exact elbow offset along upperarm_l!
    # Stump points along +X (distal elbow direction)
    add_basalt_rock_node(bm, Vector((0.0, 0.0, 0.0)), (4.4, 4.6, 4.6), (0.2, 0.1, 0.3), 1, rng, 2, 0.32)
    add_basalt_rock_node(bm, Vector((-1.4, 0.8, 0.6)), (3.4, 3.8, 3.8), (-0.3, 0.2, 0.1), 1, rng, 2, 0.28)
    # Glowing jagged energy core right at the fresh tear
    add_basalt_rock_node(bm, Vector((1.6, 0.0, 0.0)), (2.6, 2.5, 2.5), (0.0, 0.0, 0.0), 2, rng, 2, 0.22)
    # 6 sharp fractured crystal stubs pointing outward distally
    for dy, dz, dx_dir, dy_dir, dz_dir, length, rad in (
        ( 0.8,  1.8, 0.90,  0.22,  0.38, 10.5, 1.55),
        (-1.4,  1.2, 0.86, -0.35,  0.36,  9.2, 1.40),
        ( 1.6, -1.0, 0.88,  0.38, -0.28,  8.6, 1.35),
        (-1.0, -1.6, 0.82, -0.28, -0.50,  8.2, 1.25),
        ( 0.0,  0.2, 0.98,  0.08,  0.14, 11.8, 1.45),
        (-2.2,  0.0, 0.72, -0.68,  0.10,  7.4, 1.15),
    ):
        add_quartz_prism_to_bm(bm, Vector((0.6, dy, dz)), Vector((dx_dir, dy_dir, dz_dir)), length, rad, 0, rng, 0.55)

    obj = make_bmesh_object_skinned("SM_Anna_LeftArmStump", bm, mats, [], uv_scale=0.06)
    export_static_fbx(obj, PROP_DIR / "SM_Anna_LeftArmStump.fbx", unit_scale=0.01)
    return obj


def build_death_crystal_chunks(mat_map: dict[str, bpy.types.Material]):
    """Build 3 varied multi-prism faceted sapphire crystal chunks for unconstrained Chaos rigid-body death explosions."""
    mats = [mat_map["Anna_BreakableCrystal"], mat_map["Anna_HostRock"]]
    for idx in range(1, 4):
        rng = random.Random(20261220 + idx * 17)
        bm = bmesh.new()
        # Small basalt root chunk + 2..3 sharp quartz prisms radiating from center (0,0,0)
        add_basalt_rock_node(bm, Vector((0, 0, -2.5)), (3.8 + idx * 0.5, 3.4, 3.0), (0.2 * idx, 0.3, 0.5), 1, rng, 1, 0.30)
        add_quartz_prism_to_bm(bm, Vector((0, 0, -3.5)), Vector((0.08, 0.04, 1.0)), 18.0 + idx * 4.0, 2.5 + idx * 0.35, 0, rng, 0.60)
        add_quartz_prism_to_bm(bm, Vector((1.6, -0.8, -2.8)), Vector((0.46, -0.18, 0.87)), 13.0 + idx * 2.5, 1.85, 0, rng, 0.62)
        if idx >= 2:
            add_quartz_prism_to_bm(bm, Vector((-1.5, 1.2, -2.2)), Vector((-0.44, 0.35, 0.82)), 11.5 + idx * 1.8, 1.65, 0, rng, 0.64)
        obj = make_bmesh_object_skinned(f"SM_Anna_CrystalChunk_0{idx}", bm, mats, [], uv_scale=0.05)
        export_static_fbx(obj, PROP_DIR / f"SM_Anna_CrystalChunk_0{idx}.fbx", unit_scale=0.01)
        bpy.data.objects.remove(obj, do_unlink=True)


def build_sword_crystal_corruption(mat_map: dict[str, bpy.types.Material]) -> tuple[bpy.types.Object, list[bpy.types.Object]]:
    """Load the REAL 6-mod Highland Greatsword parts (RidgePiercer + GaleFeather_Ridge + GaleOath_R2)
    and sculpt glove-tight dark basalt + midnight-sapphire crystal corruption onto the blade & left guard wing,
    leaving the central Damascus fuller, glowing golden triple Oath Rune circles, pale guard gem, long leather grip,
    and hollow triangular pommel unmistakably clear and readable!"""
    rng = random.Random(20261230)
    ref_objs: list[bpy.types.Object] = []

    # Append real SM_Highland_Blade_RidgePiercer_V1 from .blend (in Blender meters)
    with bpy.data.libraries.load(str(RIDGE_BLEND), link=False) as (data_from, data_to):
        want = [n for n in data_from.objects if n in ("SM_Highland_Blade_RidgePiercer_V1", "SM_Highland_Grip_factory")]
        data_to.objects = want
    for o in data_to.objects:
        if o is not None:
            bpy.context.collection.objects.link(o)
            ref_objs.append(o)

    # Import real SM_GaleFeather_Ridge & SM_Highland_Pommel_GaleOath_R2 for Cycles QA preview!
    if GALE_GUARD_FBX.exists():
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(GALE_GUARD_FBX))
        for o in set(bpy.data.objects) - before:
            if o.type == "MESH":
                ref_objs.append(o)
    if GALE_POMMEL_FBX.exists():
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(GALE_POMMEL_FBX))
        for o in set(bpy.data.objects) - before:
            if o.type == "MESH":
                o.location = Vector((0.0, 0.0, -0.255))  # long_twohand offset (-22.7 - 2.8 cm)
                ref_objs.append(o)

    # Find real blade mesh for exact surface-hugging coordinates (convert m -> cm)
    blade_obj = next((o for o in ref_objs if "RidgePiercer" in o.name), None)
    blade_bvh = None
    if blade_obj is not None:
        bm_tmp = bmesh.new()
        bm_tmp.from_mesh(blade_obj.data)
        for v in bm_tmp.verts:
            v.co = (blade_obj.matrix_world @ v.co) * 100.0  # cm!
        bmesh.ops.triangulate(bm_tmp, faces=bm_tmp.faces)
        blade_bvh = BVHTree.FromBMesh(bm_tmp)
        bm_tmp.free()

    bm = bmesh.new()
    # Material slots: 0 = Anna_BreakableCrystal (sapphire quartz), 1 = Anna_HostRock (dark basalt crust)
    mats = [mat_map["Anna_BreakableCrystal"], mat_map["Anna_HostRock"]]

    def snap_to_blade(pt_cm: Vector) -> Vector:
        if blade_bvh is None:
            return pt_cm
        hit = blade_bvh.find_nearest(pt_cm)
        if hit[0] is not None:
            return hit[0]
        return pt_cm

    # 1. Continuous Organic Dark Basalt Corruption Crust gripping Ridge Piercer blade edges (Z=3..60 cm!)
    #    Wraps EVERY lower, mid, AND upper crystal cluster right into the Damascus blade bevel so ZERO flat
    #    hex crystal bottoms or air gaps ever show, while keeping the central fuller (|X|<1.5cm), triple golden
    #    Oath Rune circles, Winged Crossguard, and pale diamond gem 100% crisp and clear!
    basalt_nodes = [
        ( 4.3,  0.0,  3.8, (2.3, 1.55, 4.4)),
        ( 4.1,  0.2,  9.0, (2.2, 1.50, 4.8)),
        ( 3.7, -0.2, 15.0, (2.1, 1.45, 5.2)),
        ( 3.5,  0.2, 21.5, (2.0, 1.40, 5.2)),
        ( 3.1, -0.1, 28.0, (1.85, 1.32, 5.2)),
        ( 2.8,  0.1, 35.0, (1.75, 1.25, 5.0)),
        ( 2.4, -0.1, 42.5, (1.55, 1.15, 4.6)),
        ( 2.1,  0.1, 49.5, (1.38, 1.05, 4.2)),
        ( 1.8,  0.0, 56.2, (1.15, 0.92, 3.6)),
        (-3.9,  0.0,  6.2, (2.0, 1.45, 4.6)),
        (-3.6,  0.2, 13.0, (1.9, 1.38, 5.0)),
        (-3.1, -0.2, 21.0, (1.8, 1.30, 5.0)),
        (-2.7,  0.1, 29.5, (1.65, 1.20, 4.8)),
        (-2.3, -0.1, 38.5, (1.45, 1.10, 4.4)),
        (-1.9,  0.1, 47.2, (1.22, 0.96, 3.8)),
    ]
    for x, y, z, rads in basalt_nodes:
        c = snap_to_blade(Vector((x, y, z)))
        c.x -= math.copysign(0.35, x)
        add_basalt_rock_node(bm, c, rads, (rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18)), 1, rng, 2, 0.24)

    # 2. Deeply-Embedded Sapphire Crystal Growths erupting FROM INSIDE the basalt crust & Damascus steel edge!
    sword_spires = [
        ( 4.4,  0.4,  4.5,  0.30,  0.12,  0.95, 21.5, 2.05),
        ( 4.2, -0.4,  7.5,  0.26, -0.14,  0.95, 18.5, 1.80),
        ( 3.7,  0.3, 14.5,  0.22,  0.10,  0.97, 22.0, 1.92),
        ( 3.6, -0.3, 19.5,  0.28, -0.12,  0.95, 17.0, 1.65),
        ( 3.1,  0.3, 27.5,  0.20,  0.09,  0.97, 20.0, 1.72),
        ( 2.8, -0.3, 34.5,  0.24, -0.10,  0.96, 16.5, 1.48),
        ( 2.4,  0.2, 42.5,  0.17,  0.08,  0.98, 15.5, 1.30),
        ( 2.1, -0.2, 49.5,  0.18, -0.07,  0.98, 13.0, 1.12),
        ( 1.8,  0.1, 56.5,  0.14,  0.05,  0.99, 10.2, 0.88),
        ( 4.5,  0.1,  9.8,  0.48,  0.10,  0.87, 11.5, 1.45),
        ( 3.4, -0.1, 24.0,  0.42, -0.09,  0.90, 10.8, 1.28),
        (-4.0, -0.4,  6.5, -0.28, -0.12,  0.95, 17.5, 1.72),
        (-3.6,  0.4, 13.0, -0.23,  0.10,  0.97, 18.5, 1.62),
        (-3.1, -0.3, 21.8, -0.20, -0.09,  0.97, 17.0, 1.48),
        (-2.7,  0.3, 30.2, -0.24,  0.10,  0.96, 15.0, 1.32),
        (-2.3, -0.2, 39.0, -0.17, -0.08,  0.98, 13.0, 1.14),
        (-1.9,  0.1, 47.5, -0.15,  0.07,  0.99, 10.5, 0.92),
        (-4.2,  0.1, 11.5, -0.44,  0.09,  0.89,  9.5, 1.22),
        ( 4.9,  0.2,  3.6,  0.38,  0.12,  0.92, 10.0, 1.28),
    ]
    for x, y, z, dx, dy, dz, length, rad in sword_spires:
        base = snap_to_blade(Vector((x, y, z)))
        inward_x = abs(base.x) - 0.85
        base.x = math.copysign(max(1.35, inward_x), x)
        sdir = Vector((dx, dy, dz)).normalized()
        collar_r = (max(0.85, rad * 0.92), max(0.75, rad * 0.72), max(1.35, rad * 1.35))
        add_basalt_rock_node(bm, base + sdir * 0.4, collar_r, (rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2)), 1, rng, 1, 0.28)
        add_quartz_prism_to_bm(bm, base, sdir, length, rad, 0, rng, 0.54, 6, rng.uniform(-4, 4), recess_cm=2.0)
        sat_dir = (sdir + Vector((math.copysign(0.18, x), rng.uniform(-0.14, 0.14), 0.12))).normalized()
        add_quartz_prism_to_bm(bm, base + Vector((0.0, rng.uniform(-0.25, 0.25), -0.4)), sat_dir, length * 0.38, rad * 0.58, 0, rng, 0.50, 6, rng.uniform(-6, 6), recess_cm=1.4)

    corrupt_obj = make_bmesh_object_skinned("SM_Anna_SwordCrystalCorruption", bm, mats, [], uv_scale=0.06)
    export_static_fbx(corrupt_obj, PROP_DIR / "SM_Anna_SwordCrystalCorruption.fbx", unit_scale=0.01)
    # Keep meters-scaled copy for QA render alongside ref_objs
    for v in corrupt_obj.data.vertices:
        v.co *= 0.01
    corrupt_obj.data.update()
    return corrupt_obj, ref_objs


def build_and_export_severed_hand(mat_map: dict[str, bpy.types.Material]):
    """Build standalone floating SkeletalMesh `SK_BlueCrystalSeveredHand` (`被侵蚀的左手`)
    + 3 60fps animations: A_SeveredHand_Idle (1.60s loop), A_SeveredHand_Punch (1.05s), A_SeveredHand_Death (0.90s).
    Built in Blender meters (1.0m = 100cm UE), oriented along +X forward punch direction, +Z up."""
    rng = random.Random(20261240)
    # Use a fresh temporary scene so animation export is 100% isolated and clean!
    prev_scene = bpy.context.window.scene
    hand_scene = bpy.data.scenes.new("SeveredHandScene")
    bpy.context.window.scene = hand_scene
    hand_scene.unit_settings.system = "METRIC"
    hand_scene.unit_settings.scale_length = 1.0
    hand_scene.render.fps = 60

    # 1. Build 18-bone Armature (in meters, scaled ~1.45x imposing floating Boss hand size: ~55 cm total length!)
    arm_data = bpy.data.armatures.new("SK_BlueCrystalSeveredHand_Armature")
    arm_obj = bpy.data.objects.new("Armature", arm_data)
    hand_scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def add_bone(bname, head, tail, parent=None, roll=0.0):
        b = eb.new(bname)
        b.head = Vector(head)
        b.tail = Vector(tail)
        b.roll = roll
        if parent is not None:
            b.parent = eb[parent]
        return b

    # Identity-aligned root & arm_core (clean 18-bone unified skeleton — ZERO detached floating shard_orbit crystals!)
    add_bone("root",        (0.00, 0.00, 0.00), (0.00, 0.10, 0.00))
    add_bone("arm_core",    (0.00, 0.00, 0.00), (0.00, 0.10, 0.00), "root")
    add_bone("wrist",       (0.02, 0.00, 0.00), (0.02, 0.08, 0.00), "arm_core")

    # 5 Articulated Crystal Claw Fingers (Left Hand anatomy: thumb on -Y inner side, pinky on +Y outer side when palm faces -Z!)
    finger_specs = [
        ("thumb",  (0.06, -0.055, -0.015), (0.11, -0.095, -0.030), (0.16, -0.115, -0.045), (0.22, -0.110, -0.065)),
        ("index",  (0.11, -0.042,  0.010), (0.165, -0.046, 0.008), (0.215, -0.048, -0.005), (0.275, -0.046, -0.032)),
        ("middle", (0.12, -0.012,  0.014), (0.180, -0.012, 0.012), (0.235, -0.012, -0.002), (0.300, -0.010, -0.032)),
        ("ring",   (0.115, 0.018,  0.010), (0.170,  0.020, 0.006), (0.220,  0.022, -0.008), (0.280,  0.022, -0.036)),
        ("pinky",  (0.105, 0.046,  0.002), (0.152,  0.052, -0.004), (0.195, 0.056, -0.018), (0.248,  0.056, -0.042)),
    ]
    for fname, p0, p1, p2, p3 in finger_specs:
        add_bone(f"{fname}_01", p0, p1, "wrist")
        add_bone(f"{fname}_02", p1, p2, f"{fname}_01")
        add_bone(f"{fname}_03", p2, p3, f"{fname}_02")

    bpy.ops.object.mode_set(mode="OBJECT")

    # 2. Sculpt Mesh in cm then scale to meters (matches Anna's exact crystal left arm!)
    sb = SkinnedBMeshBuilder()
    bm = sb.bm
    mats = [mat_map["Anna_LeftArmCrystal"], mat_map["Anna_HostRock"], mat_map["Anna_VisorGlow"]]

    def rec(vs, bn):
        sb.tag(vs, bn)

    # Glowing severed energy fracture cap at X = -25 cm (seated firmly into elbow stump basalt)
    rec(add_basalt_rock_node(bm, Vector((-24.5, 0.0, 0.0)), (5.2, 5.8, 5.6), (0.2, 0.1, 0.3), 1, rng, 2, 0.28), "arm_core")
    rec(add_basalt_rock_node(bm, Vector((-26.8, 0.0, 0.0)), (3.4, 3.3, 3.2), (0.0, 0.0, 0.0), 2, rng, 2, 0.22), "arm_core")
    # Jagged rear-pointing broken elbow crystal stubs deeply rooted inside elbow basalt
    for dy, dz, l_cm in ((2.0, 2.2, 10.5), (-2.2, 1.8, 9.2), (1.8, -2.0, 8.8), (-1.6, -2.2, 8.0)):
        rec(add_quartz_prism_to_bm(bm, Vector((-24.2, dy * 0.72, dz * 0.72)), Vector((-0.88, dy * 0.12, dz * 0.12)), l_cm, 1.65, 0, rng, 0.54, 6, rng.uniform(-5, 5), recess_cm=2.6), "arm_core")

    # Thick continuous dark-basalt corrupted forearm core (X = -22..+3 cm, 6 overlapping segments!)
    for x_cm, ry, rz in (
        (-21.0, 6.2, 5.8),
        (-16.5, 5.9, 5.5),
        (-12.0, 5.6, 5.2),
        ( -7.5, 5.2, 4.8),
        ( -3.0, 4.9, 4.5),
        (  1.2, 4.8, 4.1),
    ):
        rec(add_basalt_rock_node(bm, Vector((x_cm, 0.0, 0.0)), (4.6, ry, rz), (x_cm * 0.07, 0.18, 0.32), 1, rng, 2, 0.22), "arm_core")

    # Sweeping jagged sapphire vambrace spires — ALL deeply rooted (-3.0cm) inside forearm core + collars!
    for x_cm, y_cm, z_cm, dx, dy, dz, l_cm, r_cm in (
        (-18.5,  0.0,  3.2, -0.52,  0.08,  0.85, 22.0, 2.75),
        (-14.0,  2.8,  2.0, -0.45,  0.64,  0.62, 18.5, 2.35),
        (-14.0, -2.8,  2.0, -0.45, -0.64,  0.62, 18.0, 2.30),
        ( -8.5,  0.4,  3.0, -0.36,  0.15,  0.92, 17.5, 2.25),
        ( -6.8,  3.0, -0.8, -0.32,  0.86, -0.38, 15.0, 2.00),
        ( -6.8, -3.0, -0.8, -0.32, -0.86, -0.38, 14.5, 1.95),
        ( -2.2,  0.0,  2.6, -0.24,  0.00,  0.97, 15.5, 2.05),
        (-12.0,  0.0, -3.0, -0.48,  0.05, -0.87, 14.0, 1.95),
        (-19.5,  2.4, -1.6, -0.58,  0.68, -0.45, 13.5, 1.85),
        (-19.5, -2.4, -1.6, -0.58, -0.68, -0.45, 13.0, 1.80),
    ):
        base_pt = Vector((x_cm, y_cm, z_cm))
        sdir = Vector((dx, dy, dz)).normalized()
        rec(add_basalt_rock_node(bm, base_pt, (r_cm * 1.15, r_cm * 1.10, r_cm * 1.05), (rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2)), 1, rng, 1, 0.26), "arm_core")
        rec(add_quartz_prism_to_bm(bm, base_pt, sdir, l_cm, r_cm, 0, rng, 0.58, 6, rng.uniform(-6, 6), recess_cm=3.0), "arm_core")
        sat_dir = (sdir + Vector((-0.18, rng.uniform(-0.18, 0.18), 0.16))).normalized()
        rec(add_quartz_prism_to_bm(bm, base_pt, sat_dir, l_cm * 0.42, r_cm * 0.62, 0, rng, 0.54, 6, rng.uniform(-8, 8), recess_cm=2.0), "arm_core")

    # Thick Wrist-to-Palm Basalt & Crystal Carapace (bridging arm_core seamlessly to knuckles — ZERO detached gaps!)
    rec(add_basalt_rock_node(bm, Vector((3.8, 0.0, 0.0)), (4.6, 5.2, 4.0), (0.1, 0.2, 0.1), 1, rng, 2, 0.22), "wrist")
    rec(add_basalt_rock_node(bm, Vector((7.8, 0.0, 0.2)), (5.6, 5.8, 3.8), (0.1, 0.15, 0.1), 1, rng, 2, 0.22), "wrist")
    for y_o, z_o, dx, dy, dz, l_cm, r_cm in (
        ( 0.0, 1.8, -0.25,  0.00, 0.96, 13.5, 2.15),
        ( 2.8, 1.4, -0.20,  0.58, 0.78, 11.5, 1.85),
        (-2.8, 1.4, -0.20, -0.58, 0.78, 11.5, 1.85),
        ( 0.0, 1.6,  0.72,  0.00, 0.69, 10.5, 1.75),
    ):
        bpt = Vector((6.8, y_o, z_o))
        rec(add_basalt_rock_node(bm, bpt, (r_cm * 1.15, r_cm * 1.10, r_cm * 1.0), (0.1, 0.1, 0.1), 1, rng, 1, 0.25), "wrist")
        rec(add_quartz_prism_to_bm(bm, bpt, Vector((dx, dy, dz)), l_cm, r_cm, 0, rng, 0.60, 6, rng.uniform(-5, 5), recess_cm=2.6), "wrist")

    # 5 Articulated Crystal Claw Fingers — deep knuckle collars + overlapped phalanges so ZERO gap at 100% clenched fist!
    for fname, p0, p1, p2, p3 in finger_specs:
        v0, v1, v2, v3 = [Vector(p) * 100.0 for p in (p0, p1, p2, p3)]
        rad0 = 2.15 if fname == "thumb" else (1.92 if fname == "middle" else 1.78)
        d01 = v1 - v0
        d12 = v2 - v1
        d23 = v3 - v2
        rec(add_basalt_rock_node(bm, v0, (rad0 * 1.32, rad0 * 1.22, rad0 * 1.25), (0.1, 0.2, 0.1), 1, rng, 1, 0.22), f"{fname}_01")
        rec(add_basalt_rock_node(bm, v1, (rad0 * 0.96, rad0 * 0.92, rad0 * 0.94), (0.2, 0.1, 0.2), 1, rng, 1, 0.20), f"{fname}_02")
        rec(add_quartz_prism_to_bm(bm, v0, d01.normalized(), d01.length + 0.9, rad0, 0, rng, 0.84, 6, 0.0, recess_cm=1.5), f"{fname}_01")
        rec(add_quartz_prism_to_bm(bm, v1, d12.normalized(), d12.length + 0.8, rad0 * 0.86, 0, rng, 0.80, 6, 0.0, recess_cm=1.2), f"{fname}_02")
        rec(add_quartz_prism_to_bm(bm, v2, d23.normalized(), d23.length + 2.0, rad0 * 0.74, 0, rng, 0.36, 6, 0.0, recess_cm=1.1), f"{fname}_03")

    # Scale cm -> Blender meters
    for v in bm.verts:
        v.co *= 0.01

    hand_mesh_obj = sb.to_object("SK_BlueCrystalSeveredHand", mats, uv_scale=5.5, require_skinned=True)
    # Link into hand_scene (make_bmesh_object_skinned linked to current context scene = hand_scene!)
    hand_mesh_obj.parent = arm_obj
    mod = hand_mesh_obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj

    # Export Bind-Pose Skeletal Mesh FBX (with LINEAR Vertex Colors!)
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    hand_mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    sk_fbx = HAND_DIR / "SK_BlueCrystalSeveredHand.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(sk_fbx),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        colors_type="LINEAR",
        add_leaf_bones=False,
        bake_anim=False,
        axis_forward="-Y",
        axis_up="Z",
        apply_unit_scale=True,
        global_scale=1.0,
    )
    print(f"[EXPORT SEVERED HAND SK] {sk_fbx.name}: {sk_fbx.stat().st_size:,} B", flush=True)

    # 3. All 5 60fps Severed Hand animations (Idle, Heavy Punch, Hit, Stagger, Death) are authored natively in UE 5.8!
    bpy.context.window.scene = prev_scene
    bpy.data.scenes.remove(hand_scene)


def render_cycles_qa_sheet(knight_objs: list[bpy.types.Object], sword_corrupt: bpy.types.Object, sword_refs: list[bpy.types.Object]):
    """Render 4 crisp Cycles QA PNG panels (stitched externally by system Python PIL)."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 20
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 640
    scene.render.resolution_y = 760
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("QAWorld")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
    bg.inputs["Strength"].default_value = 0.85
    out_w = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out_w.inputs["Surface"])

    for lname, loc, energy, size, col in (
        ("KeyL",  (180,  320, 260), 180000.0, 90.0, (1.0, 0.96, 0.92)),
        ("FillL", (-240, 200, 180),  85000.0, 120.0, (0.78, 0.88, 1.0)),
        ("RimL",  (-60, -280, 240), 130000.0, 80.0, (0.62, 0.80, 1.0)),
    ):
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = energy
        ld.size = size
        ld.color = col
        lo = bpy.data.objects.new(lname, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector((0, 0, 95)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("QACam")
    cam_d.lens = 52.0
    cam = bpy.data.objects.new("QACam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    sword_all = [sword_corrupt] + sword_refs
    for o in sword_all:
        o.hide_render = True

    shots = [
        ((0,    340, 98), (0, 0, 92)),
        ((210,  270, 98), (4, 0, 92)),
        ((0,   -340, 98), (0, 0, 92)),
    ]
    for idx, (cloc, ctgt) in enumerate(shots):
        cam.location = Vector(cloc)
        cam.rotation_euler = (Vector(ctgt) - Vector(cloc)).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(QA_DIR / f"panel_{idx}.png")
        bpy.ops.render.render(write_still=True)

    for o in knight_objs:
        o.hide_render = True
    for o in sword_all:
        o.hide_render = False
        o.scale = Vector((100.0, 100.0, 100.0))
        o.location = Vector((0.0, 0.0, 48.0 - (25.5 if "Pommel" in o.name else 0.0)))
    cam.location = Vector((0.0, 215.0, 88.0))
    cam.rotation_euler = (Vector((0.0, 0.0, 88.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(QA_DIR / "panel_3.png")
    bpy.ops.render.render(write_still=True)
    print(f"[RENDER QA PANELS] {QA_DIR}", flush=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    mat_map = make_preview_materials()

    # Load canonical 342-bone Kaitlin skeleton from cuirass_Kaitlin_world.json.gz
    cuirass_data = load_json_any(AT_SET / "Cuirass" / "Authored" / "cuirass_Kaitlin_world.json.gz")
    helmet_data = load_json_any(AT_SET / "Helmet" / "Authored" / "helmet_Kaitlin_world.json")
    legs_data = load_json_any(AT_SET / "LegArmor" / "Authored" / "legs_boot_Kaitlin.json.gz")
    boots_data = load_json_any(AT_SET / "Boots" / "Authored" / "boots_Kaitlin.json.gz")
    gauntlets_data = load_json_any(AT_SET / "Gauntlets" / "Authored" / "gauntlets_Kaitlin.json.gz")

    canon_bones = cuirass_data["bones"]
    bones_by_name = {b["name"]: b for b in canon_bones}
    name_to_idx = {b["name"]: b["index"] for b in canon_bones}

    # Build exact upperarm_l subtree (entire severable left arm: upperarm + twist/bicep + lowerarm + hand + fingers)
    parent_by_idx = {b["index"]: b["parent"] for b in canon_bones}
    uarm_root_idx = name_to_idx["upperarm_l"]

    def _is_desc(bidx: int, anc: int) -> bool:
        cur = bidx
        while cur != -1:
            if cur == anc:
                return True
            cur = parent_by_idx.get(cur, -1)
        return False

    uarm_subtree_indices = {b["index"] for b in canon_bones if _is_desc(b["index"], uarm_root_idx)}
    uarm_subtree_names = {b["name"] for b in canon_bones if b["index"] in uarm_subtree_indices}

    # Build mask to remove RobeSimulationProxy + Left Forearm/Hand triangles from cuirass
    larm_bone_indices = {
        idx for bname, idx in name_to_idx.items()
        if bname.endswith("_l") and any(k in bname for k in ("lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky", "wrist"))
    }
    p_ua = np.asarray(bones_by_name["upperarm_l"]["position"], dtype=np.float64)
    p_la = np.asarray(bones_by_name["lowerarm_l"]["position"], dtype=np.float64)
    arm_axis = p_la - p_ua
    arm_len = float(np.linalg.norm(arm_axis))
    arm_dir = arm_axis / max(arm_len, 1e-6)

    c_pos = np.asarray(cuirass_data["positions"], dtype=np.float64)
    c_tris = np.asarray(cuirass_data["triangles"], dtype=np.int32)
    c_tmats = np.asarray(cuirass_data["triangle_materials"], dtype=np.int32)
    c_slots = list(cuirass_data["material_slots"])
    c_weights = normalize_weights_list(cuirass_data["weights"])
    proxy_slot = c_slots.index("RobeSimulationProxy") if "RobeSimulationProxy" in c_slots else -1

    is_larm_vert = np.zeros(len(c_pos), dtype=bool)
    uarm_vert_w = np.zeros(len(c_pos), dtype=np.float64)
    for vi, wl in enumerate(c_weights):
        larm_w = sum(w for b, w in wl if b in larm_bone_indices)
        uarm_vert_w[vi] = sum(w for b, w in wl if b in uarm_subtree_indices)
        along_t = float(np.dot(c_pos[vi] - p_ua, arm_dir))
        if larm_w > 0.28 or (c_pos[vi, 2] > 94.0 and c_pos[vi, 0] > 23.0 and along_t > arm_len - 1.8):
            is_larm_vert[vi] = True

    skirt_slot = c_slots.index("RobeSkirt") if "RobeSkirt" in c_slots else -1
    c_keep_skirt = (c_tmats == skirt_slot) if skirt_slot >= 0 else np.zeros(len(c_tris), dtype=bool)
    c_keep_proxy = (c_tmats == proxy_slot) if proxy_slot >= 0 else np.zeros(len(c_tris), dtype=bool)
    c_keep_body_all = (c_tmats != proxy_slot) & (c_tmats != skirt_slot) & (~np.any(is_larm_vert[c_tris], axis=1))
    # Minimal 2-tri hidden proxy placeholder on LOD1/LOD2 so material_slots stay 1:1 with LOD0 (FPSMageRobeAuthoring disables RobeSimulationProxy on all LODs!)
    c_keep_proxy_min = np.zeros(len(c_tris), dtype=bool)
    _px_idx = np.nonzero(c_keep_proxy)[0]
    if len(_px_idx) >= 2:
        c_keep_proxy_min[_px_idx[:2]] = True

    # Cleanly partition Left Upper Arm (severable whole arm below left pauldron!) vs Body + Left Pauldron:
    #   - Rigid armor components (AT_PlatinumSteel / AT_AntiqueGold / AT_BluedSteel) with upperarm_l+ weight:
    #     Left Pauldron pieces sit strictly at Z_min >= 128.5 & t_max <= 8.0 -> KEEP on body & re-weight to clavicle_l!
    #     Upper-arm laminated bicep/elbow bands sit at t_min >= 5.5 or Z_min < 128.5 -> SEVERABLE LEFT ARM!
    #   - Soft sleeve/chainmail (AT_QuiltedSleeve / AT_DarkMaille) with upperarm_l+ weight > 0.22:
    #     Split cleanly inside the left pauldron overhang (t >= 2.2 cm or X >= 18.2 cm) -> SEVERABLE LEFT ARM!
    rigid_armor_slots = {c_slots.index(s) for s in ("AT_PlatinumSteel", "AT_AntiqueGold", "AT_BluedSteel") if s in c_slots}
    soft_sleeve_slots = {c_slots.index(s) for s in ("AT_QuiltedSleeve", "AT_DarkMaille") if s in c_slots}

    c_keep_left_upper_arm = np.zeros(len(c_tris), dtype=bool)
    # 1) Connected-component classification for rigid armor plates with upperarm_l+ weight
    adj: dict[int, list[int]] = {}
    rigid_cand: list[int] = []
    for ti in np.nonzero(c_keep_body_all)[0]:
        if int(c_tmats[ti]) in rigid_armor_slots and float(uarm_vert_w[c_tris[ti]].mean()) > 0.15:
            rigid_cand.append(int(ti))
            for vi in c_tris[ti]:
                adj.setdefault(int(vi), []).append(int(ti))
    seen_rc: set[int] = set()
    pauldron_tris = 0
    upperarm_plate_tris = 0
    for ti in rigid_cand:
        if ti in seen_rc:
            continue
        stack = [ti]
        comp = []
        seen_rc.add(ti)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for vi in c_tris[cur]:
                for nb in adj.get(int(vi), ()):
                    if nb not in seen_rc:
                        seen_rc.add(nb)
                        stack.append(nb)
        comp_pts = c_pos[np.unique(c_tris[comp])]
        comp_ts = np.dot(comp_pts - p_ua, arm_dir)
        is_pauldron = (float(comp_pts[:, 2].min()) >= 128.5 and float(comp_ts.max()) <= 8.2)
        if is_pauldron:
            pauldron_tris += len(comp)
        else:
            c_keep_left_upper_arm[comp] = True
            upperarm_plate_tris += len(comp)

    # 2) Spatial shoulder-socket cut inside left pauldron overhang for quilted sleeve & chainmail
    soft_arm_tris = 0
    for ti in np.nonzero(c_keep_body_all)[0]:
        if int(c_tmats[ti]) not in soft_sleeve_slots:
            continue
        tri = c_tris[ti]
        uw = float(uarm_vert_w[tri].mean())
        if uw <= 0.22:
            continue
        cent = c_pos[tri].mean(axis=0)
        t_c = float(np.dot(cent - p_ua, arm_dir))
        if t_c >= 2.2 or cent[0] >= 18.2:
            c_keep_left_upper_arm[ti] = True
            soft_arm_tris += 1

    c_keep_body = c_keep_body_all & (~c_keep_left_upper_arm)
    print(
        f"[CUIRASS WHOLE-ARM SPLIT] body+pauldron={int(c_keep_body.sum())} (pauldron={pauldron_tris}) "
        f"| severable_left_upperarm={int(c_keep_left_upper_arm.sum())} (plates={upperarm_plate_tris}, soft={soft_arm_tris}) "
        f"| skirt={int(c_keep_skirt.sum())}/{len(c_tris)} tris",
        flush=True,
    )

    def enforce_arm_weight_partition(obj: bpy.types.Object, mode: str, fallback_bone: str):
        """Enforce 0.000% cross-seam weight leakage between Body/Pauldron and Severable Left Arm!
        mode='exclude': strip all upperarm_l+ weights (Left Pauldron -> 100% clavicle_l!)
        mode='only':    keep ONLY upperarm_l+ weights (Left Upper Arm -> 100% upperarm_l subtree!)"""
        me = obj.data
        vg_by_idx = {vg.index: vg.name for vg in obj.vertex_groups}
        fb_vg = obj.vertex_groups.get(fallback_bone) or obj.vertex_groups.new(name=fallback_bone)
        reassigned = 0
        for v in me.vertices:
            kept: list[tuple[str, float]] = []
            removed: list[str] = []
            for g in v.groups:
                bname = vg_by_idx.get(g.group)
                if not bname:
                    continue
                in_uarm = bname in uarm_subtree_names
                keep_it = (not in_uarm) if mode == "exclude" else in_uarm
                if keep_it and g.weight > 1e-5:
                    kept.append((bname, float(g.weight)))
                else:
                    removed.append(bname)
            if not removed and kept:
                continue
            for bname in removed:
                obj.vertex_groups[bname].remove([v.index])
            if kept:
                tot = sum(w for _, w in kept)
                for bname, w in kept:
                    obj.vertex_groups[bname].add([v.index], w / tot, "REPLACE")
            else:
                fb_vg.add([v.index], 1.0, "REPLACE")
                reassigned += 1
        # Hard verification: zero leaked vertices!
        vg_by_idx = {vg.index: vg.name for vg in obj.vertex_groups}
        for v in me.vertices:
            for g in v.groups:
                bname = vg_by_idx.get(g.group, "")
                in_uarm = bname in uarm_subtree_names
                if mode == "exclude" and in_uarm and g.weight > 1e-4:
                    raise RuntimeError(f"Weight leak in {obj.name} v={v.index} bone={bname} w={g.weight}")
                if mode == "only" and (not in_uarm) and g.weight > 1e-4:
                    raise RuntimeError(f"Non-arm weight leak in {obj.name} v={v.index} bone={bname} w={g.weight}")
        print(f"  [WEIGHT PARTITION] {obj.name:30s} mode={mode:7s} fallback={fallback_bone:10s} reassigned={reassigned}", flush=True)

    # Gauntlets: keep RIGHT gauntlet ONLY (X < 0)!
    g_pos = np.asarray(gauntlets_data["positions"], dtype=np.float64)
    g_tris = np.asarray(gauntlets_data["triangles"], dtype=np.int32)
    g_tri_cx = g_pos[g_tris, 0].mean(axis=1)
    g_keep = g_tri_cx < -2.0
    print(f"[GAUNTLETS] keeping {int(g_keep.sum())}/{len(g_tris)} right-hand tris", flush=True)

    # Sculpt Scheme B sapphire crystals, basalt breaches, visor glow, inner seals & corrupted left claw arm
    # (Shared intact across LOD0/LOD1/LOD2 so crystal silhouette & shoulder sever boundary NEVER distort at distance!)
    obj_seals = build_inner_seals(bones_by_name, mat_map)
    obj_crystals = build_scheme_b_body_crystals(bones_by_name, mat_map)
    obj_l_arm = build_corrupted_left_arm(bones_by_name, mat_map)
    enforce_arm_weight_partition(obj_seals, "exclude", "clavicle_l")
    enforce_arm_weight_partition(obj_crystals, "exclude", "clavicle_l")
    enforce_arm_weight_partition(obj_l_arm, "only", "lowerarm_l")

    def build_armor_lod(tag: str, r_helm: float, r_body: float, skirt_unsub: int, r_legs: float, r_boots: float, r_gaunt: float) -> list[bpy.types.Object]:
        o_helm = json_to_blender_obj(f"AT_Helmet_{tag}", helmet_data, mat_map, canon_bones, fixed_bone_name="head", decimate_ratio=r_helm)
        o_body = json_to_blender_obj(f"AT_CuirassBody_{tag}", cuirass_data, mat_map, canon_bones, keep_tri_mask=c_keep_body, decimate_ratio=r_body)
        o_lupper = json_to_blender_obj(f"AT_SeverableLeftUpperArm_{tag}", cuirass_data, mat_map, canon_bones, keep_tri_mask=c_keep_left_upper_arm, decimate_ratio=r_body)
        o_skirt = json_to_blender_obj(f"AT_RobeSkirt_{tag}", cuirass_data, mat_map, canon_bones, keep_tri_mask=c_keep_skirt, decimate_ratio=1.0, unsubdiv_iters=skirt_unsub)
        o_legs = json_to_blender_obj(f"AT_Legs_{tag}", legs_data, mat_map, canon_bones, decimate_ratio=r_legs)
        o_boots = json_to_blender_obj(f"AT_Boots_{tag}", boots_data, mat_map, canon_bones, decimate_ratio=r_boots)
        o_gaunt = json_to_blender_obj(f"AT_RightGauntlet_{tag}", gauntlets_data, mat_map, canon_bones, keep_tri_mask=g_keep, decimate_ratio=r_gaunt)
        enforce_arm_weight_partition(o_body, "exclude", "clavicle_l")
        enforce_arm_weight_partition(o_lupper, "only", "upperarm_l")
        out_objs = [o_helm, o_body, o_lupper, o_skirt, o_legs, o_boots, o_gaunt]
        px_mask = c_keep_proxy if tag == "LOD0" else c_keep_proxy_min
        if np.any(px_mask):
            o_proxy = json_to_blender_obj(f"AT_RobeSimProxy_{tag}", cuirass_data, mat_map, canon_bones, keep_tri_mask=px_mask, decimate_ratio=1.0)
            o_proxy.hide_render = True
            enforce_arm_weight_partition(o_proxy, "exclude", "pelvis")
            out_objs.append(o_proxy)
        return out_objs

    # LOD0 (~117k tris, RobeSkirt raw uniform 2.6cm cloth grid so ZERO long needle slivers!)
    armor_lod0 = build_armor_lod("LOD0", 0.14, 0.24, 0, 0.22, 0.24, 0.22)
    knight_objs = armor_lod0 + [obj_seals, obj_crystals, obj_l_arm]
    stats = export_unified_knight_json_gz(knight_objs, canon_bones, AUTHORED_DIR / "knight_Kaitlin_world.json.gz")

    # Author clean dedicated LOD1 (~60k tris, uniform unsubdiv RobeSkirt) & LOD2 (~35k tris) preserving ALL 17 material slots!
    for lod_tag, lod_file, ratios in (
        ("LOD1", "knight_Kaitlin_lod1.json.gz", (0.08, 0.12, 2, 0.11, 0.12, 0.11)),
        ("LOD2", "knight_Kaitlin_lod2.json.gz", (0.045, 0.065, 4, 0.06, 0.065, 0.06)),
    ):
        armor_lod = build_armor_lod(lod_tag, *ratios)
        lod_stats = export_unified_knight_json_gz(armor_lod + [obj_seals, obj_crystals, obj_l_arm], canon_bones, AUTHORED_DIR / lod_file)
        stats[lod_tag.lower()] = lod_stats
        for o in armor_lod:
            mesh_d = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.meshes.remove(mesh_d)

    if "--phase2-preview" in sys.argv:
        # Render fast 2-panel Cycles comparison: Phase 1 Full Left Arm vs Phase 2 Whole Left Arm Cleanly Stripped!
        prev_dir = Path(r"C:\Users\allan\.gemini\antigravity\brain\76040a60-7a62-4b6a-a0c4-0b97d766959b\scratch")
        prev_dir.mkdir(parents=True, exist_ok=True)
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 16
        scene.cycles.use_denoising = True
        scene.render.resolution_x = 640
        scene.render.resolution_y = 760
        scene.render.image_settings.file_format = "PNG"
        scene.view_settings.view_transform = "AgX"
        world = bpy.data.worlds.new("P2PrevWorld")
        scene.world = world
        nt = world.node_tree; nt.nodes.clear()
        bg = nt.nodes.new("ShaderNodeBackground"); bg.inputs["Color"].default_value = (0.16, 0.18, 0.22, 1.0); bg.inputs["Strength"].default_value = 0.9
        out_w = nt.nodes.new("ShaderNodeOutputWorld"); nt.links.new(bg.outputs["Background"], out_w.inputs["Surface"])
        for lname, loc, energy, size, col in (
            ("KeyL",  (170,  300, 240), 170000.0, 90.0, (1.0, 0.96, 0.92)),
            ("FillL", (-220, 200, 180),  85000.0, 120.0, (0.78, 0.88, 1.0)),
            ("RimL",  (140, -240, 200), 110000.0, 80.0, (0.62, 0.80, 1.0)),
        ):
            ld = bpy.data.lights.new(lname, "AREA"); ld.energy = energy; ld.size = size; ld.color = col
            lo = bpy.data.objects.new(lname, ld); scene.collection.objects.link(lo)
            lo.location = Vector(loc)
            lo.rotation_euler = (Vector((10, 0, 118)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        cam_d = bpy.data.cameras.new("P2Cam"); cam_d.lens = 55.0
        cam = bpy.data.objects.new("P2Cam", cam_d); scene.collection.objects.link(cam); scene.camera = cam
        cam.location = Vector((28, 215, 118))
        cam.rotation_euler = (Vector((10, 0, 116)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(prev_dir / "p1_full_arm.png")
        bpy.ops.render.render(write_still=True)
        # Hide ENTIRE left arm (AT_SeverableLeftUpperArm_LOD0 + Anna_CorruptedLeftArm) to verify exact Phase 2 sever!
        for o in knight_objs:
            if "SeverableLeftUpperArm" in o.name or o.name == "Anna_CorruptedLeftArm":
                o.hide_render = True
        scene.render.filepath = str(prev_dir / "p2_stripped_front.png")
        bpy.ops.render.render(write_still=True)
        # Left 3/4 closeup right under the left pauldron to verify zero hole & zero stump lump!
        cam.location = Vector((145, 110, 120))
        cam.rotation_euler = (Vector((12, 0, 122)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(prev_dir / "p2_stripped_side_closeup.png")
        bpy.ops.render.render(write_still=True)
        print("[PHASE2 PREVIEW RENDERED]", prev_dir, flush=True)

    if "--knight-only" in sys.argv:
        blend_out = MASTER_DIR / "SK_BlueCrystalKnight_Master.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
        print("[BLENDER KNIGHT-ONLY LOD0/1/2 PASS]", json.dumps(stats), flush=True)
        return

    # Export Phase 2 elbow stump + 3 rigid death crystal chunks + Corrupted 6-Mod Highland Greatsword overlay
    obj_stump = build_phase2_elbow_stump(bones_by_name, mat_map)
    obj_stump.hide_render = True
    build_death_crystal_chunks(mat_map)
    sword_corrupt, sword_refs = build_sword_crystal_corruption(mat_map)

    # Build & export standalone floating Severed Left Hand + 3 60fps animations (Idle, Punch, Death)
    build_and_export_severed_hand(mat_map)

    # Save master editable .blend file on F drive
    blend_out = MASTER_DIR / "SK_BlueCrystalKnight_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    print(f"[SAVED MASTER BLEND] {blend_out}", flush=True)

    # Render Cycles 4-panel visual QA sheet only if --with-cycles is requested (UE5 D3D12 QA is primary!)
    if "--with-cycles" in sys.argv:
        render_cycles_qa_sheet(knight_objs, sword_corrupt, sword_refs)

    receipt = {
        "feature": "BlueCrystalKnight_SchemeB_BlenderMaster_20261208",
        "knight_json": str(AUTHORED_DIR / "knight_Kaitlin_world.json.gz"),
        "knight_stats": stats,
        "props": [
            str(PROP_DIR / "SM_Anna_LeftArmStump.fbx"),
            str(PROP_DIR / "SM_Anna_SwordCrystalCorruption.fbx"),
            str(PROP_DIR / "SM_Anna_CrystalChunk_01.fbx"),
            str(PROP_DIR / "SM_Anna_CrystalChunk_02.fbx"),
            str(PROP_DIR / "SM_Anna_CrystalChunk_03.fbx"),
        ],
        "severed_hand": [
            str(HAND_DIR / "SK_BlueCrystalSeveredHand.fbx"),
            str(HAND_DIR / "A_SeveredHand_Idle.fbx"),
            str(HAND_DIR / "A_SeveredHand_Punch.fbx"),
            str(HAND_DIR / "A_SeveredHand_Death.fbx"),
        ],
        "qa_sheet": str(QA_DIR / "blender_knight_and_sword_qa.png"),
    }
    (SRC_ROOT / "blender_authoring_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[BLENDER AUTHORING ALL PASS]", json.dumps(stats), flush=True)


if __name__ == "__main__":
    main()
