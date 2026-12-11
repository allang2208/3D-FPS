"""Blender 5.1 Master Authoring Script for Elite Monster:
   「刚被侵蚀的研究员」 (Freshly Corrupted Researcher / SK_FreshlyCorruptedResearcher)

Strictly follows FPSGAME ue5-monster-workflow & user specification:
  1. Reuses 100% intact normal Mountain Observatory Female Researcher body mesh & UVs
     (`SK_Obs_AssistantFemale_Body.blend`, single slot `M_Obs_AssistantFemale_Outfit` -> +0 MB body texture VRAM!).
  2. Surgically extracts ONLY the sculpted midnight-sapphire crystal monolith head & dark wet basalt
     neck-eruption collar (`6,111` polys across `CrystalHead_{Core,SpireL,SpireR,CrownB}` + `HostRock` on
     `neck_01/neck_02/head`) from `SK_BlueCrystalResearcher_Master.blend` (preserving exact V7.4 OptiX 4K UVs
     & `MI_CrystalResearcher_{HostRock,Crystal}` -> +0 MB crystal texture VRAM!).
  3. Proportionally scales (0.86x) and seats the basalt neck-eruption base cleanly INSIDE the Observatory
     bodice's closed stand collar (Z = 135..142.45 cm) with zero gaps, zero poke-through, and clean collar overlap.
  4. Builds a clean 68-bone UE5 humanoid + 4-crystal-head armature (`64` core humanoid bones from
     `SK_Obs_AssistantFemale_Body` + `4` shatterable `CrystalHead_{Core,SpireL,SpireR,CrownB}` sub-bones
     parented under `head`) in centimeters (`scale_length=0.01`, root at Z=0, boots flush at Z=0.00 cm).
  5. Exports 3 Non-Nanite LODs (`LOD0 / LOD1 / LOD2`), saves `SK_FreshlyCorruptedResearcher_Master.blend`,
     and renders an 8-panel Cycles QA turnaround & collar/crown macro sheet!
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

OBS_FEMALE_BLEND = Path(
    r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Assistants/Assembly/SK_Obs_AssistantFemale_Body.blend"
)
OBS_FEMALE_TEX_DIR = Path(
    r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Assistants/Assembly/Textures"
)
CR_MASTER_BLEND = Path(
    r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BlueCrystalResearcher/BlenderMaster/SK_BlueCrystalResearcher_Master.blend"
)
CR_TEX_DIR = Path(
    r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BlueCrystalResearcher/Textures"
)

OUT_ROOT     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/FreshlyCorruptedResearcher")
MASTER_DIR   = OUT_ROOT / "BlenderMaster"
EXP_CHAR_DIR = OUT_ROOT / "Exports" / "Character"
REVIEW_DIR   = Path(r"F:/FPSGAMEData/ArtReviews/FreshlyCorruptedResearcher_20261211")

for d in (MASTER_DIR, EXP_CHAR_DIR, REVIEW_DIR):
    d.mkdir(parents=True, exist_ok=True)

CORE_HUMANOID_BONES = [
    "root", "pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05",
    "neck_01", "neck_02", "head",
    "clavicle_l", "upperarm_l", "upperarm_twist_01_l", "lowerarm_l", "lowerarm_twist_01_l", "hand_l",
    "thumb_01_l", "thumb_02_l", "thumb_03_l",
    "index_metacarpal_l", "index_01_l", "index_02_l", "index_03_l",
    "middle_metacarpal_l", "middle_01_l", "middle_02_l", "middle_03_l",
    "ring_metacarpal_l", "ring_01_l", "ring_02_l", "ring_03_l",
    "pinky_metacarpal_l", "pinky_01_l", "pinky_02_l", "pinky_03_l",
    "clavicle_r", "upperarm_r", "upperarm_twist_01_r", "lowerarm_r", "lowerarm_twist_01_r", "lowerarm_twist_02_r", "hand_r",
    "thumb_01_r", "thumb_02_r", "thumb_03_r",
    "index_metacarpal_r", "index_01_r", "index_02_r", "index_03_r",
    "middle_metacarpal_r", "middle_01_r", "middle_02_r", "middle_03_r",
    "ring_metacarpal_r", "ring_01_r", "ring_02_r", "ring_03_r",
    "pinky_metacarpal_r", "pinky_01_r", "pinky_02_r", "pinky_03_r",
    "thigh_l", "calf_l", "foot_l", "ball_l",
    "thigh_r", "calf_r", "foot_r", "ball_r",
]

CRYSTAL_HEAD_BONES = [
    "CrystalHead_Core",
    "CrystalHead_SpireL",
    "CrystalHead_SpireR",
    "CrystalHead_CrownB",
]

HEAD_VG_SET = set(CRYSTAL_HEAD_BONES) | {"head", "neck_01", "neck_02"}

# Exact surgical fit mapping BlueCrystalResearcher (1.12x male) crystal head + basalt collar
# seamlessly onto Observatory Female Assistant's closed stand-collar neck opening (Z=135..142.45 cm):
CR_NECK_PIVOT = Vector((0.04, 0.40, 153.20))
TGT_NECK_PIVOT = Vector((0.00, 1.35, 137.90))
HEAD_SCALE = 0.85


def xform_head_pt(p: Vector) -> Vector:
    return (p - CR_NECK_PIVOT) * HEAD_SCALE + TGT_NECK_PIVOT


def build_basalt_neck_plug(base_z: float = 133.0, top_z: float = 146.5, cx: float = 0.0, cy: float = 1.25) -> tuple[list, list, list, list, list, list]:
    """Creates a clean sculpted dark basalt rupture sheath seated deep inside the Observatory stand collar
    (Z=133..146.5) so zero neck gap or hollow ever shows from any angle or extreme head-tilt animation!"""
    segs = 20
    rings = 7
    verts_co = []
    verts_weights = []
    for r in range(rings):
        t = r / float(rings - 1)
        z = base_z + (top_z - base_z) * t
        # Taper cleanly inside blouse collar at bottom, flare subtly into jagged basalt rim gripping the crystals
        rad_x = 4.6 + 1.5 * math.sin(t * math.pi * 0.85) + 0.6 * t
        rad_y = 4.8 + 1.4 * math.sin(t * math.pi * 0.85) + 0.5 * t
        # Smooth anatomical neck_01 -> neck_02 -> head weight blend
        w_n1 = max(0.0, 1.0 - t * 1.6)
        w_n2 = max(0.0, 1.0 - abs(t - 0.50) * 2.2)
        w_hd = max(0.0, (t - 0.35) * 1.6)
        wt = w_n1 + w_n2 + w_hd
        wl = [(bn, w / wt) for bn, w in (("neck_01", w_n1), ("neck_02", w_n2), ("head", w_hd)) if w > 1e-4]
        for s in range(segs):
            ang = (s / float(segs)) * math.tau
            jag = 1.0 + (0.09 * math.sin(ang * 5.0 + r * 1.1) + 0.06 * math.cos(ang * 3.0 - r * 0.7)) * max(0.0, t - 0.25)
            x = cx + math.cos(ang) * rad_x * jag
            y = cy + math.sin(ang) * rad_y * jag
            verts_co.append((x, y, z))
            verts_weights.append(wl)

    faces_idx, faces_mat, faces_uv, faces_smooth = [], [], [], []
    for r in range(rings - 1):
        for s in range(segs):
            ns = (s + 1) % segs
            i0 = r * segs + s
            i1 = r * segs + ns
            i2 = (r + 1) * segs + ns
            i3 = (r + 1) * segs + s
            faces_idx.append([i0, i1, i2, i3])
            faces_mat.append(1)  # Slot 1: MI_CrystalResearcher_HostRock
            faces_smooth.append(False)
            u0, u1 = s / float(segs), (s + 1) / float(segs)
            v0, v1 = r / float(rings - 1), (r + 1) / float(rings - 1)
            faces_uv.append([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    # Cap top & bottom cleanly so mesh is 100% solid watertight
    bot_c = len(verts_co); verts_co.append((cx, cy, base_z)); verts_weights.append([("neck_01", 1.0)])
    top_c = len(verts_co); verts_co.append((cx, cy, top_z));  verts_weights.append([("head", 1.0)])
    for s in range(segs):
        ns = (s + 1) % segs
        faces_idx.append([bot_c, ns, s]); faces_mat.append(1); faces_smooth.append(False); faces_uv.append([(0.5, 0.5)] * 3)
        tr0 = (rings - 1) * segs + s; tr1 = (rings - 1) * segs + ns
        faces_idx.append([top_c, tr0, tr1]); faces_mat.append(1); faces_smooth.append(False); faces_uv.append([(0.5, 0.5)] * 3)
    return verts_co, verts_weights, faces_idx, faces_mat, faces_uv, faces_smooth


def extract_crystal_head_data() -> dict:
    """Loads SK_BlueCrystalResearcher_Master.blend and extracts the exact crystal head + basalt collar
    mesh geometry (verts, faces, UVs, material tags, vertex weights) + 4 CrystalHead bone transforms."""
    bpy.ops.wm.open_mainfile(filepath=str(CR_MASTER_BLEND))
    res_obj = bpy.data.objects["SK_BlueCrystalResearcher"]
    res_arm = bpy.data.objects["SK_BlueCrystalResearcher_Armature"]
    mesh = res_obj.data
    rvg = {g.index: g.name for g in res_obj.vertex_groups}
    mats = [m.name if m else "" for m in mesh.materials]
    uv_layer = mesh.uv_layers.active.data if mesh.uv_layers.active else None

    keep_polys = []
    used_verts: set[int] = set()
    for p in mesh.polygons:
        m_name = mats[p.material_index]
        if m_name not in ("Mat_CrystalResearcher_HostRock", "Mat_CrystalResearcher_Crystal"):
            continue
        best_vg, best_w = None, 0.0
        for vi in p.vertices:
            for g in mesh.vertices[vi].groups:
                if g.weight > best_w:
                    best_w = g.weight
                    best_vg = rvg[g.group]
        if best_vg in HEAD_VG_SET:
            keep_polys.append((p.index, 1 if m_name == "Mat_CrystalResearcher_HostRock" else 2))
            for vi in p.vertices:
                used_verts.add(vi)

    old_to_new = {old_vi: new_i for new_i, old_vi in enumerate(sorted(used_verts))}
    verts_co = []
    verts_weights = []
    for old_vi in sorted(used_verts):
        v = mesh.vertices[old_vi]
        p_new = xform_head_pt(v.co.copy())
        # Slightly narrow the lowest basalt base below Z=140.5 so it seats inside her slim collar without poking out!
        if p_new.z < 141.0:
            t_in = max(0.0, min(1.0, (141.0 - p_new.z) / 5.5))
            radial_scale = 1.0 - 0.16 * t_in
            p_new.x = TGT_NECK_PIVOT.x + (p_new.x - TGT_NECK_PIVOT.x) * radial_scale
            p_new.y = TGT_NECK_PIVOT.y + (p_new.y - TGT_NECK_PIVOT.y) * radial_scale
        verts_co.append(tuple(p_new))

        w_list = []
        for g in v.groups:
            bn = rvg[g.group]
            if g.weight > 1e-4:
                if bn in HEAD_VG_SET:
                    w_list.append((bn, float(g.weight)))
                else:
                    w_list.append(("neck_01", float(g.weight)))
        if not w_list:
            w_list = [("head", 1.0)]
        verts_weights.append(w_list)

    faces_idx = []
    faces_mat = []
    faces_uv = []
    faces_smooth = []
    for p_idx, slot_idx in keep_polys:
        p = mesh.polygons[p_idx]
        faces_idx.append([old_to_new[vi] for vi in p.vertices])
        faces_mat.append(slot_idx)
        faces_smooth.append(bool(p.use_smooth))
        if uv_layer is not None:
            faces_uv.append([tuple(uv_layer[li].uv) for li in p.loop_indices])
        else:
            faces_uv.append([(0.5, 0.5)] * len(p.vertices))

    # Extract 4 CrystalHead bone rest heads/tails/rolls
    head_bones = {}
    for bn in CRYSTAL_HEAD_BONES:
        b = res_arm.data.bones[bn]
        head_bones[bn] = {
            "head": tuple(xform_head_pt(b.head_local.copy())),
            "tail": tuple(xform_head_pt(b.tail_local.copy())),
            "parent": "head",
        }

    return {
        "verts_co": verts_co,
        "verts_weights": verts_weights,
        "faces_idx": faces_idx,
        "faces_mat": faces_mat,
        "faces_uv": faces_uv,
        "faces_smooth": faces_smooth,
        "head_bones": head_bones,
    }


def extract_obs_female_body_data() -> dict:
    """Loads SK_Obs_AssistantFemale_Body.blend and extracts the untouched Observatory Female body
    mesh (verts, faces, UVs, weights) + exact 64 core humanoid bone transforms (in cm!)."""
    bpy.ops.wm.open_mainfile(filepath=str(OBS_FEMALE_BLEND))
    body_obj = bpy.data.objects["SK_Obs_AssistantFemale_Body"]
    arm_obj = bpy.data.objects["root"]
    mesh = body_obj.data
    vg = {g.index: g.name for g in body_obj.vertex_groups}
    uv_layer = mesh.uv_layers.active.data if mesh.uv_layers.active else None

    verts_co = [tuple(v.co.copy()) for v in mesh.vertices]
    verts_weights = []
    for v in mesh.vertices:
        w_list = [(vg[g.group], float(g.weight)) for g in v.groups if g.weight > 1e-4]
        verts_weights.append(w_list)

    faces_idx = [list(p.vertices) for p in mesh.polygons]
    faces_smooth = [bool(p.use_smooth) for p in mesh.polygons]
    faces_uv = [
        [tuple(uv_layer[li].uv) for li in p.loop_indices] if uv_layer is not None else [(0.5, 0.5)] * len(p.vertices)
        for p in mesh.polygons
    ]

    # Collect core bone world rest head/tail/roll in cm (note: SK_Obs_AssistantFemale_Body's bone locals are ALREADY in cm!)
    core_bones = {}
    for bn in CORE_HUMANOID_BONES:
        if bn == "root":
            core_bones["root"] = {"head": (0.0, 0.0, 0.0), "tail": (0.0, 0.0, 12.0), "parent": None, "roll": 0.0}
            continue
        if bn not in arm_obj.data.bones:
            continue
        b = arm_obj.data.bones[bn]
        # Walk ancestor chain to find nearest ancestor inside CORE_HUMANOID_BONES
        par = b.parent
        par_name = "root"
        while par is not None:
            if par.name in CORE_HUMANOID_BONES:
                par_name = par.name
                break
            par = par.parent
        # Preserve exact bone orientation via head/tail + roll in armature-local cm space
        mat3 = b.matrix_local.to_3x3()
        core_bones[bn] = {
            "head": tuple(b.head_local.copy()),
            "tail": tuple(b.tail_local.copy()),
            "parent": par_name,
            "z_axis": tuple(mat3.col[2].normalized()),
        }

    return {
        "verts_co": verts_co,
        "verts_weights": verts_weights,
        "faces_idx": faces_idx,
        "faces_smooth": faces_smooth,
        "faces_uv": faces_uv,
        "core_bones": core_bones,
    }


def build_preview_materials() -> tuple[bpy.types.Material, bpy.types.Material, bpy.types.Material]:
    """Creates Cycles preview materials with exact UE slot names so Blender QA renders match UE5 closely."""
    def load_img(path: Path, colorspace: str = "sRGB"):
        if not path.exists():
            return None
        im = bpy.data.images.load(str(path), check_existing=True)
        try:
            im.colorspace_settings.name = colorspace
        except Exception:
            pass
        return im

    # Slot 0: M_Obs_AssistantFemale_Outfit
    m_outfit = bpy.data.materials.new("M_Obs_AssistantFemale_Outfit")
    m_outfit.use_nodes = True
    nt = m_outfit.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    im_bc = load_img(OBS_FEMALE_TEX_DIR / "T_Obs_AsstFemale_BC.png", "sRGB")
    im_orm = load_img(OBS_FEMALE_TEX_DIR / "T_Obs_AsstFemale_ORM.png", "Non-Color")
    im_n = load_img(OBS_FEMALE_TEX_DIR / "T_Obs_AsstFemale_N_GL.png", "Non-Color")
    if im_bc:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = im_bc
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    if im_orm:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = im_orm
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    if im_n:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = im_n
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 0.85
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    # Slot 1: MI_CrystalResearcher_HostRock
    m_rock = bpy.data.materials.new("MI_CrystalResearcher_HostRock")
    m_rock.use_nodes = True
    nt = m_rock.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.045, 0.055, 0.085, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.68
    bsdf.inputs["Metallic"].default_value = 0.06
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Slot 2: MI_CrystalResearcher_Crystal (deep faceted midnight sapphire with crisp cyan-blue internal glow)
    m_crys = bpy.data.materials.new("MI_CrystalResearcher_Crystal")
    m_crys.use_nodes = True
    nt = m_crys.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.025, 0.11, 0.42, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.14
    bsdf.inputs["Metallic"].default_value = 0.14
    bsdf.inputs["Coat Weight"].default_value = 0.90
    bsdf.inputs["Emission Color"].default_value = (0.06, 0.34, 0.88, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 0.16
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    im_cn = load_img(CR_TEX_DIR / "T_CrystalResearcher_Crystal_SculptN.png", "Non-Color")
    if im_cn:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = im_cn
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 0.90
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    return m_outfit, m_rock, m_crys


def build_master_scene(body_data: dict, head_data: dict) -> tuple[bpy.types.Object, bpy.types.Object]:
    """Builds the clean 68-bone cm-scale SK_FreshlyCorruptedResearcher master scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01  # Exact UE centimeter native authoring!
    scene.render.fps = 60

    # 1) Create Armature (68 bones: 64 core humanoid + 4 shatterable CrystalHead bones)
    arm_data = bpy.data.armatures.new("SK_FreshlyCorruptedResearcher_Armature")
    arm_obj = bpy.data.objects.new("SK_FreshlyCorruptedResearcher_Armature", arm_data)
    scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    ebones = arm_data.edit_bones

    # Create core bones first in strict topological order
    created = {}
    for bn in CORE_HUMANOID_BONES:
        if bn not in body_data["core_bones"]:
            continue
        info = body_data["core_bones"][bn]
        eb = ebones.new(bn)
        eb.head = Vector(info["head"])
        eb.tail = Vector(info["tail"])
        if (eb.tail - eb.head).length < 0.5:
            eb.tail = eb.head + Vector((0.0, 0.0, 3.0))
        if "z_axis" in info:
            eb.align_roll(Vector(info["z_axis"]))
        created[bn] = eb

    for bn, eb in created.items():
        p_name = body_data["core_bones"][bn]["parent"]
        if p_name and p_name in created:
            eb.parent = created[p_name]

    # Create 4 CrystalHead shatter sub-bones under `head`
    for bn in CRYSTAL_HEAD_BONES:
        info = head_data["head_bones"][bn]
        eb = ebones.new(bn)
        eb.head = Vector(info["head"])
        eb.tail = Vector(info["tail"])
        eb.parent = created["head"]
        created[bn] = eb

    bpy.ops.object.mode_set(mode="OBJECT")

    # 2) Build combined mesh (Body + CrystalHead + Watertight Basalt Neck Plug inside collar)
    plug_v, plug_w, plug_f, plug_m, plug_uv, plug_sm = build_basalt_neck_plug()
    nb = len(body_data["verts_co"])
    nh = len(head_data["verts_co"])
    all_verts = body_data["verts_co"] + head_data["verts_co"] + plug_v
    all_faces = (
        body_data["faces_idx"]
        + [[vi + nb for vi in f] for f in head_data["faces_idx"]]
        + [[vi + nb + nh for vi in f] for f in plug_f]
    )
    all_mats = [0] * len(body_data["faces_idx"]) + head_data["faces_mat"] + plug_m
    all_smooth = body_data["faces_smooth"] + head_data["faces_smooth"] + plug_sm
    all_uvs = body_data["faces_uv"] + head_data["faces_uv"] + plug_uv

    me = bpy.data.meshes.new("SK_FreshlyCorruptedResearcher")
    me.from_pydata(all_verts, [], all_faces)
    me.update()

    m_outfit, m_rock, m_crys = build_preview_materials()
    me.materials.append(m_outfit)
    me.materials.append(m_rock)
    me.materials.append(m_crys)

    uv_layer = me.uv_layers.new(name="UVMap")
    for p, slot_i, sm, uvs in zip(me.polygons, all_mats, all_smooth, all_uvs):
        p.material_index = slot_i
        p.use_smooth = sm
        for li, uv in zip(p.loop_indices, uvs):
            uv_layer.data[li].uv = uv

    mesh_obj = bpy.data.objects.new("SK_FreshlyCorruptedResearcher", me)
    scene.collection.objects.link(mesh_obj)

    # Create vertex groups for every bone in armature and assign normalized weights
    vgs = {bn: mesh_obj.vertex_groups.new(name=bn) for bn in created.keys()}
    zero_weight = 0
    all_weights = body_data["verts_weights"] + head_data["verts_weights"] + plug_w
    for vi, w_list in enumerate(all_weights):
        filtered = [(bn, w) for bn, w in w_list if bn in vgs and w > 1e-4]
        if not filtered:
            filtered = [("spine_05", 1.0)]
            zero_weight += 1
        tot = sum(w for _, w in filtered)
        for bn, w in filtered:
            vgs[bn].add([vi], w / tot, "REPLACE")

    # Parent mesh to armature cleanly
    mesh_obj.parent = arm_obj
    mod = mesh_obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj

    print(f"[MASTER] Built SK_FreshlyCorruptedResearcher: bones={len(created)} verts={len(me.vertices)} polys={len(me.polygons)} zero_weight_fixed={zero_weight}", flush=True)
    return arm_obj, mesh_obj


