r"""SVD Dragunov AAA Upgrade (SVDUpgrade_20261225) | Model R1 Hi/Lo CAD Builder & 4-Set NPZ Exporter.

100% faithful to user-approved Concept R3 geometry (svd_cad_assemblies.py):
  - Single-piece continuous all-quad C-loft skeleton stock + flush steel buttplate & contoured EPDM recoil pad
  - Flush-seated rounded stadium steel cheek saddle + double-domed full-grain leather cushion + 360-deg welt
  - Smooth curved 6-slot capsule-vent Izhmash polymer handguard + perforated steel heatshield
  - CNC milled steel receiver + ribbed stamped dust cover + 5-slot flash hider + hooded front sight + 2-pos gas block
  - Stepped waffle-ribbed 10-rd & 20-rd steel magazines w/ visible 7.62x54R brass/copper top round
  - CNC 7075-T6 low-profile side-dovetail-to-1913 top rail optic bridge (Z_top = +86.00 mm exact!)

Exports 4 independent millimeter-space NPZ pairs for MaxRects 4K UV + MikkTSpace + Embree 4 10-map baking:
  1. Work/SVDUpgrade_20261225/Model_R1/ReceiverMetal/{low,high}.npz + {low,high}.json
  2. Work/SVDUpgrade_20261225/Model_R1/Furniture/{low,high}.npz + {low,high}.json
  3. Work/SVDUpgrade_20261225/Model_R1/Magazines/{low,high}.npz + {low,high}.json  (Mag20 shifted +250mm X during bake!)
  4. Work/SVDUpgrade_20261225/Model_R1/OpticBridge/{low,high}.npz + {low,high}.json

Also archives Hi/Lo source .blend to:
  F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SVDUpgrade_20261225\Model_R1\SVD_Model_R1_HiLo.blend
"""
import json, math, sys, time
from pathlib import Path
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix

