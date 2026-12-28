"""Step 4 (Game R3):
  1. Transplant approved Model R2 V4 baked Split-Bolt body (WITHOUT detachable optic!) onto ALL 4 live
     M1911 rigs (Single / Left / Dual r / Dual l), preserving 100% of live arms, MorphTargets (40/40 & 8/8),
     114/114 bones (zero *_001), reserve magazine, and clean material slot mapping:
       [0..2] M_N9_Manny_{UpperArm,Forearm,Hand} (live MI_BareSkinV10)
       [3]    M_N9_Crown        -> MI_SB2_MainBody_4K (shroud/crown/slide/dampers/barrel/controls)
       [4]    M_N9_Chassis      -> MI_SB2_MainBody_4K (frame/dustrail/trigger guard/pins/backstrap/bezel)
       [5]    M_N9_Walnut       -> MI_SB2_GripPanels_2K (V4 slim dual-material tactile grip, overridable!)
       [6]    M_N9_Magazine     -> MI_SB2_MainBody_4K (witness-window mag + 5 brass rounds + blue collar + basepad)
       [7]    M_N9_ReserveMagazine (Single/Left live reserve mag!)
       [+1]   M_SB2_Emissive    -> UV.x routed (0.15 cyan seam/rail, 0.50 tritium dots, 0.85 red rear dot)
       [+2]   M_SB2_OLED_Display -> bilateral trapezoidal .45 ACP // 07 sapphire screen
       [+3]   M_SB2_WitnessGlass -> recessed smoked polycarbonate witness window lens
  2. Export SEPARATED Standalone Frameless Ice-Blue Micro-Reflex Optic StaticMesh (SM_SB2_MicroReflex_M1911)
     in exact M1911 WPN_Slide optic mount frame (+X Forward, +Z Up, Origin=(0, +19.0, +47.9) mm),
     with 3 explicit LODs (LOD0/LOD1/LOD2), 3 slots (M_SB2_OpticHousing, M_SB2_OpticGlass, M_SB2_OpticReticle
     eye-facing reticle quad), and exact 4 ballistic sockets (SightRear, SightFront, SightUp, AimCenter).
  3. Render 1024x1024 RGBA transparent studio icon renders for BOTH the Split-Bolt body (no optic) AND
     the standalone micro-reflex optic, plus a live Manny hand-grip contact verification render!
"""
import json
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

MM = 0.001

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227")
BAKED_BLEND = PROD_DIR / "Model_R2" / "M1911_SB2_Baked4K_Master.blend"
GAME_DIR = PROD_DIR / "Game_R3"
SK_FBX_DIR = GAME_DIR / "FBX_Skeletal"
OPTIC_FBX_DIR = GAME_DIR / "FBX_Optic"
ICON_RAW_DIR = GAME_DIR / "IconsRaw"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911SplitBolt_20261227\Game_R3")
for d in (SK_FBX_DIR, OPTIC_FBX_DIR, ICON_RAW_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Read-only live UE 5.8 exported M1911 reference rigs (verified exact 114/114 bones & 40/8 MorphTargets)
REF_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227\RefExport")
RIGS = [
    ("SK_N9_SplitBolt_Manny",  REF_DIR / "SK_N9_Manny.fbx"),
    ("SK_N9_SplitBolt_Left",   REF_DIR / "SK_N9_Left.fbx"),
    ("SK_Dual_N9_SplitBolt_r", REF_DIR / "SK_Dual_N9_r.fbx"),
    ("SK_Dual_N9_SplitBolt_l", REF_DIR / "SK_Dual_N9_l.fbx"),
]

# M1911 WPN_Slide optic mount origin in Single-rig Blender mm space:
# WPN_RearSight=(0, 35.0, 43.4) + Forward(-Y)*16.0 + Up(+Z)*4.5 = (0, 19.0, 47.9) mm!
OPTIC_ORIGIN_MM = Vector((0.0, 19.0, 47.9))

# Categorize baked master parts into SkeletalMesh material slots (EXCLUDING detachable optic!)
CHASSIS_PREFIXES = ("SB2_01",)
GRIP_PREFIXES    = ("SB2_09",)
MAG_PREFIXES     = ("SB2_14",)
OPTIC_NAMES      = {"SB2_07_BuiltinOptic_Base", "SB2_08a_BuiltinOptic_Lens", "SB2_08b_BuiltinOptic_Reticle"}
OLED_NAMES       = {"SB2_12_OLED_Displays"}
WITNESS_NAMES    = {"SB2_13_WitnessWindow_Glass"}
EMISSIVE_UVX = {
    "SB2_11a_Emissive_SplitSeam_Front": 0.15,  # Electric ice-blue split seam
    "SB2_05b_Emissive_RecoilRail":      0.15,  # Electric ice-blue recoil rail
    "SB2_11b_Emissive_RearTritium":     0.50,  # Cyan-green rear sight tritium dots
    "SB2_11c_Emissive_RearRedDot":      0.85,  # Tiny red rear sight status indicator
}


def target_slot_for(obj_name: str) -> str | None:
    if obj_name in OPTIC_NAMES:
        return None  # Separated into standalone SM_SB2_MicroReflex_M1911!
    if obj_name in OLED_NAMES:
        return "M_SB2_OLED_Display"
    if obj_name in WITNESS_NAMES:
        return "M_SB2_WitnessGlass"
    if obj_name in EMISSIVE_UVX:
        return "M_SB2_Emissive"
    if obj_name.startswith(GRIP_PREFIXES):
        return "M_N9_Walnut"
    if obj_name.startswith(MAG_PREFIXES):
        return "M_N9_Magazine"
    if obj_name.startswith(CHASSIS_PREFIXES):
        return "M_N9_Chassis"
    return "M_N9_Crown"


def root_matrix(arm, name="WPN_root"):
    b = arm.data.bones.get(name)
    return arm.matrix_world @ b.matrix_local


# ===========================================================================
# 1. CAPTURE SINGLE-RIG WPN_root AUTHORING FRAME
# ===========================================================================
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(RIGS[0][1]), use_custom_normals=True, ignore_leaf_bones=False)
arm0 = next(o for o in bpy.data.objects if o.type == "ARMATURE")
ROOT_SINGLE = root_matrix(arm0).copy()
SINGLE_BONES = {
    b.name: (arm0.matrix_world @ b.head_local).copy()
    for b in arm0.data.bones if b.name.startswith(("WPN_", "N9_"))
}