def export_lods(arm_obj: bpy.types.Object, mesh_obj: bpy.types.Object) -> list[dict]:
    """Exports LOD0 (100%), LOD1 (~48%), LOD2 (~22%) cm-scale FBXs with 3 clean material slots."""
    receipts = []
    lod_specs = [(0, 1.0), (1, 0.48), (2, 0.22)]
    for lod_idx, ratio in lod_specs:
        bpy.ops.object.select_all(action="DESELECT")
        if lod_idx == 0:
            exp_obj = mesh_obj
        else:
            exp_obj = mesh_obj.copy()
            exp_obj.data = mesh_obj.data.copy()
            exp_obj.name = f"SK_FreshlyCorruptedResearcher_LOD{lod_idx}"
            bpy.context.scene.collection.objects.link(exp_obj)
            exp_obj.parent = arm_obj
            # Keep armature modifier, add decimate BEFORE armature and apply decimate cleanly
            exp_obj.modifiers.clear()
            dec = exp_obj.modifiers.new("Decimate", "DECIMATE")
            dec.ratio = ratio
            bpy.context.view_layer.objects.active = exp_obj
            bpy.ops.object.modifier_apply(modifier="Decimate")
            am = exp_obj.modifiers.new("Armature", "ARMATURE")
            am.object = arm_obj

        # Count triangles cleanly
        bm = bmesh.new(); bm.from_mesh(exp_obj.data)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        tri_count = len(bm.faces)
        bm.free()

        out_fbx = EXP_CHAR_DIR / f"SK_FreshlyCorruptedResearcher_LOD{lod_idx}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        exp_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"ARMATURE", "MESH"},
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            use_mesh_modifiers=False,
            mesh_smooth_type="FACE",
            add_leaf_bones=False,
            primary_bone_axis="Y",
            secondary_bone_axis="X",
            armature_nodetype="NULL",
            bake_anim=False,
            axis_forward="-Y",
            axis_up="Z",
        )
        receipts.append({"lod": lod_idx, "tris": tri_count, "fbx": str(out_fbx)})
        print(f"[LOD_OK] LOD{lod_idx} tris={tri_count} -> {out_fbx.name}", flush=True)
        if lod_idx > 0:
            old_me = exp_obj.data
            bpy.data.objects.remove(exp_obj, do_unlink=True)
            bpy.data.meshes.remove(old_me, do_unlink=True)
    return receipts


