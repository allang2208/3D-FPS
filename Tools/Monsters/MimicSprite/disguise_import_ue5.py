"""UE 5.8 headless (-nullrhi) importer for the mimicCaller (「模仿声音的求救者」) disguise kit of Boss 「拟态魔晶」.

Run ONLY through the batch-mutex wrapper Tools/Monsters/MimicSprite/run_disguise_import.ps1.

Packages (/Game/Monsters/MineZombies/MimicSprite/...):
  Animations/A_MimicSprite_DisguiseHuddle | A_MimicSprite_DisguiseAwaken | A_MimicSprite_BurnRetreat  (60 fps, SK_MimicSprite_Skeleton)
  Meshes/SM_MimicSprite_BackCrystalCluster | SM_MimicSprite_BackLimb      (Non-Nanite, 3 LODs, NoCollision)
  Materials/M_MimicSprite_BackCrystal (EmissiveStrength=0 default, EmissiveColor, PulseSpeed)
  Materials/MI_MimicSprite_CrystalDormant (child of MI_MimicSprite_Crystal's parent, glow 0, darkened)
+ cavern props via Tools/WorldGeneration/QuarryCavern/MimicCaller/import_mimiccaller_props_ue5.py
Writes:
  F:/FPSGAMEData/ArtProduction/MimicCaller/V1_20261211/ue5_mimic_disguise_import_receipt.json
  Content/ColdSteelData/mimic_caller_disguise_rig.json   (runtime contract read by AMimicCallerEncounter::LoadDisguiseRig)
"""
from __future__ import annotations

import importlib.util
import json
import math
import time
from pathlib import Path

import unreal as u

DISG = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MimicSprite/Disguise")
REPORT = DISG / "disguise_authoring_report.json"
RECEIPT = Path(r"F:/FPSGAMEData/ArtProduction/MimicCaller/V1_20261211/ue5_mimic_disguise_import_receipt.json")
RUNTIME_JSON = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())) / "ColdSteelData" / "mimic_caller_disguise_rig.json"
PROPS_MODULE = Path(r"D:/FPS3D/FPSGAME/Tools/WorldGeneration/QuarryCavern/MimicCaller/import_mimiccaller_props_ue5.py")

ROOT = "/Game/Monsters/MineZombies/MimicSprite"
DST_ANIM = f"{ROOT}/Animations"
DST_MESH = f"{ROOT}/Meshes"
DST_MAT = f"{ROOT}/Materials"
SK_PATH = f"{DST_MESH}/SK_MimicSprite"
IDLE_PATH = f"{DST_ANIM}/A_MimicSprite_Idle"
BODY_MI_PATH = f"{DST_MAT}/MI_MimicSprite_Crystal"
LIT_EMISSIVE_STRENGTH = 8.0

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
EAL = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary

spec = importlib.util.spec_from_file_location("mimiccaller_props", str(PROPS_MODULE))
props = importlib.util.module_from_spec(spec)
spec.loader.exec_module(props)
SM_SUB = props.SM_SUB


def must_load(path):
    obj = u.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Required UE asset missing: {path}")
    return obj


# ----------------------------------------------------------------------------------------------------------------------
def import_anim(fbx: Path, name: str, skel, sk):
    if not fbx.exists():
        raise FileNotFoundError(fbx)
    EAL.make_directory(DST_ANIM)
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.import_mesh = False
    opts.import_as_skeletal = False
    opts.import_animations = True
    opts.import_materials = False
    opts.import_textures = False
    opts.skeleton = skel
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    ao = opts.anim_sequence_import_data
    for k, v in (("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME), ("import_meshes_in_bone_hierarchy", False),
                 ("use_default_sample_rate", False), ("custom_sample_rate", 60), ("import_bone_tracks", True),
                 ("remove_redundant_keys", False), ("convert_scene", True), ("convert_scene_unit", False), ("import_uniform_scale", 1.0)):
        try:
            ao.set_editor_property(k, v)
        except Exception:
            pass
    task = u.AssetImportTask()
    task.filename = str(fbx)
    task.destination_path = DST_ANIM
    task.destination_name = name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])
    anim = must_load(f"{DST_ANIM}/{name}")
    try:
        anim.set_editor_property("preview_mesh", sk)
    except Exception:
        pass
    for k, v in (("enable_root_motion", False), ("force_root_lock", False)):
        try:
            anim.set_editor_property(k, v)
        except Exception:
            pass
    props.save_strict(anim, name)
    return anim