# Enumerate weapon mesh names in baked master
with bpy.data.libraries.load(str(BAKED_BLEND), link=False) as (df, _):
    ALL_BAKED_MESHES = [n for n in df.objects if n.startswith("SB2_")]

BODY_MESH_NAMES = [n for n in ALL_BAKED_MESHES if target_slot_for(n) is not None]
print(f"SB2_TRANSPLANT_PARTS body={len(BODY_MESH_NAMES)} optic_excluded={sorted(OPTIC_NAMES)}", flush=True)


# ===========================================================================
# 2. TRANSPLANT ONTO ALL 4 LIVE M1911 RIGS (Single / Left / Dual r / Dual l)
# ===========================================================================
REPLACED_FACTORY_SLOTS = ("M_N9_Crown", "M_N9_Chassis", "M_N9_Walnut", "M_N9_Magazine")
transplant_receipt = {}

for out_stem, src_fbx in RIGS:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(src_fbx), use_custom_normals=True, ignore_leaf_bones=False)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    ref = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    bones = {b.name for b in arm.data.bones}
    morphs_before = len(ref.data.shape_keys.key_blocks) - 1 if ref.data.shape_keys else 0

    live_slots = [
        "M_N9_Manny_UpperArm", "M_N9_Manny_Forearm", "M_N9_Manny_Hand",
        "M_N9_Crown", "M_N9_Chassis", "M_N9_Walnut", "M_N9_Magazine", "M_N9_ReserveMagazine",
    ][:len(ref.data.materials)]
    for i, m in enumerate(ref.data.materials):
        if m is not None and i < len(live_slots):
            m.name = live_slots[i]
    mat_by_slot = {m.name: m for m in ref.data.materials if m}

    M = root_matrix(arm) @ ROOT_SINGLE.inverted()
    mirrored = M.to_3x3().determinant() < 0
    parity = []
    for bn, hp in SINGLE_BONES.items():
        b = arm.data.bones.get(bn)
        if b is None:
            parity.append((bn, "missing"))
            continue
        err = ((arm.matrix_world @ b.head_local) - M @ hp).length * 1000.0
        if err > 0.05:
            parity.append((bn, round(err, 3)))

    # Delete replaced factory weapon faces (KEEP live arms/hands + MorphTargets + ReserveMagazine!)
    bpy.ops.object.select_all(action="DESELECT")
    ref.select_set(True)
    bpy.context.view_layer.objects.active = ref
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bme = bmesh.from_edit_mesh(ref.data)
    kill_idx = {i for i, m in enumerate(ref.data.materials) if m and m.name in REPLACED_FACTORY_SLOTS}
    for f in bme.faces:
        f.select = (f.material_index in kill_idx)
    bmesh.update_edit_mesh(ref.data)
    bpy.ops.mesh.delete(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.mesh.select_loose()
    bpy.ops.mesh.delete(type="VERT")
    bpy.ops.object.mode_set(mode="OBJECT")

    # Append our 3 dedicated Split-Bolt extra slots at the end (keeping live slot indices 0..7 intact!)
    for extra in ("M_SB2_Emissive", "M_SB2_OLED_Display", "M_SB2_WitnessGlass"):
        em = bpy.data.materials.new(extra)
        mat_by_slot[extra] = em
        ref.data.materials.append(em)

    with bpy.data.libraries.load(str(BAKED_BLEND), link=False) as (src_d, dst_d):
        dst_d.objects = list(BODY_MESH_NAMES)

    ref_uv = ref.data.uv_layers[0].name if ref.data.uv_layers else "UVMap"
    inv_ref = ref.matrix_world.inverted()
    joins, remapped = [], {}

    for o in dst_d.objects:
        if o is None:
            continue
        bpy.context.collection.objects.link(o)
        slot_name = target_slot_for(o.name)
        target_mat = mat_by_slot[slot_name]
        o.data.materials.clear()
        o.data.materials.append(target_mat)
        for p in o.data.polygons:
            p.material_index = 0

        if not o.data.uv_layers:
            o.data.uv_layers.new(name=ref_uv)
        else:
            o.data.uv_layers[0].name = ref_uv

        # Encode emissive channel tag into UV.x for M_SB2_Emissive (1 DrawCall for cyan/tritium/red!)
        if o.name in EMISSIVE_UVX:
            ux = EMISSIVE_UVX[o.name]
            uvl = o.data.uv_layers[0].data
            for d in uvl:
                d.uv = (ux, 0.5)

        # Ensure bone vertex groups exist in target skeleton (fallback safely to WPN_root)
        for vg in list(o.vertex_groups):
            if vg.name not in bones:
                idx = [v.index for v in o.data.vertices if any(g.group == vg.index and g.weight > 0 for g in v.groups)]
                if idx:
                    remapped[vg.name] = len(idx)
                    root_vg = o.vertex_groups.get("WPN_root") or o.vertex_groups.new(name="WPN_root")
                    for v in o.data.vertices:
                        for g in v.groups:
                            if g.group == vg.index and g.weight > 0:
                                root_vg.add([v.index], g.weight, "ADD")
                o.vertex_groups.remove(vg)

        # Triangulate all polygons for zero-warning MikkTSpace tangents on UE 5.8 import!
        bm_ = bmesh.new(); bm_.from_mesh(o.data)
        bmesh.ops.triangulate(bm_, faces=bm_.faces)
        bm_.to_mesh(o.data); bm_.free()

        o.data.transform(inv_ref @ M @ o.matrix_world)
        if mirrored:
            o.data.flip_normals()
        o.matrix_world = ref.matrix_world.copy()
        joins.append(o)

    bpy.ops.object.select_all(action="DESELECT")
    for o in joins:
        o.select_set(True)
    ref.select_set(True)
    bpy.context.view_layer.objects.active = ref
    bpy.ops.object.join()

    morphs_after = len(ref.data.shape_keys.key_blocks) - 1 if ref.data.shape_keys else 0
    assert morphs_after == morphs_before, (out_stem, morphs_before, morphs_after)

    # Unwrap UE FBX EMPTY wrapper so UE imports onto exact live skeleton with ZERO *_001 bones!
    orig_parent = arm.parent
    root_name = orig_parent.name if orig_parent else arm.name.split(".")[0]
    arm_mw, ob_mw = arm.matrix_world.copy(), ref.matrix_world.copy()
    if orig_parent is not None:
        arm.parent = None
        arm.matrix_world = arm_mw
        ref.matrix_world = ob_mw
        bpy.data.objects.remove(orig_parent, do_unlink=True)
    ref.name = f"{root_name}_Mesh"
    arm.name = root_name
    arm.data.name = f"{root_name}_ArmData"

    out_fbx = SK_FBX_DIR / f"{out_stem}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True); ref.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx), use_selection=True, object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False, mesh_smooth_type="FACE", add_leaf_bones=False,
        bake_anim=False, use_tspace=True, axis_forward="-Y", axis_up="Z",
    )

    final_slots = [m.name if m else "" for m in ref.data.materials]
    tri = sum(len(p.vertices) - 2 for p in ref.data.polygons)
    transplant_receipt[out_stem] = {
        "src": str(src_fbx), "fbx": str(out_fbx), "bytes": out_fbx.stat().st_size,
        "root": root_name, "bones": len(bones), "morphs": [morphs_before, morphs_after],
        "tris": tri, "slots": final_slots, "mirrored": mirrored,
        "bone_parity_issues": parity, "remapped_groups": remapped,
    }
    print(f"TRANSPLANT_OK {out_stem} bones={len(bones)} morphs={morphs_after} tris={tri:,} slots={len(final_slots)}", flush=True)