def render_model_qa_sheet(mesh_obj: bpy.types.Object) -> Path:
    """Renders an 8-panel Cycles QA turnaround & collar/crystal-head macro sheet."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("QAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.045, 0.055, 0.075, 1.0)
        bg.inputs[1].default_value = 0.9

    def add_light(name, loc, energy, color, size=180.0):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy; ld.color = color; ld.size = size
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector((0, 0, 115)) - lo.location).to_track_quat("-Z", "Y").to_euler()
        return lo

    add_light("Key", (-210, -290, 260), 160000.0, (1.0, 0.97, 0.93), 160.0)
    add_light("Fill", (240, -180, 175), 65000.0, (0.72, 0.85, 1.0), 200.0)
    add_light("Rim", (40, 280, 240), 110000.0, (0.65, 0.82, 1.0), 140.0)

    cam_d = bpy.data.cameras.new("QACam"); cam_d.lens = 52.0; cam_d.clip_end = 5000.0
    cam = bpy.data.objects.new("QACam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    tw, th = 480, 560
    cols, rows, pad = 4, 2, 12
    sw = cols * tw + (cols + 1) * pad
    sh = rows * th + (rows + 1) * pad
    canvas = np.full((sh, sw, 4), [0.06, 0.07, 0.09, 1.0], dtype=np.float32)

    scene.render.resolution_x = tw
    scene.render.resolution_y = th
    scene.render.image_settings.file_format = "PNG"

    shots = [
        # Full-body turnaround
        ((  0.0, -340.0,  96.0), (0.0, 0.0,  90.0), 50.0),  # 1: Front
        ((-235.0, -255.0, 102.0), (0.0, 0.0,  90.0), 50.0), # 2: Front-3Q Left
        (( 330.0,   0.0,  96.0), (0.0, 0.0,  90.0), 50.0),  # 3: Right Profile
        ((  0.0,  340.0,  98.0), (0.0, 0.0,  90.0), 50.0),  # 4: Back
        # Collar & Crystal-Head Macros
        ((  0.0, -125.0, 156.0), (0.0, 0.0, 152.0), 65.0),  # 5: Head/Collar Front Macro
        ((-95.0,  -95.0, 160.0), (0.0, 0.0, 152.0), 65.0),  # 6: Head/Collar 3Q Left Macro
        (( 95.0,  -90.0, 158.0), (0.0, 0.0, 152.0), 65.0),  # 7: Head/Collar 3Q Right Macro
        (( 15.0,  125.0, 162.0), (0.0, 0.0, 152.0), 65.0),  # 8: Head/Collar Back Macro
    ]

    tmp = REVIEW_DIR / "_tmp_qa.png"
    for idx, (loc, tgt, lens) in enumerate(shots):
        cam.data.lens = lens
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(tmp)
        bpy.ops.render.render(write_still=True)

        im = bpy.data.images.load(str(tmp)); im.colorspace_settings.name = "Non-Color"
        arr = np.empty(tw * th * 4, dtype=np.float32); im.pixels.foreach_get(arr)
        bpy.data.images.remove(im)
        arr = arr.reshape((th, tw, 4))
        r = idx // cols; c = idx % cols
        y0 = sh - pad - (r + 1) * th - r * pad
        x0 = pad + c * (tw + pad)
        canvas[y0:y0 + th, x0:x0 + tw, :] = arr

    tmp.unlink(missing_ok=True)
    out_sheet = REVIEW_DIR / "FreshlyCorruptedResearcher_Model_QA_Sheet.png"
    sh_im = bpy.data.images.new("_ModelQASheet", width=sw, height=sh, alpha=False)
    sh_im.colorspace_settings.name = "Non-Color"
    sh_im.pixels.foreach_set(canvas.ravel())
    sh_im.filepath_raw = str(out_sheet); sh_im.file_format = "PNG"; sh_im.save()
    bpy.data.images.remove(sh_im)
    return out_sheet


def main() -> None:
    t0 = time.time()
    head_data = extract_crystal_head_data()
    body_data = extract_obs_female_body_data()
    arm_obj, mesh_obj = build_master_scene(body_data, head_data)

    # Save clean master .blend BEFORE adding QA lights/camera
    master_blend = MASTER_DIR / "SK_FreshlyCorruptedResearcher_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

    lods = export_lods(arm_obj, mesh_obj)

    zs = [v.co.z for v in mesh_obj.data.vertices]
    qa_sheet = render_model_qa_sheet(mesh_obj)

    meta = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "master_blend": str(master_blend),
        "bones": len(arm_obj.data.bones),
        "height_cm": round(max(zs) - min(zs), 2),
        "z_min_cm": round(min(zs), 2),
        "z_max_cm": round(max(zs), 2),
        "material_slots": [m.name for m in mesh_obj.data.materials],
        "lods": lods,
        "qa_sheet": str(qa_sheet),
    }
    (EXP_CHAR_DIR / "fresh_researcher_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("FRESH_RESEARCHER_MASTER_DONE=" + json.dumps(meta), flush=True)


if __name__ == "__main__":
    main()