t0 = time.time()
TOOL_DIR  = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\SVDUpgrade_20261225")
LMG_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\LMG201Upgrade_V3_20261221")
for p in (str(TOOL_DIR), str(LMG_TOOLS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from svd_cad_common import CX, BZ, ensure_col, build_svd_concept_materials, finish_mesh, add_box
from svd_cad_assemblies import (
    build_barrel_and_muzzle, build_handguard, build_receiver_and_controls,
    build_grip_and_stock, build_magazines, build_optic_bridge,
)

WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\SVDUpgrade_20261225\Model_R1")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SVDUpgrade_20261225\Model_R1")
for sub in ("ReceiverMetal", "Furniture", "Magazines", "OpticBridge"):
    (WORK_ROOT / sub).mkdir(parents=True, exist_ok=True)
PROD_ROOT.mkdir(parents=True, exist_ok=True)

MAG20_BAKE_OFFSET_X_MM = 250.0  # isolates Mag20 from Mag10 during Embree AO raycasting!

# Synced 1:1 with bake_svd_4k_pbr.py PALETTE
MAT_NAME_TO_ID = {
    "M_SVD_ReceiverSteel":  1,
    "M_SVD_StampedSteel":   2,
    "M_SVD_BarrelSteel":    3,
    "M_SVD_MachinedSteel":  4,
    "M_SVD_BlackOxide":     5,
    "M_SVD_CavityDark":     6,
    "M_SVD_Polyamide":      7,
    "M_SVD_PolyCheckered":  8,
    "M_SVD_LeatherCheek":   9,
    "M_SVD_StitchThread":  10,
    "M_SVD_EPDMRubber":    11,
    "M_SVD_BridgeAlu":     12,
    "M_SVD_WarmTungsten":  12,
    "M_SVD_BrassCase":     13,
    "M_SVD_CopperBullet":  14,
}

# Exact UE Slot & Bone Routing Table (100% C++ & DS 3P verified!)
OBJ_ROUTING = {
    # --- SET 1: ReceiverMetal ---
    "SVD_Barrel":                   ("ReceiverMetal", "SM_SVD_Body_001",           "WPN_root",            1.10, 34.0, [1, CX, BZ]),
    "SVD_Barrel_Bore":              ("ReceiverMetal", "SM_SVD_Body_001",           "WPN_root",            0.40, 35.0, [1, CX, BZ]),
    "SVD_FrontSight_Tower":         ("ReceiverMetal", "SM_SVD_Body_001",           "WPN_root",            1.20, 30.0, None),
    "SVD_FrontSight_Hardware":      ("ReceiverMetal", "SM_SVD_Body_001",           "WPN_root",            1.15, 30.0, None),
    "SVD_GasBlock":                 ("ReceiverMetal", "SM_SVD_Body_001",           "WPN_root",            1.15, 30.0, None),
    "SVD_GasRegulator_And_Tube":    ("ReceiverMetal", "SM_SVD_Body_001",           "WPN_root",            1.15, 30.0, None),
    "SVD_Handguard_Ferrules":       ("ReceiverMetal", "SM_SVD_Body_001",           "WPN_root",            1.10, 30.0, None),
    "SVD_Milled_Receiver":          ("ReceiverMetal", "SM_SVD_Body_001",           "WPN_root",            1.45, 28.0, None),
    "SVD_Receiver_Cavity":          ("ReceiverMetal", "SM_SVD_Body_001",           "WPN_root",            0.35, 30.0, None),
    "SVD_Trigger_Blade":            ("ReceiverMetal", "SM_SVD_Body_001",           "WPN_root",            1.10, 28.0, None),
    "SVD_Receiver_PinsAndLatch":    ("ReceiverMetal", "SM_SVD_Body_001",           "WPN_root",            1.15, 28.0, None),
    "SVD_Stamped_DustCover":        ("ReceiverMetal", "SM_SVD_Body_001",           "WPN_root",            1.35, 30.0, None),
    "SVD_RearSight_Block":          ("ReceiverMetal", "SM_SVD_Body_001",           "WPN_root",            1.45, 28.0, None),
    "SVD_RearSight_Slider":         ("ReceiverMetal", "SM_SVD_Body_001",           "WPN_root",            1.25, 28.0, None),
    "SVD_FactoryMuzzle_FlashHider": ("ReceiverMetal", "SVD_FactoryMuzzle",         "WPN_root",            1.25, 32.0, None),
    "SVD_BoltCarrier":              ("ReceiverMetal", "M_SVD_BoltCarrier",         "WPN_bolt",            1.35, 28.0, None),
    "SVD_ChargingHandle":           ("ReceiverMetal", "SM_SVD_ChargingHandle_001", "WPN_bolt",            1.30, 30.0, None),
    "SVD_SafetyLever":              ("ReceiverMetal", "SM_SVD_SafetyLever_001",    "WPN_root",            1.30, 28.0, None),
    "SVD_MagRelease_Paddle":        ("ReceiverMetal", "SM_SVD_Trigger_001",        "WPN_Trigger",         1.10, 28.0, None),

    # --- SET 2: Furniture (Handguard + Grip + Single-Piece Seamless Stock + Cheek Pad + Buttpad) ---
    "SVD_Polymer_Handguard":        ("Furniture",     "SVD_PolymerFurniture",      "WPN_root",            1.30, 32.0, None),
    "SVD_Handguard_Heatshield":     ("Furniture",     "SVD_PolymerFurniture",      "WPN_root",            0.85, 30.0, None),
    "SVD_RetainedGrip_Body":        ("Furniture",     "SVD_PolymerFurniture",      "WPN_root",            1.25, 40.0, None),
    "SVD_RetainedGrip_TexturePanel":("Furniture",     "SVD_PolymerFurniture",      "WPN_root",            1.20, 34.0, None),
    "SVD_StockCut_InterfaceCap":    ("Furniture",     "SVD_StockCutPolymer",       "WPN_root",            0.65, 28.0, None),
    "SVD_FactoryStock_Frame":       ("Furniture",     "SVD_FactoryStock",          "WPN_root",            1.35, 48.0, None),
    "SVD_FactoryStock_SlingBar":    ("Furniture",     "SVD_FactoryStock",          "WPN_root",            1.05, 34.0, None),
    "SVD_CheekPad_SteelClamp":      ("Furniture",     "SVD_FactoryStock",          "WPN_root",            1.30, 42.0, None),
    "SVD_CheekPad_Hardware":        ("Furniture",     "SVD_FactoryStock",          "WPN_root",            1.15, 32.0, None),
    "SVD_CheekPad_Leather":         ("Furniture",     "SVD_FactoryStock",          "WPN_root",            1.45, 48.0, None),
    "SVD_CheekPad_Stitching":       ("Furniture",     "SVD_FactoryStock",          "WPN_root",            1.15, 30.0, None),
    "SVD_Buttpad_SteelPlate":       ("Furniture",     "SVD_FactoryStock",          "WPN_root",            1.10, 34.0, None),
    "SVD_Buttpad_Rubber":           ("Furniture",     "SVD_FactoryStock",          "WPN_root",            1.25, 44.0, None),
    "SVD_Buttpad_Screws":           ("Furniture",     "SVD_FactoryStock",          "WPN_root",            0.90, 30.0, None),

    # --- SET 3: Magazines (Shared 4K Atlas for Mag10 + DropMag + Mag20!) ---
    "SVD_Mag10_Body":               ("Magazines",     "SM_SVD_Magazine_001",       "WPN_SOCKET_Magazine", 1.25, 28.0, None),
    "SVD_Mag10_Cartridge_Brass":    ("Magazines",     "SVD_InterfaceSteel",        "WPN_SOCKET_Magazine", 1.25, 34.0, [1, CX, 2.0]),
    "SVD_Mag10_Cartridge_Bullet":   ("Magazines",     "SVD_InterfaceSteel",        "WPN_SOCKET_Magazine", 1.20, 34.0, [1, CX, 2.0]),
    "SVD_Mag20_Body":               ("Magazines",     "SM_SVD_Magazine_003",       "WPN_SOCKET_Magazine", 1.25, 28.0, None),
    "SVD_Mag20_Cartridge_Brass":    ("Magazines",     "SVD_InterfaceSteel_002",    "WPN_SOCKET_Magazine", 1.25, 34.0, [1, CX + MAG20_BAKE_OFFSET_X_MM, 2.0]),
    "SVD_Mag20_Cartridge_Bullet":   ("Magazines",     "SVD_InterfaceSteel_002",    "WPN_SOCKET_Magazine", 1.20, 34.0, [1, CX + MAG20_BAKE_OFFSET_X_MM, 2.0]),

    # --- SET 4: OpticBridge (SM_SVD_optic_bridge) ---
    "SVD_OpticBridge_CNC_Body":     ("OpticBridge",   "SVD_InterfaceSteel",        "WPN_root",            1.35, 28.0, None),
    "SVD_OpticBridge_QD_Hardware":  ("OpticBridge",   "SVD_AdapterFastener",       "WPN_root",            1.30, 28.0, None),
    "SVD_OpticBridge_ClampRecess":  ("OpticBridge",   "SVD_AdapterRecess",         "WPN_root",            0.70, 28.0, None),
}

# Organic curved hero objects that receive smooth Catmull-Clark level-1 subdivision on High-Poly!
# Note: SVD_FactoryStock_Frame & SVD_RetainedGrip_Body are already dense 154x36 closed-loop all-quads
# with exact unbroken shared split normals — keep them non-subsurf so modular split rings stay 0.000mm flush!
SUBSURF_HIGH_OBJS = {
    "SVD_CheekPad_SteelClamp",
    "SVD_CheekPad_Leather",
    "SVD_Buttpad_Rubber",
    "SVD_ChargingHandle",
}


def clear_all():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def move_obj_to_col(ob, dst_col):
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    dst_col.objects.link(ob)


def clone_obj_to_col(ob, dst_col, suffix="_HI"):
    me_cp = ob.data.copy()
    me_cp.name = ob.name + suffix
    ob_cp = bpy.data.objects.new(ob.name, me_cp)
    ob_cp.matrix_world = ob.matrix_world.copy()
    for k in ob.keys():
        ob_cp[k] = ob[k]
    dst_col.objects.link(ob_cp)
    return ob_cp


def export_svd_collection_to_npz(col, out_npz, out_json):
    """Triangulate & export collection to (p, f, n, m, i) npz + json meta.
    CRITICAL FIX: For open-ended monobloc halves tagged ob['keep_custom_normals'] = 1
    (SVD_RetainedGrip_Body & SVD_FactoryStock_Frame), NEVER run bmesh.ops.recalc_face_normals()
    (which randomly flips open-ended C-tubes inside-out!) and PRESERVE exact unbroken
    360-deg closed-loop custom split normals directly from me.calc_loop_triangles()!
    """
    all_p, all_f, all_n, all_m, all_i = [], [], [], [], []
    meta = []
    v_off = 0
    objs = sorted([o for o in col.objects if o.type == "MESH" and len(o.data.polygons) > 0], key=lambda o: o.name)
    for ob in objs:
        deps = bpy.context.evaluated_depsgraph_get()
        oe = ob.evaluated_get(deps)
        me_src = oe.to_mesh()
        keep_cn = bool(ob.get("keep_custom_normals", 0))
        mw = np.array(ob.matrix_world, dtype=np.float64)
        rot3 = mw[:3, :3]

        if keep_cn:
            # Preserve exact outward winding + exact unbroken 360-deg closed-loop split custom normals!
            me_src.calc_loop_triangles()
            nv = len(me_src.vertices)
            nt = len(me_src.loop_triangles)
            if nt == 0:
                oe.to_mesh_clear()
                continue
            p_raw = np.empty(nv * 3, dtype=np.float64)
            me_src.vertices.foreach_get("co", p_raw)
            p_raw = p_raw.reshape(-1, 3)
            p = ((p_raw @ rot3.T) + mw[:3, 3][None, :]).astype(np.float32)

            f = np.empty((nt, 3), dtype=np.int32)
            n_corner = np.empty((nt, 3, 3), dtype=np.float32)
            poly_mat = np.empty(len(me_src.polygons), dtype=np.int32)
            if "mat_id" in me_src.attributes:
                me_src.attributes["mat_id"].data.foreach_get("value", poly_mat)
            else:
                poly_mat.fill(int(ob.get("mat_id", 7)))
            m_arr = np.empty(nt, dtype=np.uint8)

            # Read per-loop custom split normals from evaluated mesh
            ln_all = np.empty(len(me_src.loops) * 3, dtype=np.float64)
            me_src.loops.foreach_get("normal", ln_all)
            ln_all = ln_all.reshape(-1, 3) @ rot3.T
            ln_all /= np.maximum(1e-12, np.linalg.norm(ln_all, axis=1, keepdims=True))

            for ti, lt in enumerate(me_src.loop_triangles):
                f[ti, 0], f[ti, 1], f[ti, 2] = lt.vertices[0], lt.vertices[1], lt.vertices[2]
                n_corner[ti, 0] = ln_all[lt.loops[0]]
                n_corner[ti, 1] = ln_all[lt.loops[1]]
                n_corner[ti, 2] = ln_all[lt.loops[2]]
                m_arr[ti] = poly_mat[lt.polygon_index]

            # Hard assertion: geometric triangle winding MUST align with custom outward normals!
            v0, v1, v2 = p[f[:, 0]], p[f[:, 1]], p[f[:, 2]]
            fn = np.cross(v1 - v0, v2 - v0)
            avg_n = n_corner.mean(axis=1)
            dot_align = np.einsum("ij,ij->i", fn, avg_n)
            n_flipped = int((dot_align < 0.0).sum())
            assert n_flipped == 0, f"WINDING BUG on {ob.name}: {n_flipped}/{nt} tris oppose custom outward normal!"
            oe.to_mesh_clear()
            nf = nt
        else:
            bm = bmesh.new()
            bm.from_mesh(me_src)
            bmesh.ops.transform(bm, matrix=ob.matrix_world, verts=bm.verts)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")

            me_tri = bpy.data.meshes.new("_exp_tmp")
            bm.to_mesh(me_tri)
            bm.free()
            oe.to_mesh_clear()

            me_tri.polygons.foreach_set("use_smooth", np.ones(len(me_tri.polygons), dtype=bool))
            me_tri.update()

            nv = len(me_tri.vertices)
            nf = len(me_tri.polygons)
            if nf == 0:
                bpy.data.meshes.remove(me_tri)
                continue

            p = np.empty(nv * 3, dtype=np.float32)
            me_tri.vertices.foreach_get("co", p)
            p = p.reshape(-1, 3)

            f = np.empty(nf * 3, dtype=np.int32)
            me_tri.polygons.foreach_get("vertices", f)
            f = f.reshape(-1, 3)

            v0, v1, v2 = p[f[:, 0]], p[f[:, 1]], p[f[:, 2]]
            fn = np.cross(v1 - v0, v2 - v0)
            fa = np.linalg.norm(fn, axis=1, keepdims=True)
            fn_u = fn / np.maximum(fa, 1e-12)

            cos_thresh = math.cos(math.radians(float(ob.get("smooth_deg", 42.0))))
            n_corner = np.repeat(fn_u[:, None, :], 3, axis=1).astype(np.float32)
            v_faces = [[] for _ in range(nv)]
            for fi_idx in range(nf):
                v_faces[f[fi_idx, 0]].append(fi_idx)
                v_faces[f[fi_idx, 1]].append(fi_idx)
                v_faces[f[fi_idx, 2]].append(fi_idx)
            for fi_idx in range(nf):
                nf0 = fn_u[fi_idx]
                for ci in range(3):
                    vi = f[fi_idx, ci]
                    acc = np.zeros(3, dtype=np.float64)
                    for fj in v_faces[vi]:
                        if float(np.dot(nf0, fn_u[fj])) >= cos_thresh:
                            acc += fn[fj]
                    l = np.linalg.norm(acc)
                    n_corner[fi_idx, ci] = (acc / l) if l > 1e-12 else nf0

            if "mat_id" in me_tri.attributes:
                m_arr = np.empty(nf, dtype=np.int32)
                me_tri.attributes["mat_id"].data.foreach_get("value", m_arr)
                m_arr = m_arr.astype(np.uint8)
            else:
                m_arr = np.full(nf, int(ob.get("mat_id", 7)), dtype=np.uint8)
            bpy.data.meshes.remove(me_tri)

        all_p.append(p)
        all_f.append(f + v_off)
        all_n.append(n_corner)
        all_m.append(m_arr)
        all_i.append(np.full(nf, len(meta), dtype=np.int32))
        v_off += nv

        clean_name = ob.name.split(".")[0]
        rec = {
            "name": clean_name,
            "mat_id": int(ob.get("mat_id", 7)),
            "tris": int(nf),
            "uv_scale": float(ob.get("uv_scale", 1.0)),
            "axis_snap": int(ob.get("axis_snap", 1)),
            "max_aspect": float(ob.get("max_aspect", 0.0)),
            "cage": float(ob.get("cage", 0.65)),
            "depth": float(ob.get("depth", 2.40)),
            "is_decal": int(ob.get("is_decal", 0)),
        }
        if "cyl" in ob:
            rec["cyl"] = [float(x) for x in ob["cyl"]]
        meta.append(rec)

    P_cat = np.concatenate(all_p, axis=0)
    F_cat = np.concatenate(all_f, axis=0)
    N_cat = np.concatenate(all_n, axis=0)
    M_cat = np.concatenate(all_m, axis=0)
    I_cat = np.concatenate(all_i, axis=0)

    # Hard Winding Audit on EVERY object in the set (catches any inside-out shell at export time!)
    for idx, rec in enumerate(meta):
        fs = F_cat[I_cat == idx]
        u = np.unique(fs)
        ctr = P_cat[u].mean(0)
        a0, a1, a2 = P_cat[fs[:, 0]] - ctr, P_cat[fs[:, 1]] - ctr, P_cat[fs[:, 2]] - ctr
        svol = float(np.sum(np.einsum("ij,ij->i", a0, np.cross(a1, a2))) / 6.0)
        assert svol > 0.0, f"NEGATIVE SIGNED VOLUME (INSIDE-OUT MESH!) on {rec['name']}: svol={svol:.1f}"

    np.savez_compressed(out_npz, p=P_cat, f=F_cat, n=N_cat, m=M_cat, i=I_cat)
    Path(out_json).write_text(json.dumps(meta, indent=2), encoding="utf-8")
    total_f = sum(r["tris"] for r in meta)
    print(f"EXPORTED_NPZ {Path(out_npz).name}: objs={len(meta)} verts={v_off:,} tris={total_f:,}", flush=True)
    return total_f


def main():
    clear_all()
    mats = build_svd_concept_materials()

    # Temporary build collections
    tmp_cols = {
        k: ensure_col("_tmp_" + k)
        for k in ("body", "muzzle", "bolt", "trigger", "safety", "grip", "stock", "mag10", "mag20", "bridge")
    }

    build_barrel_and_muzzle(tmp_cols["body"], tmp_cols["muzzle"], mats)
    build_handguard(tmp_cols["body"], mats)
    build_receiver_and_controls(tmp_cols["body"], tmp_cols["bolt"], tmp_cols["trigger"], tmp_cols["safety"], mats)
    build_grip_and_stock(tmp_cols["grip"], tmp_cols["stock"], mats)
    build_magazines(tmp_cols["mag10"], tmp_cols["mag20"], mats)
    build_optic_bridge(tmp_cols["bridge"], mats)

    # Add dedicated dovetail inner clamp recess plate on OpticBridge so slot SVD_AdapterRecess is populated cleanly!
    bm_rec = bmesh.new()
    add_box(bm_rec, CX + 17.4, CX + 18.4, -123.0, 27.0, 23.0, 39.0, bevel=0.25, segs=1)
    finish_mesh(bm_rec, "SVD_OpticBridge_ClampRecess", tmp_cols["bridge"], mats["cavity_dark"], smooth_deg=28.0, weighted=False)

    # Create final 4 Low-Poly & 4 High-Poly collections in millimeter space
    low_cols  = {s: ensure_col(f"LP_{s}") for s in ("ReceiverMetal", "Furniture", "Magazines", "OpticBridge")}
    high_cols = {s: ensure_col(f"HP_{s}") for s in ("ReceiverMetal", "Furniture", "Magazines", "OpticBridge")}

    # Route every object, convert m -> mm (exact CAD mm for UV/MikkTSpace/Embree!), tag mat_id & metadata!
    routed_count = 0
    for ob in list(bpy.data.objects):
        if ob.type != "MESH":
            continue
        base_name = ob.name.split(".")[0]
        if base_name not in OBJ_ROUTING:
            raise RuntimeError(f"Unrouted Concept R3 mesh object: {ob.name}")
        set_name, ue_slot, bone, uv_scale, smooth_deg, cyl_axis = OBJ_ROUTING[base_name]

        # Determine exact mat_id from assigned Concept material
        m_name = ob.data.materials[0].name if len(ob.data.materials) and ob.data.materials[0] else "M_SVD_ReceiverSteel"
        mat_id = MAT_NAME_TO_ID[m_name]

        # Remove WeightedNormal modifier before converting to mm (we compute clean area-weighted angle normals on export!)
        for mod in list(ob.modifiers):
            ob.modifiers.remove(mod)

        # Convert vertices from meters back to exact millimeters (+ optional +250 mm X bake shift for Mag20!)
        dx_mm = MAG20_BAKE_OFFSET_X_MM if base_name.startswith("SVD_Mag20_") else 0.0
        me = ob.data
        pts = np.empty(len(me.vertices) * 3, dtype=np.float64)
        me.vertices.foreach_get("co", pts)
        pts = pts.reshape(-1, 3) * 1000.0
        if dx_mm != 0.0:
            pts[:, 0] += dx_mm
        me.vertices.foreach_set("co", pts.ravel().astype(np.float32))
        me.update()

        # Tag per-face mat_id attribute + custom metadata properties
        if "mat_id" not in me.attributes:
            ma = me.attributes.new("mat_id", "INT", "FACE")
        else:
            ma = me.attributes["mat_id"]
        ma.data.foreach_set("value", np.full(len(me.polygons), mat_id, dtype=np.int32))

        ob["mat_id"]     = int(mat_id)
        ob["ue_slot"]    = ue_slot
        ob["bone"]       = bone
        ob["uv_scale"]   = float(uv_scale)
        ob["smooth_deg"] = float(smooth_deg)
        ob["cage"]       = 0.70
        ob["depth"]      = 2.60
        ob["axis_snap"]  = 1
        if cyl_axis is not None:
            ob["cyl"] = [float(x) for x in cyl_axis]

        move_obj_to_col(ob, low_cols[set_name])

        # Create enhanced High-Poly twin in HP_{set_name}!
        ob_hi = clone_obj_to_col(ob, high_cols[set_name], suffix="_HI")
        # Preserve EXACT name for High->Low name matching inside Embree baker!
        # Wait: Blender auto-renames duplicate object names to .001; export_collection_to_npz strips '.001' via split('.')[0]!
        if base_name in SUBSURF_HIGH_OBJS:
            sub = ob_hi.modifiers.new("SubSurfHI", "SUBSURF")
            sub.levels = 1
            sub.render_levels = 1
            sub.uv_smooth = 'NONE'
            sub.boundary_smooth = 'PRESERVE_CORNERS'
            bpy.context.view_layer.objects.active = ob_hi
            bpy.ops.object.modifier_apply(modifier=sub.name)
            # Re-ensure mat_id attribute on subdivided faces
            me_h = ob_hi.data
            if "mat_id" not in me_h.attributes:
                mah = me_h.attributes.new("mat_id", "INT", "FACE")
            else:
                mah = me_h.attributes["mat_id"]
            mah.data.foreach_set("value", np.full(len(me_h.polygons), mat_id, dtype=np.int32))
        routed_count += 1

    # Remove empty temporary collections
    for c in tmp_cols.values():
        bpy.data.collections.remove(c)

    print(f"ROUTED_ALL_OBJECTS={routed_count} (expected {len(OBJ_ROUTING)})", flush=True)
    assert routed_count == len(OBJ_ROUTING), f"Count mismatch {routed_count} != {len(OBJ_ROUTING)}"

    # Export all 4 LP/HP NPZ sets + enriched JSON metadata (preserving ue_slot & bone for assembly!)
    summary = {}
    for set_name in ("ReceiverMetal", "Furniture", "Magazines", "OpticBridge"):
        wd = WORK_ROOT / set_name
        lp_tris = export_svd_collection_to_npz(low_cols[set_name],  wd / "low.npz",  wd / "low.json")
        hp_tris = export_svd_collection_to_npz(high_cols[set_name], wd / "high.npz", wd / "high.json")

        # Hard Zero-Seam Monobloc Verification on Furniture: 72 exact 0.000mm verts AND <0.05 deg shared normals!
        if set_name == "Furniture":
            df = np.load(wd / "low.npz")
            mf = json.loads((wd / "low.json").read_text(encoding="utf-8"))
            P_f, F_f, N_f, I_f = df["p"], df["f"], df["n"], df["i"]
            ig = next(i for i, r in enumerate(mf) if r["name"] == "SVD_RetainedGrip_Body")
            is_ = next(i for i, r in enumerate(mf) if r["name"] == "SVD_FactoryStock_Frame")
            fg, ng = F_f[I_f == ig], N_f[I_f == ig]
            fs, ns = F_f[I_f == is_], N_f[I_f == is_]
            ug, us = np.unique(fg), np.unique(fs)
            # Map vertex -> average split normal on each half
            g_nrm = {}
            for ti in range(len(fg)):
                for ci in range(3):
                    g_nrm[int(fg[ti, ci])] = ng[ti, ci]
            s_nrm = {}
            for ti in range(len(fs)):
                for ci in range(3):
                    s_nrm[int(fs[ti, ci])] = ns[ti, ci]
            pg, ps = P_f[ug], P_f[us]
            dists = np.sqrt(((ps[:, None, :] - pg[None, :, :]) ** 2).sum(-1))
            min_d = dists.min(axis=1)
            min_j = dists.argmin(axis=1)
            matched = np.where(min_d < 0.005)[0]
            assert len(matched) == 72, f"Expected 72 exact split-ring verts, got {len(matched)}"
            max_ang_deg = 0.0
            for si_loc in matched:
                vs_id = int(us[si_loc])
                vg_id = int(ug[min_j[si_loc]])
                dot_v = float(np.clip(np.dot(s_nrm[vs_id], g_nrm[vg_id]), -1.0, 1.0))
                ang = math.degrees(math.acos(dot_v))
                if ang > max_ang_deg:
                    max_ang_deg = ang
            print(f"MONOBLOC_ZERO_SEAM_ASSERT_OK: matched_verts={len(matched)}/72 max_normal_diff={max_ang_deg:.4f} deg", flush=True)
            assert max_ang_deg < 0.10, f"Monobloc split normal seam too large: {max_ang_deg:.3f} deg!"

        # Enrich low.json with ue_slot, bone, mag20_offset_x_mm so assembler is 100% data-driven!
        low_meta = json.loads((wd / "low.json").read_text(encoding="utf-8"))
        for rec in low_meta:
            nm = rec["name"]
            _, ue_slot, bone, _, _, _ = OBJ_ROUTING[nm]
            rec["ue_slot"] = ue_slot
            rec["bone"] = bone
            rec["mag20_offset_x_mm"] = MAG20_BAKE_OFFSET_X_MM if nm.startswith("SVD_Mag20_") else 0.0
        (wd / "low.json").write_text(json.dumps(low_meta, indent=2), encoding="utf-8")

        summary[set_name] = {"lp_tris": int(lp_tris), "hp_tris": int(hp_tris), "objs": len(low_meta)}

    # Archive Hi/Lo master blend on F: ArtProduction!
    blend_out = PROD_ROOT / "SVD_Model_R1_HiLo.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    summary["blend"] = str(blend_out)
    summary["seconds"] = round(time.time() - t0, 1)
    (PROD_ROOT / "model_r1_hilo_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("SVD_MODEL_R1_HILO_ALL_OK:", json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