# ----------------------------------------------------------------------------------------------------------------------
def build_back_crystal_material():
    m = props.fresh_material(DST_MAT, "M_MimicSprite_BackCrystal")
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", False)
    vc = props.node(m, u.MaterialExpressionVertexColor, -900, -120)
    tm = props.node(m, u.MaterialExpressionTime, -900, -20)
    es = props.scalar(m, "EmissiveStrength", 0.0, -900, 80)
    ec = props.vector(m, "EmissiveColor", (0.55, 0.15, 1.0), -900, 160)
    ps = props.scalar(m, "PulseSpeed", 2.2, -900, 260)
    br = props.scalar(m, "BaseRoughness", 0.44, -900, 340)
    bt = props.vector(m, "BaseTint", (0.011, 0.009, 0.017), -900, 420)
    bc = props.custom(m, "MimicBack_Base", "return BT.rgb * (0.70 + 0.55*VC.g) * (1.0 + 0.45*VC.r);",
                      {"BT": (bt, ""), "VC": (vc, "")}, 3, -420, -160)
    rough = props.custom(m, "MimicBack_Rough", "return clamp(BR + (VC.g - 0.5)*0.14 - VC.r*0.05, 0.22, 0.85);",
                         {"BR": (br, ""), "VC": (vc, "")}, 1, -420, -40)
    # EmissiveStrength is a pure multiplier -> emissive is exactly 0 when EmissiveStrength == 0
    em = props.custom(m, "MimicBack_Emissive",
                      "float pulse = 0.80 + 0.20 * sin(T * PS + VC.g * 6.2832);\n"
                      "return EC.rgb * ES * (0.25 + 0.75 * saturate(VC.r)) * pulse;",
                      {"EC": (ec, ""), "ES": (es, ""), "PS": (ps, ""), "T": (tm, ""), "VC": (vc, "")}, 3, -420, 100)
    props.out(bc, "MP_BASE_COLOR")
    props.out(rough, "MP_ROUGHNESS")
    props.out(em, "MP_EMISSIVE_COLOR")
    props.out(props.node(m, u.MaterialExpressionConstant, -420, 240, r=0.38), "MP_SPECULAR")
    st = props.compile_check(m, "M_MimicSprite_BackCrystal")
    props.save_strict(m, "M_MimicSprite_BackCrystal")
    return m, st


def build_dormant_mi():
    body_mi = must_load(BODY_MI_PATH)
    parent = body_mi.get_editor_property("parent")
    if parent is None:
        raise RuntimeError("MI_MimicSprite_Crystal has no parent")
    name = "MI_MimicSprite_CrystalDormant"
    path = f"{DST_MAT}/{name}"
    mi = u.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, DST_MAT, u.MaterialInstanceConstant,
                                                                                     u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    scal = [str(n) for n in MEL.get_scalar_parameter_names(parent)]
    vecs = [str(n) for n in MEL.get_vector_parameter_names(parent)]
    want_s = {"EmissiveStrength": 0.0, "GlowBoost": 0.0, "BaseRoughness": 0.42}
    want_v = {"CoreDeepColor": (0.004, 0.005, 0.008), "BodyMidColor": (0.011, 0.013, 0.019), "TipTransColor": (0.022, 0.026, 0.036),
              "RimSpecTint": (0.10, 0.11, 0.13), "InnerGlowColor": (0.0, 0.0, 0.0)}
    changed = {}
    for k, v in want_s.items():
        if k in scal:
            MEL.set_material_instance_scalar_parameter_value(mi, k, v)
            changed[k] = v
    for k, v in want_v.items():
        if k in vecs:
            MEL.set_material_instance_vector_parameter_value(mi, k, u.LinearColor(v[0], v[1], v[2], 1.0))
            changed[k] = list(v)
    MEL.update_material_instance(mi)
    props.save_strict(mi, name)
    return mi, parent.get_path_name(), changed, {"scalar": scal, "vector": vecs}


