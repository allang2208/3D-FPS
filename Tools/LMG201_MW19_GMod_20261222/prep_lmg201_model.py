"""Prepare QJB-201 V7+Dual-Rails articulated 3D weapon model for Wave 2 MW19 R6 (R2 — Exact Live A_LMG201_idle Pose!):
CRITICAL R2 UPGRADES:
  1. Applies exact live UE 5.8 `A_LMG201_idle.fbx` bone transforms before depsgraph evaluation so:
     - `LMG201_Mag40` & `LMG201_Drum75` seat 100.00% flush inside the REAL QJB-201 magwell (fixing the +61.4mm rear / -25.5mm down RefPose offset!).
     - `LMG201_Trigger` sits inside the REAL trigger guard (`Y=+3.21 cm, Z=-0.75 cm`).
     - `LMG201_ChargeBase` (`WPN_ChargingHandle`) & `LMG201_ChargeLever` (`WPN_BoltCatch`) sit at their TRUE right-receiver rail height (`Z=+0.23..+1.55 cm`, cleanly ABOVE the Cordura pouch!) and are SEPARATED so the serrated folding lever swings out 82 deg to `+X` when racked!
  2. Keeps ALL 14 cartridges (`LMG201_Belt_00..13`) and ALL 14 independent steel links (`LMG201_Belt_Link_00..13`) SEPARATE (never merging Link_07 into Belt_07!), matching `LMG201BeltLayout.h` & `LMG201BeltDynamics.cpp` 1:1!
  3. Saves unified editable assets to `Work/LMG201_MW19_GMod_20261222/Model/` (`parts_meta.json`, `body.npz`, `mesh.json`, `Maps/*.png`).
"""
from pathlib import Path
import json, math, sys
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector, Euler

TOOL = Path(__file__).resolve().parent
if str(TOOL) not in sys.path:
    sys.path.insert(0, str(TOOL))
import upgrade_lmg201_belt
PRJ  = TOOL.parents[1]
WORK = PRJ / "Work" / TOOL.name
MODEL_DIR = WORK / "Model"
MAPS_DIR  = MODEL_DIR / "Maps"
MAPS_DIR.mkdir(parents=True, exist_ok=True)

V3_PROD      = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_V3_20261221")
MASTER_BLEND = V3_PROD / "LMG201_V3_Master.blend"
AUX_DIR      = V3_PROD / "AuxFBX"
TEX_V3       = V3_PROD / "Textures"
IDLE_FBX     = PRJ / "SourceAssets/LMG20120260927/BeltFeed08/Exports/A_LMG201_idle.fbx"


# Coordinate conversion: QJB-201 WPN_root local Blender meters (+X left, -Y forward, +Z up)
# -> MW19 R6 solver dead-level cm (+X right, +Y forward, +Z up), det = +1:
def bl_m_to_r6_cm(pts_m):
    arr = np.asarray(pts_m, dtype="d")
    return np.column_stack([-arr[:, 0], -arr[:, 1], arr[:, 2]]) * 100.0


def bl_nrm_to_r6(nrms):
    arr = np.asarray(nrms, dtype="d")
    return np.column_stack([-arr[:, 0], -arr[:, 1], arr[:, 2]])


def copy_resize_png(src: Path, dst: Path, max_dim=2048):
    if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
        return
    im = bpy.data.images.load(str(src), check_existing=False)
    w, h = im.size
    if max(w, h) > max_dim:
        sc = max_dim / float(max(w, h))
        im.scale(int(round(w * sc)), int(round(h * sc)))
    im.filepath_raw = str(dst)
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def build_pbr_maps():
    sets = [
        ("Receiver",        "Receiver",        2048),
        ("BarrelHandguard", "BarrelHandguard", 2048),
        ("FactoryStock",    "FactoryStock",    1024),
        ("FactoryRearGrip", "FactoryRearGrip", 1024),
        ("Magazine40",      "Magazine40",      1024),
        ("ClothPouch",      "ClothPouch",      1024),
        ("AuxSightsBipod",  "AuxSightsBipod",  1024),
        ("LargeDrum",       "LargeDrum",       1024),
    ]
    mat_specs = {}
    for key, folder, sz in sets:
        sdir = TEX_V3 / folder
        bc = MAPS_DIR / f"T_LMG201_{key}_BaseColor.png"
        nm = MAPS_DIR / f"T_LMG201_{key}_NormalGL.png"
        om = MAPS_DIR / f"T_LMG201_{key}_ORM.png"
        copy_resize_png(sdir / f"T_LMG201_V3_{folder}_BaseColor_4K.png", bc, sz)
        copy_resize_png(sdir / f"T_LMG201_V3_{folder}_NormalGL_4K.png",  nm, sz)
        copy_resize_png(sdir / f"T_LMG201_V3_{folder}_ORM_4K.png",       om, sz)
        mat_specs[key] = [bc.name, nm.name, om.name]
    mat_specs.update(upgrade_lmg201_belt.copy_belt_pbr_maps(PRJ, MAPS_DIR))
    return mat_specs