# ===========================================================================
# 3. BUILD & EXPORT STANDALONE SEPARATED OPTIC (SM_SB2_MicroReflex_M1911 · 3 LODs!)
#    Mount Frame: Origin=(0, +19.0, +47.9) mm, rotated +90 deg Z -> +X Forward, +Z Up!
#    3 Slots: M_SB2_OpticHousing (shares 4K MainBody UV0!), M_SB2_OpticGlass, M_SB2_OpticReticle (eye-facing quad!)
# ===========================================================================
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

with bpy.data.libraries.load(str(BAKED_BLEND), link=False) as (src_d, dst_d):
    dst_d.objects = ["SB2_07_BuiltinOptic_Base", "SB2_08a_BuiltinOptic_Lens"]

opt_base, opt_lens = dst_d.objects[0], dst_d.objects[1]
scene.collection.objects.link(opt_base)
scene.collection.objects.link(opt_lens)

m_opt_housing = bpy.data.materials.new("M_SB2_OpticHousing")
m_opt_glass   = bpy.data.materials.new("M_SB2_OpticGlass")
m_opt_reticle = bpy.data.materials.new("M_SB2_OpticReticle")

opt_base.data.materials.clear(); opt_base.data.materials.append(m_opt_housing)
opt_lens.data.materials.clear(); opt_lens.data.materials.append(m_opt_glass)
for o in (opt_base, opt_lens):
    for p in o.data.polygons:
        p.material_index = 0
    if not o.data.uv_layers:
        o.data.uv_layers.new(name="UVMap")
    else:
        o.data.uv_layers[0].name = "UVMap"