def import_attachment_mesh(fbx: Path, name: str, mat):
    sm = props.import_static(fbx, name, DST_MESH)
    props.assign_material(sm, mat)
    props.set_nanite(sm, False)
    props.set_three_lods(sm, (1.0, 0.5, 0.25), (1.0, 0.25, 0.08))
    props.no_collision(sm)
    props.save_strict(sm, name)
    return sm


# ----------------------------------------------------------------------------------------------------------------------
# Blender -> UE frame mapping and bone-relative transforms
# ----------------------------------------------------------------------------------------------------------------------
def mat3_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def mat3_T(a):
    return [[a[j][i] for j in range(3)] for i in range(3)]


def mat3_vec(a, v):
    return [sum(a[i][k] * v[k] for k in range(3)) for i in range(3)]


CANDIDATES = []
for perm in ((0, 1, 2), (1, 0, 2)):
    for sx in (1, -1):
        for sy in (1, -1):
            M = [[0.0] * 3 for _ in range(3)]
            M[0][perm[0]] = float(sx)
            M[1][perm[1]] = float(sy)
            M[2][2] = 1.0
            CANDIDATES.append(M)


def fit_mapping(blender_pts, ue_pts):
    best = None
    for M in CANDIDATES:
        err = max(math.dist(mat3_vec(M, b), e) for b, e in zip(blender_pts, ue_pts))
        if best is None or err < best[1]:
            best = (M, err)
    return best


def q_to_mat(q: u.Quat):
    cols = [q.rotate_vector(u.Vector(1, 0, 0)), q.rotate_vector(u.Vector(0, 1, 0)), q.rotate_vector(u.Vector(0, 0, 1))]
    return [[cols[c].x if r == 0 else cols[c].y if r == 1 else cols[c].z for c in range(3)] for r in range(3)]


def rel_transform(W_b, M, Ms, bone_tf: u.Transform):
    """W_b: Blender 4x4 (rows) of the attachment in rest; returns (loc, rotator, check_err)."""
    Rb = [[W_b[r][c] for c in range(3)] for r in range(3)]
    tb = [W_b[r][3] for r in range(3)]
    R_ue = mat3_mul(mat3_mul(M, Rb), mat3_T(Ms))  # Ms is a signed permutation -> inverse == transpose
    t_ue = mat3_vec(M, tb)
    Rbone = q_to_mat(bone_tf.rotation)
    s = bone_tf.scale3d
    if max(abs(s.x - 1), abs(s.y - 1), abs(s.z - 1)) > 1e-3:
        raise RuntimeError(f"attach bone has non-unit ref scale {s}")
    tbone = [bone_tf.translation.x, bone_tf.translation.y, bone_tf.translation.z]
    R_rel = mat3_mul(mat3_T(Rbone), R_ue)
    t_rel = mat3_vec(mat3_T(Rbone), [t_ue[i] - tbone[i] for i in range(3)])
    xa = u.Vector(R_rel[0][0], R_rel[1][0], R_rel[2][0])
    za = u.Vector(R_rel[0][2], R_rel[1][2], R_rel[2][2])
    rot = u.MathLibrary.make_rot_from_xz(xa, za)
    rel_tf = u.Transform(location=u.Vector(*t_rel), rotation=rot, scale=u.Vector(1, 1, 1))
    world = u.MathLibrary.compose_transforms(rel_tf, bone_tf)
    pos_err = math.dist([world.translation.x, world.translation.y, world.translation.z], t_ue)
    wx = world.rotation.rotate_vector(u.Vector(1, 0, 0))
    wz = world.rotation.rotate_vector(u.Vector(0, 0, 1))
    ang_err = max(math.degrees(math.acos(max(-1.0, min(1.0, wx.x * R_ue[0][0] + wx.y * R_ue[1][0] + wx.z * R_ue[2][0])))),
                  math.degrees(math.acos(max(-1.0, min(1.0, wz.x * R_ue[0][2] + wz.y * R_ue[1][2] + wz.z * R_ue[2][2])))))
    return {"loc": [round(v, 3) for v in t_rel], "rot": [round(rot.pitch, 3), round(rot.yaw, 3), round(rot.roll, 3)], "scale": 1.0,
            "check_pos_err_cm": round(pos_err, 4), "check_rot_err_deg": round(ang_err, 4)}