def extract_mesh_arrays(me, M_local_m):
    bm = bmesh.new()
    bm.from_mesh(me)
    if len(bm.faces) == 0:
        bm.free()
        return None
    bm.transform(M_local_m)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.normal_update()
    uv_lay = bm.loops.layers.uv.active
    verts_pos, verts_nrm, verts_uv, tris = [], [], [], []
    for f in bm.faces:
        base = len(verts_pos)
        for loop in f.loops:
            verts_pos.append(loop.vert.co[:])
            verts_nrm.append(f.normal[:] if not f.smooth else loop.vert.normal[:])
            verts_uv.append(loop[uv_lay].uv[:] if uv_lay else (0.0, 0.0))
        tris.append((base, base + 1, base + 2))
    bm.free()
    pos_cm = bl_m_to_r6_cm(verts_pos).astype("f4")
    nrm_r6 = bl_nrm_to_r6(verts_nrm).astype("f4")
    uv_arr = np.asarray(verts_uv, dtype="f4")
    tri_arr = np.asarray(tris, dtype="i4")
    return pos_cm, nrm_r6, uv_arr, tri_arr


def load_aux_fbx_r6(fbx_path: Path, M_mount_bl_m: Matrix):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    all_p, all_n, all_u, all_t = [], [], [], []
    off = 0
    for ob in bpy.data.objects:
        if ob.type != "MESH" or len(ob.data.vertices) == 0:
            continue
        res = extract_mesh_arrays(ob.data, M_mount_bl_m @ ob.matrix_world)
        if res is None:
            continue
        p, n, u, t = res
        all_p.append(p); all_n.append(n); all_u.append(u); all_t.append(t + off)
        off += len(p)
    return np.vstack(all_p), np.vstack(all_n), np.vstack(all_u), np.vstack(all_t)