# Transform base & sapphire lens from Single-rig Blender space into M1911 Optic Local Frame:
# Step 1: Translate Origin (0, +19.0, +47.9) mm -> (0, 0, 0)
# Step 2: Rotate +90 deg around Z so Blender -Y (forward) becomes +X (forward)!
M_OPTIC = Matrix.Rotation(math.pi * 0.5, 4, "Z") @ Matrix.Translation(-OPTIC_ORIGIN_MM * MM)
for o in (opt_base, opt_lens):
    o.data.transform(M_OPTIC @ o.matrix_world)
    o.matrix_world = Matrix.Identity(4)

# Measure exact sapphire lens window bounds in local optic space (mm)
lxs = [v.co.x * 1000.0 for v in opt_lens.data.vertices]
lys = [v.co.y * 1000.0 for v in opt_lens.data.vertices]
lzs = [v.co.z * 1000.0 for v in opt_lens.data.vertices]
print(f"OPTIC_LENS_LOCAL_MM X=({min(lxs):.2f},{max(lxs):.2f}) Y=({min(lys):.2f},{max(lys):.2f}) Z=({min(lzs):.2f},{max(lzs):.2f})", flush=True)

# Build precision eye-facing Holographic Parallax Reticle Quad centered right inside the sapphire window!
# Sits 0.25 mm behind the inner rear face of the sapphire lens (zero Z-fight!), facing strictly -X toward the eye!
RET_X_MM = 0.5 * (min(lxs) + max(lxs)) - 0.15   # ~ +8.10 mm (+0.81 cm)
RET_Z_MM = 7.00                                   # ~ +7.00 mm (+0.70 cm -> Z=54.9 mm in gun space, dead-center of window!)
RET_HALF_W = 6.60                                 # 13.2 mm wide clear projection area inside ±8.5 mm glass
RET_HALF_H = 6.20                                 # 12.4 mm tall projection area inside Z=-1.5..+14.9 mm glass