def pose_world(anim, t, bones):
    pose = u.AnimPoseExtensions.get_anim_pose_at_time(anim, t, u.AnimPoseEvaluationOptions())
    return {b: u.AnimPoseExtensions.get_bone_pose(pose, b, u.AnimPoseSpaces.WORLD) for b in bones}


def pose_delta(pa, pb):
    dp, dr = 0.0, 0.0
    for b in pa:
        ta, tb = pa[b], pb[b]
        dp = max(dp, math.dist([ta.translation.x, ta.translation.y, ta.translation.z], [tb.translation.x, tb.translation.y, tb.translation.z]))
        qa, qb = ta.rotation, tb.rotation
        d = abs(qa.x * qb.x + qa.y * qb.y + qa.z * qb.z + qa.w * qb.w)
        dr = max(dr, math.degrees(2.0 * math.acos(min(1.0, d))))
    return round(dp, 4), round(dr, 4)


# ----------------------------------------------------------------------------------------------------------------------
def main():
    t0 = time.time()
    rep = json.loads(REPORT.read_text(encoding="utf-8"))
    sk = must_load(SK_PATH)
    skel = sk.get_editor_property("skeleton")

    anims = {}
    for name in ("A_MimicSprite_DisguiseHuddle", "A_MimicSprite_DisguiseAwaken", "A_MimicSprite_BurnRetreat"):
        a = import_anim(DISG / "Animations" / f"{name}.fbx", name, skel, sk)
        anims[name] = a

    m_back, st_back = build_back_crystal_material()
    mi_dorm, dorm_parent, dorm_changed, dorm_avail = build_dormant_mi()
    cluster = import_attachment_mesh(DISG / "Meshes" / "SM_MimicSprite_BackCrystalCluster.fbx", "SM_MimicSprite_BackCrystalCluster", m_back)
    limb = import_attachment_mesh(DISG / "Meshes" / "SM_MimicSprite_BackLimb.fbx", "SM_MimicSprite_BackLimb", m_back)

    # --- mapping Blender rest -> UE reference pose (component space) ---
    ref = u.AnimPoseExtensions.get_reference_pose(skel)
    names = [str(n) for n in u.AnimPoseExtensions.get_bone_names(ref)]
    ue_ref = {n: u.AnimPoseExtensions.get_ref_bone_pose(ref, n, u.AnimPoseSpaces.WORLD) for n in names}
    common = [n for n in rep["rest_heads"] if n in ue_ref and n != "root"]
    M, err_sk = fit_mapping([rep["rest_heads"][n] for n in common],
                            [[ue_ref[n].translation.x, ue_ref[n].translation.y, ue_ref[n].translation.z] for n in common])
    if err_sk > 0.6:
        raise RuntimeError(f"Skeleton Blender->UE mapping residual too large: {err_sk:.3f} cm")
    bb_b = rep["cluster_local_bbox"]
    bb_u = props.bounds_of(cluster)
    corners_b = [[bb_b[i][0], bb_b[j][1], bb_b[k][2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    best_s = None
    for Ms in CANDIDATES:
        mc = [mat3_vec(Ms, c) for c in corners_b]
        mn = [min(c[i] for c in mc) for i in range(3)]
        mx = [max(c[i] for c in mc) for i in range(3)]
        e = max(max(abs(mn[i] - bb_u[0][i]), abs(mx[i] - bb_u[1][i])) for i in range(3))
        if best_s is None or e < best_s[1]:
            best_s = (Ms, e)
    Ms, err_sm = best_s
    if err_sm > 0.6:
        raise RuntimeError(f"StaticMesh Blender->UE mapping residual too large: {err_sm:.3f} cm")
    limb_bb = props.bounds_of(limb)
    if not (limb_bb[1][0] > 60.0 and limb_bb[0][0] > -10.0):
        raise RuntimeError(f"BackLimb does not extend along +X in UE: {limb_bb}")

    bone = rep["attach_bone"]
    bone_tf = ue_ref[bone]
    rig_cluster = rel_transform(rep["cluster_world_rest"], M, Ms, bone_tf)
    order = ["upper_l", "upper_r", "lower_l", "lower_r"]
    rig_limbs = []
    for k in order:
        rig_limbs.append({"name": k,
                          "folded": rel_transform(rep["limbs_folded_world_rest"][k], M, Ms, bone_tf),
                          "unfolded": rel_transform(rep["limbs_unfolded_world_rest"][k], M, Ms, bone_tf)})
    worst = max([rig_cluster["check_pos_err_cm"]] + [l[s]["check_pos_err_cm"] for l in rig_limbs for s in ("folded", "unfolded")])
    worst_r = max([rig_cluster["check_rot_err_deg"]] + [l[s]["check_rot_err_deg"] for l in rig_limbs for s in ("folded", "unfolded")])
    if worst > 0.05 or worst_r > 0.25:  # float32 quat + acos near 1 -> ~0.05 deg noise
        raise RuntimeError(f"rel transform self-check failed pos={worst} rot={worst_r}")

    # --- clip continuity checks (UE-evaluated) ---
    idle = must_load(IDLE_PATH)
    chk_bones = [n for n in names]
    hud, awk, brn = anims["A_MimicSprite_DisguiseHuddle"], anims["A_MimicSprite_DisguiseAwaken"], anims["A_MimicSprite_BurnRetreat"]
    idle0 = pose_world(idle, 0.0, chk_bones)
    cont = {
        "awaken_end_vs_idle_f0": pose_delta(pose_world(awk, float(awk.get_play_length()), chk_bones), idle0),
        "burn_start_vs_idle_f0": pose_delta(pose_world(brn, 0.0, chk_bones), idle0),
        "huddle_loop_seam": pose_delta(pose_world(hud, 0.0, chk_bones), pose_world(hud, float(hud.get_play_length()), chk_bones)),
        "awaken_start_vs_huddle_f0": pose_delta(pose_world(awk, 0.0, chk_bones), pose_world(hud, 0.0, chk_bones)),
    }
    cont = {k: {"max_pos_cm": v[0], "max_rot_deg": v[1]} for k, v in cont.items()}

    mats = list(sk.get_editor_property("materials"))
    body_slots = [i for i, s in enumerate(mats) if s.get_editor_property("material_interface")
                  and s.get_editor_property("material_interface").get_path_name().split(".")[0] == BODY_MI_PATH]
    body_slot = -1 if len(body_slots) == len(mats) else (body_slots[0] if body_slots else -1)

    prop_rec = props.run()

    a_rep = rep["anims"]
    burn_back_cm = round(a_rep["A_MimicSprite_BurnRetreat"]["treadmill_displacement_cm"], 1)
    runtime = {
        "attach_bone": bone,
        "cluster": {k: rig_cluster[k] for k in ("loc", "rot", "scale")},
        "limbs": [{"name": l["name"], "folded": {k: l["folded"][k] for k in ("loc", "rot", "scale")},
                   "unfolded": {k: l["unfolded"][k] for k in ("loc", "rot", "scale")}} for l in rig_limbs],
        "awaken_length": round(float(awk.get_play_length()), 4),
        "awaken_shriek_time": a_rep["A_MimicSprite_DisguiseAwaken"]["shriek_peak_s"],
        "burn_retreat_length": round(float(brn.get_play_length()), 4),
        "burn_retreat_back_cm": burn_back_cm,
        "emissive_param": "EmissiveStrength",
        "emissive_color_param": "EmissiveColor",
        "lit_emissive_strength": LIT_EMISSIVE_STRENGTH,
        "body_material_slot": body_slot,
    }
    RUNTIME_JSON.parent.mkdir(parents=True, exist_ok=True)
    RUNTIME_JSON.write_bytes(json.dumps(runtime, indent=2, ensure_ascii=False).encode("utf-8"))

    receipt = {
        "feature": "MimicCaller_Disguise_V1_20261211",
        "event": "mimicCaller 「模仿声音的求救者」",
        "attach_bone": bone,
        "rotation_convention": "relative to attach_bone (component-space ref pose), rot = [pitch, yaw, roll] deg (FRotator), loc cm",
        "cluster_relative": rig_cluster,
        "limbs_relative": rig_limbs,
        "limb_order_note": "limbs[0..3] = upper_l, upper_r, lower_l, lower_r (l = character left, Blender +X / UE skeleton +X); C++ should lerp/slerp folded->unfolded rotations, loc identical",
        "packages": {
            "anim_huddle": hud.get_path_name(), "anim_awaken": awk.get_path_name(), "anim_burn_retreat": brn.get_path_name(),
            "sm_back_cluster": cluster.get_path_name(), "sm_back_limb": limb.get_path_name(),
            "m_back_crystal": m_back.get_path_name(), "mi_crystal_dormant": mi_dorm.get_path_name(),
            "sm_charred_remains": prop_rec["charred_remains"]["mesh"], "m_charred": prop_rec["charred_remains"]["material"],
            "sm_hallucination_eyes": prop_rec["hallucination_eyes"]["mesh"], "m_hallucination_eyes": prop_rec["hallucination_eyes"]["material"],
        },
        "animations": {
            "A_MimicSprite_DisguiseHuddle": {**a_rep["A_MimicSprite_DisguiseHuddle"], "ue_length_s": round(float(hud.get_play_length()), 4)},
            "A_MimicSprite_DisguiseAwaken": {**a_rep["A_MimicSprite_DisguiseAwaken"], "ue_length_s": round(float(awk.get_play_length()), 4)},
            "A_MimicSprite_BurnRetreat": {**a_rep["A_MimicSprite_BurnRetreat"], "ue_length_s": round(float(brn.get_play_length()), 4),
                                          "burn_retreat_back_cm": burn_back_cm},
            "continuity_checks_ue": cont,
        },
        "materials": {
            "M_MimicSprite_BackCrystal": {"params": {"EmissiveStrength": 0.0, "EmissiveColor": [0.55, 0.15, 1.0], "PulseSpeed": 2.2,
                                                     "BaseRoughness": 0.44, "BaseTint": [0.011, 0.009, 0.017]},
                                          "lit_emissive_strength": LIT_EMISSIVE_STRENGTH,
                                          "emissive_zero_guarantee": "Emissive = EmissiveColor*EmissiveStrength*mask*pulse (pure multiplier)",
                                          "shader": st_back},
            "MI_MimicSprite_CrystalDormant": {"parent": dorm_parent, "changed_params": dorm_changed, "parent_params": dorm_avail},
            "body_material_slot": body_slot, "body_slot_count": len(mats),
        },
        "meshes": {
            "SM_MimicSprite_BackCrystalCluster": {"bounds_cm": props.bounds_of(cluster), "lods": int(SM_SUB.get_lod_count(cluster)),
                                                  "nanite": False, "collision": "none", "blender_tris": rep["cluster_tris"]},
            "SM_MimicSprite_BackLimb": {"bounds_cm": limb_bb, "lods": int(SM_SUB.get_lod_count(limb)), "nanite": False,
                                        "collision": "none", "blender_tris": rep["limb_tris"], "path_length_cm": rep["limb_path_length_cm"]},
            "folded_limb_huddle_clearance": rep["folded_limb_huddle_clearance"],
        },
        "props": prop_rec,
        "mapping": {"skeleton_residual_cm": round(err_sk, 4), "staticmesh_residual_cm": round(err_sm, 4), "M": M, "Ms": Ms},
        "runtime_json": str(RUNTIME_JSON),
        "sources": {"blender_report": str(REPORT), "authoring_script": "Tools/Monsters/MimicSprite/disguise_author_blender.py",
                    "props_script": "Tools/WorldGeneration/QuarryCavern/MimicCaller/author_mimiccaller_props_blender.py",
                    "master_blend": str(DISG / "MimicSprite_Disguise_Master.blend")},
        "elapsed_s": round(time.time() - t0, 2),
        "runtime_tested": False,
    }
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log_warning(f"[MIMIC_DISGUISE_IMPORT_DONE] receipt -> {RECEIPT}")


if __name__ == "__main__":
    main()