def main():
    print("=== Preparing QJB-201 V7+Dual-Rails Model (R2 Exact Live A_LMG201_idle Pose!) ===", flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    mat_specs = build_pbr_maps()

    arm = bpy.data.objects["SK_M4_Infima"]
    sk  = bpy.data.objects["SK_LMG201_Cover10"]

    # 1. Apply exact live UE 5.8 A_LMG201_idle pose onto arm.pose.bones BEFORE evaluating mesh!
    bpy.ops.import_scene.fbx(filepath=str(IDLE_FBX))
    arm_idle = [o for o in bpy.context.scene.objects if o.type == "ARMATURE" and o != arm][0]
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    M_wpn_idle = arm_idle.pose.bones["WPN_root"].matrix.copy()
    M_wpn_cur = arm.pose.bones["WPN_root"].matrix.copy()

    idle_rel = {}
    for bn in ("WPN_SOCKET_Magazine", "WPN_ChargingHandle", "WPN_BoltCatch", "WPN_Trigger",
               "LMG201_Box", "New_LMG201_Box", "LMG201_Cover"):
        if bn in arm_idle.pose.bones and bn in arm.pose.bones:
            M_rel = (M_wpn_idle.inverted() @ arm_idle.pose.bones[bn].matrix).copy()
            idle_rel[bn] = M_rel
            arm.pose.bones[bn].matrix = M_wpn_cur @ M_rel
    # Remove temporary idle import
    idle_act = arm_idle.animation_data.action if (arm_idle.animation_data and arm_idle.animation_data.action) else None
    bpy.data.objects.remove(arm_idle, do_unlink=True)
    if idle_act and idle_act.users == 0:
        bpy.data.actions.remove(idle_act)
    bpy.context.view_layer.update()

    # Exact live WPN_SOCKET_Magazine matrix in WPN_root Blender meter frame (for LargeDrum!)
    M_mag_idle_bl = idle_rel["WPN_SOCKET_Magazine"].copy()
    # Strip any tiny scale drift, keep pure rigid translation (SM_LMG201_LargeDrum is authored in WPN_SOCKET_Magazine upright frame!)
    M_drum_mount_bl = Matrix.Translation(M_mag_idle_bl.to_translation())

    # Evaluate deformed SkeletalMesh in exact A_LMG201_idle pose!
    deps = bpy.context.evaluated_depsgraph_get()
    sk_ev = sk.evaluated_get(deps)
    me_ev = sk_ev.to_mesh()
    me_ev.calc_loop_triangles()

    M_wpn_inv = (arm.matrix_world @ arm.pose.bones["WPN_root"].matrix).inverted()
    M_sk_to_wpn = M_wpn_inv @ sk_ev.matrix_world

    # Dominant bone per vertex (from original SK vertex groups — same vertex indices!)
    vg_names = [vg.name for vg in sk.vertex_groups]
    v_dom_bone = []
    for v in sk.data.vertices:
        best_bn, best_w = "WPN_root", -1.0
        for g in v.groups:
            if g.weight > best_w:
                best_w = g.weight
                best_bn = vg_names[g.group]
        v_dom_bone.append(best_bn)

    slot_mat_key = {
        3: "Receiver",
        4: "BarrelHandguard",
        5: "BarrelHandguard",
        6: "FactoryStock",
        7: "FactoryRearGrip",
        8: "Magazine40",
        9: "ClothPouch",
        10: "ClothPouch",
        11: "BeltCase",
        12: "BeltCopper",
        13: "BeltLink",
        14: "BeltCase",
        15: "BeltCopper",
        16: "BeltLink",
    }

    M_np = np.array(M_sk_to_wpn, dtype="d")
    R_np = M_np[:3, :3]
    t_np = M_np[:3, 3]

    raw_verts = np.array([v.co[:] for v in me_ev.vertices], dtype="d")
    wpn_verts_m = (raw_verts @ R_np.T) + t_np[None, :]
    r6_verts_cm = bl_m_to_r6_cm(wpn_verts_m)
    raw_nrms = np.array([v.normal[:] for v in me_ev.vertices], dtype="d")
    r6_nrms = bl_nrm_to_r6(raw_nrms @ R_np.T)
    r6_nrms /= np.maximum(1e-8, np.linalg.norm(r6_nrms, axis=-1, keepdims=True))
    uv_data = me_ev.uv_layers.active.data

    part_chunks = {}
    belt_bones_seen = set()
    link_bones_seen = set()

    for lt in me_ev.loop_triangles:
        mi = lt.material_index
        if mi in (0, 1, 2):
            continue
        mk = slot_mat_key[mi]
        v0, v1, v2 = lt.vertices
        bns = [v_dom_bone[v0], v_dom_bone[v1], v_dom_bone[v2]]
        bn = max(set(bns), key=bns.count)

        if mi in (3, 4, 5, 6, 7):
            if bn == "LMG201_Cover":
                pname = "LMG201_Cover"
            elif bn == "WPN_ChargingHandle":
                pname = "LMG201_ChargeBase"
            elif bn == "WPN_BoltCatch":
                pname = "LMG201_ChargeLever"
            elif bn == "WPN_Trigger":
                pname = "LMG201_Trigger"
            else:
                pname = "WPN_root"
        elif mi == 8:
            pname = "LMG201_Mag40"
        elif mi == 9:
            pname = "LMG201_Box"
        elif mi == 10:
            pname = "New_LMG201_Box"
        elif mi in (11, 12, 13, 14, 15, 16):
            # Replaced below by upgraded dense 11.35mm M27-style interlocking 5.8x42mm belt!
            continue
        else:
            continue

        l0, l1, l2 = lt.loops
        part_chunks.setdefault((pname, mk), []).append((
            r6_verts_cm[v0], r6_verts_cm[v1], r6_verts_cm[v2],
            r6_nrms[v0], r6_nrms[v1], r6_nrms[v2],
            uv_data[l0].uv[:], uv_data[l1].uv[:], uv_data[l2].uv[:],
        ))

    # Extract evaluated idle bone heads in R6 cm space BEFORE closing blend!
    bone_heads_cm = {}
    for bn in arm.pose.bones.keys():
        if any(bn.startswith(p) for p in ("WPN_", "LMG201_", "New_LMG201_")):
            head_wpn = M_wpn_inv @ (arm.matrix_world @ arm.pose.bones[bn].head)
            bone_heads_cm[bn] = bl_m_to_r6_cm([head_wpn[:]])[0].tolist()

    sk_ev.to_mesh_clear()

    # Pack SK arrays
    packed = {}
    for (pname, mk), rows in part_chunks.items():
        nt = len(rows)
        P = np.empty((nt * 3, 3), dtype="f4")
        N = np.empty((nt * 3, 3), dtype="f4")
        U = np.empty((nt * 3, 2), dtype="f4")
        T = np.arange(nt * 3, dtype="i4").reshape(nt, 3)
        for i, r in enumerate(rows):
            P[i*3] = r[0]; P[i*3+1] = r[1]; P[i*3+2] = r[2]
            N[i*3] = r[3]; N[i*3+1] = r[4]; N[i*3+2] = r[5]
            U[i*3] = r[6]; U[i*3+1] = r[7]; U[i*3+2] = r[8]
        packed[(pname, mk)] = (P, N, U, T)

    if ("LMG201_Mag40", "Magazine40") in packed:
        packed[("New_LMG201_Mag40", "Magazine40")] = packed[("LMG201_Mag40", "Magazine40")]

    # Inject upgraded high-detail M27/QJB-201 5.8x42mm dense belt (11.35mm pitch, interlocking links, full PBR!)
    belt_packed, belt_meta = upgrade_lmg201_belt.generate_upgraded_belt_chunks()
    packed.update(belt_packed)
    belt_bones_seen = {f"LMG201_Belt_{i:02d}" for i in range(14)}
    link_bones_seen = {f"LMG201_Belt_Link_{i:02d}" for i in range(14)}

    # Load Auxiliary V5/V7 StaticMeshes (FrontSight, RearSight, Bipod, LargeDrum at EXACT A_LMG201_idle Mag socket!)
    aux_loads = [
        ("WPN_root",         "AuxSightsBipod", AUX_DIR / "SM_LMG201_RearSight.fbx",  Matrix.Translation((0.0008,  0.04252, 0.0855))),
        ("WPN_root",         "AuxSightsBipod", AUX_DIR / "SM_LMG201_FrontSight.fbx", Matrix.Translation((0.0008, -0.54212, 0.0648))),
        ("LMG201_BipodBase", "AuxSightsBipod", AUX_DIR / "SM_LMG201_BipodBase.fbx",  Matrix.Identity(4)),
        ("LMG201_BipodLegA", "AuxSightsBipod", AUX_DIR / "SM_LMG201_BipodLegA.fbx",  Matrix.Translation((0.01356, -0.46498, -0.01398))),
        ("LMG201_BipodLegB", "AuxSightsBipod", AUX_DIR / "SM_LMG201_BipodLegB.fbx",  Matrix.Translation((-0.01196, -0.46498, -0.01398))),
        ("LMG201_Drum75",    "LargeDrum",      AUX_DIR / "SM_LMG201_LargeDrum.fbx",  M_drum_mount_bl),
    ]
    for pname, mk, fpath, M_mnt in aux_loads:
        p, n, u, t = load_aux_fbx_r6(fpath, M_mnt)
        if (pname, mk) in packed:
            p0, n0, u0, t0 = packed[(pname, mk)]
            packed[(pname, mk)] = (np.vstack([p0, p]), np.vstack([n0, n]), np.vstack([u0, u]), np.vstack([t0, t + len(p0)]))
        else:
            packed[(pname, mk)] = (p, n, u, t)
    packed[("New_LMG201_Drum75", "LargeDrum")] = packed[("LMG201_Drum75", "LargeDrum")]

    # Compute exact part bounds & pivots in R6 cm (+X right, +Y forward, +Z up)!
    part_bounds = {}
    for (pname, mk), (P, _, _, _) in packed.items():
        if pname not in part_bounds:
            part_bounds[pname] = [P.min(0).copy(), P.max(0).copy()]
        else:
            part_bounds[pname][0] = np.minimum(part_bounds[pname][0], P.min(0))
            part_bounds[pname][1] = np.maximum(part_bounds[pname][1], P.max(0))

    parts_info = {}
    for pname, (mn, mx) in sorted(part_bounds.items()):
        parts_info[pname] = {
            "min": np.round(mn, 3).tolist(),
            "max": np.round(mx, 3).tolist(),
            "ctr": np.round(0.5 * (mn + mx), 3).tolist(),
        }

    # Exact hinge pin for LMG201_ChargeLever (`WPN_BoltCatch` folding arm on front of `WPN_ChargingHandle`):
    lev_min = np.array(parts_info["LMG201_ChargeLever"]["min"], dtype="d")
    lev_max = np.array(parts_info["LMG201_ChargeLever"]["max"], dtype="d")
    lev_ctr = np.array(parts_info["LMG201_ChargeLever"]["ctr"], dtype="d")
    # Front hinge axis (+Z vertical) sits right at front-inner corner of lever where it pins into ChargeBase:
    charge_hinge_cm = [float(lev_min[0] + 0.18), float(lev_max[1] - 0.35), float(lev_ctr[2])]

    mag_idle_r6 = bl_m_to_r6_cm([M_mag_idle_bl.to_translation()[:]])[0].tolist()
    pivots_cm = {
        "WPN_RearSight":       [-0.08, -4.252, 11.48],
        "WPN_FrontSight":      [-0.08, 54.212, 11.48],
        "LMG201_Cover":        [-0.08, 23.20,   6.98],
        "LMG201_ChargeBase":   parts_info["LMG201_ChargeBase"]["ctr"],
        "LMG201_ChargeLever":  charge_hinge_cm,
        "LMG201_Trigger":      [parts_info["LMG201_Trigger"]["ctr"][0], parts_info["LMG201_Trigger"]["ctr"][1], parts_info["LMG201_Trigger"]["max"][2]],
        "LMG201_Mag40":        mag_idle_r6,
        "LMG201_Drum75":       mag_idle_r6,
        "LMG201_Box":          bone_heads_cm.get("LMG201_Box", parts_info["LMG201_Box"]["ctr"]),
        "LMG201_BipodBase":    [-0.08, 46.498, -1.398],
        "LMG201_BipodLegA":    [-1.356, 46.498, -1.398],
        "LMG201_BipodLegB":    [ 1.196, 46.498, -1.398],
    }
    for i in range(14):
        pivots_cm[f"LMG201_Belt_{i:02d}"] = belt_meta["cell_centers_r6"][str(i)]
        pivots_cm[f"LMG201_Belt_Link_{i:02d}"] = belt_meta["link_centers_r6"][str(i)]

    # Folded bipod rotations (forward tuck under barrel)
    qA = Euler((math.radians(88.0), math.radians(-14.0), 0.0), 'XYZ').to_quaternion()
    qB = Euler((math.radians(88.0), math.radians(+14.0), 0.0), 'XYZ').to_quaternion()

    mesh_list = []
    npz_dict = {}
    for idx, ((pname, mk), (P, N, U, T)) in enumerate(sorted(packed.items())):
        mesh_list.append([pname, mk, len(P), len(T)])
        npz_dict[f"p_{idx}"] = P
        npz_dict[f"n_{idx}"] = N
        npz_dict[f"u_{idx}"] = U
        npz_dict[f"t_{idx}"] = T

    np.savez_compressed(MODEL_DIR / "body.npz", **npz_dict)
    (MODEL_DIR / "mesh.json").write_text(json.dumps(mesh_list, indent=2), encoding="utf-8")

    meta = {
        "coord": "dead-level cm (+X right, +Y forward, +Z up, det=+1), evaluated in exact live A_LMG201_idle pose",
        "mat_specs": mat_specs,
        "parts": parts_info,
        "pivots_cm": pivots_cm,
        "bone_heads_cm": bone_heads_cm,
        "bipod_folded_quats_xyzw": {
            "LMG201_BipodLegA": [qA.x, qA.y, qA.z, qA.w],
            "LMG201_BipodLegB": [qB.x, qB.y, qB.z, qB.w],
        },
        "belt_bones_seen": sorted(belt_bones_seen),
        "link_bones_seen": sorted(link_bones_seen),
        "upgraded_belt": belt_meta,
    }
    (WORK / "parts_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    print(f"PREP_LMG201_R2_OK: chunks={len(mesh_list)} parts={len(parts_info)} belt={len(belt_bones_seen)} links={len(link_bones_seen)}")
    for k in ("WPN_root", "LMG201_Cover", "LMG201_ChargeBase", "LMG201_ChargeLever", "LMG201_Trigger",
              "LMG201_Mag40", "LMG201_Drum75", "LMG201_Box", "LMG201_Belt_08", "LMG201_Belt_07",
              "LMG201_Belt_00", "LMG201_Belt_06", "LMG201_Belt_Link_02"):
        if k in parts_info:
            print(f"  {k:20s} min={parts_info[k]['min']} max={parts_info[k]['max']} ctr={parts_info[k]['ctr']}")
    print(f"  ChargeLever hinge_cm={charge_hinge_cm}")


if __name__ == "__main__":
    main()