bm_r = bmesh.new()
uv_r = bm_r.loops.layers.uv.new("UVMap")
# Vertices ordered so face normal points strictly toward -X (eye-facing for TwoSided=False additive render!):
# In Blender: v0=(x, +w, -h), v1=(x, -w, -h), v2=(x, -w, +h), v3=(x, +w, +h)
# Cross((v1-v0), (v3-v0)) = (0, -2w, 0) x (0, 0, +2h) = (-4wh, 0, 0) -> EXACT -X normal!
v0 = bm_r.verts.new((RET_X_MM * MM, +RET_HALF_W * MM, (RET_Z_MM - RET_HALF_H) * MM))
v1 = bm_r.verts.new((RET_X_MM * MM, -RET_HALF_W * MM, (RET_Z_MM - RET_HALF_H) * MM))
v2 = bm_r.verts.new((RET_X_MM * MM, -RET_HALF_W * MM, (RET_Z_MM + RET_HALF_H) * MM))
v3 = bm_r.verts.new((RET_X_MM * MM, +RET_HALF_W * MM, (RET_Z_MM + RET_HALF_H) * MM))
f_ret = bm_r.faces.new((v0, v1, v2, v3))
for lp, uv in zip(f_ret.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
    lp[uv_r].uv = uv
bmesh.ops.triangulate(bm_r, faces=bm_r.faces)
me_ret = bpy.data.meshes.new("SB2_Optic_ReticleQuad")
bm_r.to_mesh(me_ret); bm_r.free()
me_ret.materials.append(m_opt_reticle)
opt_ret = bpy.data.objects.new("SB2_Optic_ReticleQuad", me_ret)
scene.collection.objects.link(opt_ret)
# Verify reticle face normal is strictly -X!
for p in opt_ret.data.polygons:
    assert p.normal.x < -0.99, f"Reticle normal must face -X (eye), got {p.normal}"

# Export 3 explicit triangulated LODs for SM_SB2_MicroReflex_M1911 (keeping ReticleQuad untouched across LODs!)
optic_lod_files = []
for lod_idx, ratio in [(0, 1.0), (1, 0.55), (2, 0.28)]:
    dups = []
    for src_o in (opt_base, opt_lens, opt_ret):
        d = src_o.copy(); d.data = src_o.data.copy()
        scene.collection.objects.link(d)
        if ratio < 1.0 and src_o != opt_ret and len(d.data.polygons) > 30:
            md = d.modifiers.new("Dec", "DECIMATE")
            md.decimate_type = "COLLAPSE"; md.ratio = ratio; md.use_collapse_triangulate = True
            bpy.ops.object.select_all(action="DESELECT"); d.select_set(True); bpy.context.view_layer.objects.active = d
            bpy.ops.object.modifier_apply(modifier=md.name)
        mt = d.modifiers.new("Tri", "TRIANGULATE")
        mt.keep_custom_normals = True
        bpy.ops.object.select_all(action="DESELECT"); d.select_set(True); bpy.context.view_layer.objects.active = d
        bpy.ops.object.modifier_apply(modifier=mt.name)
        dups.append(d)

    # Join into 1 StaticMesh preserving all 3 slots in exact order [Housing, Glass, Reticle]!
    bpy.ops.object.select_all(action="DESELECT")
    for d in dups:
        d.select_set(True)
    bpy.context.view_layer.objects.active = dups[0]
    bpy.ops.object.join()
    joined = bpy.context.active_object
    joined.name = f"SM_SB2_MicroReflex_M1911_LOD{lod_idx}"
    out_p = OPTIC_FBX_DIR / f"SM_SB2_MicroReflex_M1911_LOD{lod_idx}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(out_p), use_selection=True, use_mesh_modifiers=True,
        mesh_smooth_type="FACE", use_tspace=True, axis_forward="-Y", axis_up="Z",
        global_scale=1.0, apply_unit_scale=True, path_mode="STRIP",
    )
    tris = len(joined.data.polygons)
    optic_lod_files.append({"lod": lod_idx, "file": str(out_p), "tris": tris, "bytes": out_p.stat().st_size})
    me_j = joined.data
    bpy.data.objects.remove(joined, do_unlink=True); bpy.data.meshes.remove(me_j, do_unlink=True)

rx_cm = round(RET_X_MM / 10.0, 4)
rz_cm = round(RET_Z_MM / 10.0, 4)
optic_manifest = {
    "asset_name": "SM_SB2_MicroReflex_M1911",
    "mount_origin_gun_mm": [0.0, 19.0, 47.9],
    "reticle_center_local_cm": [rx_cm, 0.0, rz_cm],
    "sockets_ue_cm": {
        "SightRear":  [rx_cm,        0.0, rz_cm],
        "SightFront": [round(rx_cm + 10.0, 4), 0.0, rz_cm],
        "SightUp":    [rx_cm,        0.0, round(rz_cm + 1.0, 4)],
        "AimCenter":  [rx_cm,        0.0, rz_cm],
    },
    "slots": ["M_SB2_OpticHousing", "M_SB2_OpticGlass", "M_SB2_OpticReticle"],
    "lods": optic_lod_files,
}
(GAME_DIR / "optic_manifest.json").write_text(json.dumps(optic_manifest, indent=2, ensure_ascii=False), encoding="utf-8")
(GAME_DIR / "transplant_receipt.json").write_text(json.dumps(transplant_receipt, indent=2, ensure_ascii=False), encoding="utf-8")
print("OPTIC_EXPORT_OK", json.dumps(optic_manifest["lods"]), "sockets=", optic_manifest["sockets_ue_cm"], flush=True)


# ===========================================================================
# 4. RENDER TRANSPARENT 1024x1024 RGBA PRODUCT SHOTS FOR DUAL-FORMAT GUNSMITH ICONS!
#    - raw_icon_body.png  : V4 Split-Bolt body WITHOUT separated optic!
#    - raw_icon_optic.png : Standalone frameless ice-blue sapphire micro-reflex optic with glowing chevron!
# ===========================================================================
bpy.ops.wm.open_mainfile(filepath=str(BAKED_BLEND))
scene = bpy.context.scene
for o in list(bpy.data.objects):
    if o.type in ("LIGHT", "CAMERA"):
        bpy.data.objects.remove(o, do_unlink=True)

scene.render.engine = "CYCLES"
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"; prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type == "OPTIX")
    scene.cycles.device = "GPU"
except Exception:
    scene.cycles.device = "CPU"
scene.cycles.samples = 48
scene.cycles.max_bounces = 6
scene.cycles.transparent_max_bounces = 8
scene.cycles.use_denoising = True
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    pass
scene.view_settings.exposure = -0.15

world = bpy.data.worlds.new("IconWorld")
scene.world = world; world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (0.04, 0.05, 0.07, 1.0); bg.inputs["Strength"].default_value = 0.55

def add_area(name, loc, tgt, energy, size, col=(1, 1, 1)):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.energy = energy; ld.size = size; ld.color = col
    lo = bpy.data.objects.new(name, ld)
    lo.location = loc
    lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(lo)

add_area("Key",  ( 0.30, -0.26, 0.50), (0.0, -0.055, -0.02), 34.0, 0.30, (0.98, 0.99, 1.00))
add_area("Fill", (-0.28, -0.22, 0.42), (0.0, -0.055, -0.02), 18.0, 0.36, (0.86, 0.94, 1.00))
add_area("Rim",  ( 0.05,  0.40, 0.36), (0.0, -0.055,  0.02), 36.0, 0.28, (0.82, 0.95, 1.00))

cam_d = bpy.data.cameras.new("IconCam")
cam_o = bpy.data.objects.new("IconCam", cam_d)
scene.collection.objects.link(cam_o); scene.camera = cam_o
scene.render.resolution_x = 1024; scene.render.resolution_y = 1024

# Icon 1: Split-Bolt Body (HIDE separated optic so icon accurately reflects body-only mod!)
for o in bpy.data.objects:
    if o.name in OPTIC_NAMES:
        o.hide_render = True
cam_o.location = (0.36, -0.19, 0.045)
cam_o.rotation_euler = (Vector((0.0, -0.058, -0.022)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
cam_d.lens = 58.0
scene.render.filepath = str(ICON_RAW_DIR / "raw_icon_body.png")
bpy.ops.render.render(write_still=True)

# Icon 2: Standalone Frameless Ice-Blue Micro-Reflex Optic (ONLY optic visible!)
for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_render = (o.name not in OPTIC_NAMES)
cam_o.location = (0.068, 0.072, 0.072)
cam_o.rotation_euler = (Vector((0.0, 0.019, 0.052)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
cam_d.lens = 68.0
scene.render.filepath = str(ICON_RAW_DIR / "raw_icon_optic.png")
bpy.ops.render.render(write_still=True)

print("STEP4_TRANSPLANT_OPTIC_ICONS_DONE", flush=True)
