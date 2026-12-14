"""
Step 1B (V5 Native Bay Splice): Author Extended Energy Magazine ("聚能加长弹匣", SM_M4_EnergyAccel_ExtMagazine)
  - Loads F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/M4_EnergyAccelerator_Master.blend
  - ZERO pasted floating cubes & ZERO texture/geometry stretching!
  - Preserves exact native custom split normals, UV0, UV1, and all 3 material slots (M_M4Energy_PBR, M_M4Energy_MagBar, M_M4Energy_Hardware)
  - Cleanly bisects the native magazine along two exact inter-bump grooves (zb_A = -0.04098 m, zb_B = -0.06589 m)
    spanning 1 exact native waffle bay + 3 native sculpted gray protrusions on BOTH flanks
  - Translates the lower body + flared floorplate rigidly along exact magazine rake (+4.98 cm extended drop)
  - Splices 2 identical native waffle bays seamlessly -> 5 crisp native waffle bays + 14 native sculpted gray glowing cells
    on BOTH flanks (28 native glowing bumps total!), with continuous UV1.y in [0..14] driving M_M4Energy_MagBar!
  - Exports SM_M4_EnergyAccel_ExtMagazine.bin (weapon_comp_cm, uv_sets=2) & updates Exports/manifest.json
  - Renders 1024x1024 transparent icon + side-by-side macro comparison (8-cell vs 14-cell native bumps!) on OptiX GPU
"""

import json
import math
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Vector

PROD = Path(r"F:\FPSGAMEData\ArtProduction\M4EnergyAccelerator_20261213")
REV = Path(r"F:\FPSGAMEData\ArtReviews\M4EnergyAccelerator_20261213")
SRC_BLEND = PROD / "Source" / "M4_EnergyAccelerator_Master.blend"
EXP_DIR = PROD / "Exports"
ATT_DIR = PROD / "Attachments"
ICON_RAW_DIR = PROD / "IconsRaw"
CONTRACTS_PATH = Path(r"F:\FPSGAMEData\ArtProduction\M4FrostArcane_20261213\Contracts\m4_exact_contracts.json")

CONTRACTS = json.loads(CONTRACTS_PATH.read_text(encoding="utf-8"))
WPN_ROOT_MAT = np.array(CONTRACTS["wpn_root_matrix_world"], dtype=np.float64)
FLIP = np.array([0.01, -0.01, 0.01], dtype=np.float64)

# Exact inter-bump horizontal groove heights in Blender WPN_root metres (derived from native zm_A=-0.1058, zm_B=-0.1588):
ZB_A = 0.0722 + (-0.1058 - 0.135) * 0.470   # -0.040976 m (groove between bump #6 & #5)
ZB_B = 0.0722 + (-0.1588 - 0.135) * 0.470   # -0.065886 m (groove between bump #3 & #2)
DZ_BAY = ZB_B - ZB_A                         # -0.024910 m (-2.49 cm per 3-bump native waffle bay)
DY_BAY = (-0.0530 * 0.2056) * 0.470 * 0.86   # -0.0044045 m (exact +11.62 deg native rake shift!)
STEP_VEC = Vector((0.0, DY_BAY, DZ_BAY))
EXTRA_BAYS = 2                               # +2 bays = +4.98 cm extended drop, 8 + 6 = 14 native glowing bumps!


def wpn_b_to_ue_component_cm(pt_b: np.ndarray) -> np.ndarray:
    w = pt_b @ WPN_ROOT_MAT[:3, :3].T + WPN_ROOT_MAT[:3, 3]
    return w / FLIP


def copy_faces_with_shift(bm_src, faces_src, bm_dst, uv0_s, uv1_s, nl_s, uv0_d, uv1_d, nl_d,
                          shift: Vector, uv1_v_add: float):
    vmap = {}
    for f in faces_src:
        nvs = []
        for l in f.loops:
            vi = l.vert.index
            if vi not in vmap:
                vmap[vi] = bm_dst.verts.new(l.vert.co + shift)
            nvs.append(vmap[vi])
        try:
            nf = bm_dst.faces.new(nvs)
            nf.smooth = f.smooth
            nf.material_index = f.material_index
            for ls, ld in zip(f.loops, nf.loops):
                ld[uv0_d].uv = ls[uv0_s].uv.copy()
                u1 = ls[uv1_s].uv.copy()
                if f.material_index == 1:
                    u1.y += uv1_v_add
                ld[uv1_d].uv = u1
                ld[nl_d] = ls[nl_s].copy()
        except ValueError:
            pass


def _oriented_edge_dir(face, v0, v1) -> int:
    verts = [l.vert for l in face.loops]
    n = len(verts)
    for i in range(n):
        a, b = verts[i], verts[(i + 1) % n]
        if a == v0 and b == v1:
            return 1
        if a == v1 and b == v0:
            return -1
    return 0


def build_ext_magazine_native_splice(base_mag_obj):
    if "SM_M4_EnergyAccel_ExtMagazine" in bpy.data.objects:
        old = bpy.data.objects["SM_M4_EnergyAccel_ExtMagazine"]
        bpy.data.objects.remove(old, do_unlink=True)

    base_me = base_mag_obj.data
    orig_nrms = [tuple(n.vector) for n in base_me.corner_normals]

    bm_src = bmesh.new()
    bm_src.from_mesh(base_me)
    uv0_s = bm_src.loops.layers.uv[0]
    uv1_s = bm_src.loops.layers.uv[1]
    nl_s = bm_src.loops.layers.float_vector.new("orig_nrm")
    idx = 0
    for f in bm_src.faces:
        for l in f.loops:
            l[nl_s] = Vector(orig_nrms[idx])
            idx += 1

    # Bisect native magazine cleanly at exact inter-bump grooves ZB_A and ZB_B (interpolating UV0, UV1 & orig_nrm!)
    for z_cut in (ZB_A, ZB_B):
        geom = list(bm_src.verts) + list(bm_src.edges) + list(bm_src.faces)
        bmesh.ops.bisect_plane(
            bm_src, geom=geom, dist=1e-6,
            plane_co=Vector((0.0, 0.0, z_cut)),
            plane_no=Vector((0.0, 0.0, 1.0)),
            clear_inner=False, clear_outer=False,
        )

    # Measure exact ring centroids on ZB_A and ZB_B so repeated bays align dead-center with zero lateral step!
    ring_a_pts = [v.co for v in bm_src.verts if abs(v.co.z - ZB_A) < 5e-5]
    ring_b_pts = [v.co for v in bm_src.verts if abs(v.co.z - ZB_B) < 5e-5]
    if ring_a_pts and ring_b_pts:
        c_a = sum(ring_a_pts, Vector((0, 0, 0))) / float(len(ring_a_pts))
        c_b = sum(ring_b_pts, Vector((0, 0, 0))) / float(len(ring_b_pts))
        step_vec = Vector((c_b.x - c_a.x, c_b.y - c_a.y, DZ_BAY))
    else:
        step_vec = STEP_VEC.copy()

    top_f, mid_f, bot_f = [], [], []
    for f in bm_src.faces:
        cz = f.calc_center_median().z
        if cz > ZB_A:
            top_f.append(f)
        elif cz >= ZB_B:
            mid_f.append(f)
        else:
            bot_f.append(f)
    print(f"EXTMAG_SPLICE_SECTIONS: top={len(top_f)} mid_bay={len(mid_f)} bot={len(bot_f)} step=({step_vec.x:.5f},{step_vec.y:.5f},{step_vec.z:.5f})", flush=True)

    # Assemble TOP (locked 1:1!) + MID_0 + MID_1 + MID_2 + BOT (rigidly shifted, zero stretch!)
    bm_dst = bmesh.new()
    uv0_d = bm_dst.loops.layers.uv.new("UVMap")
    uv1_d = bm_dst.loops.layers.uv.new("UVMap2")
    nl_d = bm_dst.loops.layers.float_vector.new("orig_nrm")

    # Separate the two repeated bay junctions by a clean 0.15 mm micro-gap before exact bridge_loops stitching
    # so bridge_loops builds non-degenerate clean bridge quads with ZERO coincident-vertex non-manifold pinches!
    gap_z = 0.00015
    copy_faces_with_shift(bm_src, bot_f, bm_dst, uv0_s, uv1_s, nl_s, uv0_d, uv1_d, nl_d, step_vec * 2.0 + Vector((0, 0, -2.0 * gap_z)), 0.0)
    copy_faces_with_shift(bm_src, mid_f, bm_dst, uv0_s, uv1_s, nl_s, uv0_d, uv1_d, nl_d, step_vec * 2.0 + Vector((0, 0, -2.0 * gap_z)), 0.0)
    copy_faces_with_shift(bm_src, mid_f, bm_dst, uv0_s, uv1_s, nl_s, uv0_d, uv1_d, nl_d, step_vec * 1.0 + Vector((0, 0, -1.0 * gap_z)), 3.0)
    copy_faces_with_shift(bm_src, mid_f, bm_dst, uv0_s, uv1_s, nl_s, uv0_d, uv1_d, nl_d, Vector((0, 0, 0)), 6.0)
    copy_faces_with_shift(bm_src, top_f, bm_dst, uv0_s, uv1_s, nl_s, uv0_d, uv1_d, nl_d, Vector((0, 0, 0)), 6.0)
    bm_src.free()

    # 1) Exact 1e-5 weld ONLY at the two identical bisect seams (TOP<->MID_0 at ZB_A, and MID_2<->BOT at ZB_B + 2*DZ_BAY - 2*gap_z)
    exact_zs = [ZB_A, ZB_B + 2.0 * DZ_BAY - 2.0 * gap_z]
    exact_verts = [v for v in bm_dst.verts if any(abs(v.co.z - ez) < 2e-4 for ez in exact_zs)]
    if exact_verts:
        bmesh.ops.remove_doubles(bm_dst, verts=exact_verts, dist=2e-5)

    native_faces = set(bm_dst.faces)

    # 2) Cleanly stitch the two repeated-bay junctions (MID_0_bot <-> MID_1_top, MID_1_bot <-> MID_2_top) via bridge_loops!
    junc_zs = [ZB_B - 0.5 * gap_z, ZB_B + DZ_BAY - 1.5 * gap_z]
    bridged_faces = []
    for jz in junc_zs:
        open_e = [e for e in bm_dst.edges if len(e.link_faces) == 1 and abs(0.5 * (e.verts[0].co.z + e.verts[1].co.z) - jz) < 0.0012]
        if open_e:
            res_br = bmesh.ops.bridge_loops(bm_dst, edges=open_e)
            bf = list(res_br.get("faces", []))
            if bf:
                res_tri = bmesh.ops.triangulate(bm_dst, faces=bf)
                bridged_faces += list(res_tri.get("faces", []))

    # Inherit material, UV0, UV1, and consistent outward orientation on every bridged micro-seam triangle!
    if bridged_faces:
        bf_set = set(bridged_faces)
        # First check orientation against adjacent native faces
        bmesh.ops.recalc_face_normals(bm_dst, faces=bridged_faces)
        agree_opp = agree_same = 0
        for fc in bridged_faces:
            for e in fc.edges:
                nat_nb = [nf for nf in e.link_faces if nf in native_faces]
                if len(nat_nb) == 1:
                    d_c = _oriented_edge_dir(fc, e.verts[0], e.verts[1])
                    d_n = _oriented_edge_dir(nat_nb[0], e.verts[0], e.verts[1])
                    if d_c * d_n < 0: agree_opp += 1
                    elif d_c * d_n > 0: agree_same += 1
        if agree_same > agree_opp:
            for fc in bridged_faces:
                fc.normal_flip()
        bm_dst.normal_update()
        for fc in bridged_faces:
            fc.smooth = True
            # Copy material_index & UV0/UV1/normal from adjacent native loop sharing each vertex
            nb_mats = []
            for l in fc.loops:
                nat_loops = [nl_i for nl_i in l.vert.link_loops if nl_i.face in native_faces]
                if nat_loops:
                    src_l = nat_loops[0]
                    l[uv0_d].uv = src_l[uv0_d].uv.copy()
                    l[uv1_d].uv = src_l[uv1_d].uv.copy()
                    nb_mats.append(src_l.face.material_index)
                    vn = src_l[nl_d]
                    l[nl_d] = vn.normalized() if (vn.length > 1e-6 and vn.normalized().dot(fc.normal) > 0.1) else fc.normal.copy()
                else:
                    l[uv0_d].uv = (0.5, 0.5)
                    l[uv1_d].uv = (0.5, 0.5)
                    l[nl_d] = fc.normal.copy()
            fc.material_index = 1 if (nb_mats and all(m == 1 for m in nb_mats)) else 0

    bmesh.ops.dissolve_degenerate(bm_dst, dist=1e-6, edges=bm_dst.edges)
    ngons = [f for f in bm_dst.faces if len(f.verts) > 3]
    if ngons:
        bmesh.ops.triangulate(bm_dst, faces=ngons)
    bm_dst.normal_update()

    # Final sanitizer for any stray micro-sliver loop normal opposing face normal
    repaired_loops = 0
    for f in bm_dst.faces:
        if f.normal.length < 1e-8:
            continue
        fn = f.normal.normalized()
        for l in f.loops:
            vn = l[nl_d]
            if vn.length < 1e-6 or vn.normalized().dot(fn) < 0.05:
                l[nl_d] = fn.copy()
                repaired_loops += 1

    open_e_cnt = sum(1 for e in bm_dst.edges if len(e.link_faces) == 1)
    nonman_cnt = sum(1 for e in bm_dst.edges if len(e.link_faces) > 2)

    loop_nrms = []
    for f in bm_dst.faces:
        f.smooth = True
        for l in f.loops:
            n = l[nl_d]
            loop_nrms.append(tuple(n.normalized()) if n.length > 1e-6 else (0.0, 0.0, 1.0))

    me_new = bpy.data.meshes.new("SM_M4_EnergyAccel_ExtMagazine_Mesh")
    for m in base_me.materials:
        me_new.materials.append(m)
    bm_dst.to_mesh(me_new)
    bm_dst.free()

    me_new.polygons.foreach_set("use_smooth", [True] * len(me_new.polygons))
    assert len(loop_nrms) == len(me_new.loops)
    me_new.normals_split_custom_set(loop_nrms)

    ob = bpy.data.objects.new("SM_M4_EnergyAccel_ExtMagazine", me_new)
    bpy.context.scene.collection.objects.link(ob)

    me_new.calc_loop_triangles()
    # Hard V6 Gate Assertion on ExtMagazine!
    assert open_e_cnt == 0, f"ExtMagazine still has open boundary edges (holes!): {open_e_cnt}"
    assert nonman_cnt == 0, f"ExtMagazine still has non-manifold edges: {nonman_cnt}"
    print(f"BUILT_EXTMAG_V6_WATERTIGHT: verts={len(me_new.vertices)} tris={len(me_new.loop_triangles)} bridged={len(bridged_faces)} repaired_loops={repaired_loops} open_e={open_e_cnt} nonman_e={nonman_cnt} slots={len(me_new.materials)}", flush=True)
    return ob


def export_ext_mag_bin(ob, out_path: Path):
    me = ob.data
    me.calc_loop_triangles()
    co = np.array([tuple(v.co) for v in me.vertices], dtype=np.float64)
    nn = np.array([tuple(n.vector) for n in me.corner_normals], dtype=np.float64)

    co = wpn_b_to_ue_component_cm(co)
    nn = nn @ WPN_ROOT_MAT[:3, :3].T
    nn = nn * np.array([1.0, -1.0, 1.0], dtype=np.float64)
    nn = np.divide(nn, np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-8))

    tris = np.array([tuple(f.vertices) for f in me.loop_triangles], dtype=np.int32)
    loops = np.array([tuple(f.loops) for f in me.loop_triangles], dtype=np.int32)
    mat_ids = np.array([int(f.material_index) for f in me.loop_triangles], dtype=np.int32)
    _, inv, counts = np.unique(np.sort(tris, axis=1), axis=0, return_inverse=True, return_counts=True)
    keep = counts[inv] == 1
    tris = tris[keep]; loops = loops[keep]; mat_ids = mat_ids[keep]

    uv0_raw = np.array([tuple(u.uv) for u in me.uv_layers[0].data], dtype=np.float32)
    uv0_raw[:, 1] = 1.0 - uv0_raw[:, 1]
    uv0 = uv0_raw[loops]
    uv1_raw = np.array([tuple(u.uv) for u in me.uv_layers[1].data], dtype=np.float32)
    uv1_raw[:, 1] = 1.0 - uv1_raw[:, 1]
    uv1 = uv1_raw[loops]

    head = {
        "name": ob.name,
        "file": out_path.name,
        "frame_mode": "weapon_comp_cm",
        "slots": ["M_M4Energy_PBR", "M_M4Energy_MagBar", "M_M4Energy_Hardware"],
        "vertices": int(len(co)),
        "triangles": int(len(tris)),
        "uv_sets": 2,
        "bbox_min_cm": [round(float(x), 3) for x in co.min(axis=0)],
        "bbox_max_cm": [round(float(x), 3) for x in co.max(axis=0)],
    }
    with out_path.open("wb") as f:
        f.write((json.dumps(head) + "\n").encode("utf-8"))
        co.astype(np.float32).tofile(f)
        tris.astype(np.int32).tofile(f)
        nn[loops].astype(np.float32).tofile(f)
        uv0.astype(np.float32).tofile(f)
        uv1.astype(np.float32).tofile(f)
        mat_ids.astype(np.int32).tofile(f)
    print(f"EXPORTED_EXT_MAG_BIN: {out_path.name} tris={len(tris)} uv_sets=2 bbox={head['bbox_min_cm']}..{head['bbox_max_cm']}", flush=True)
    return head


def render_icon_and_compare(ob_mag, ob_ext):
    scene = bpy.context.scene
    cam = scene.camera
    cam_d = cam.data

    def aim(eye, tgt, ortho_scale):
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
        cam_d.type = 'ORTHO'
        cam_d.ortho_scale = ortho_scale

    mesh_objs = [o for o in bpy.data.objects if o.type == 'MESH']
    for o in mesh_objs:
        o.hide_render = (o != ob_ext)

    scene.render.resolution_x = 1024
    scene.render.resolution_y = 1024
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = 'RGBA'
    scene.cycles.samples = 32
    aim((0.48, -0.132, -0.068), (0.0, -0.132, -0.068), 0.28)
    ICON_RAW_DIR.mkdir(parents=True, exist_ok=True)
    out_icon = ICON_RAW_DIR / "ue_m4a1_magazine_m4a1_energy_accel_ext_magazine.png"
    scene.render.filepath = str(out_icon)
    bpy.ops.render.render(write_still=True)
    print("RENDERED_EXT_MAG_ICON:", out_icon, flush=True)

    # Side-by-side macro comparison (8-cell Standard vs 14-cell Extended Native Sculpted Gray Protrusions!)
    for o in mesh_objs:
        o.hide_render = o not in (ob_mag, ob_ext)
    ob_mag.location = Vector((0.0,  0.055, 0.0))
    ob_ext.location = Vector((0.0, -0.055, 0.0))
    scene.render.resolution_x = 1100
    scene.render.resolution_y = 660
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = 'RGB'
    scene.cycles.samples = 24
    aim((0.55, -0.130, -0.068), (0.0, -0.130, -0.068), 0.34)
    out_cmp = REV / "bqa_05_energy_mag_vs_extmag.png"
    scene.render.filepath = str(out_cmp)
    bpy.ops.render.render(write_still=True)
    ob_mag.location = Vector((0, 0, 0))
    ob_ext.location = Vector((0, 0, 0))
    for o in mesh_objs:
        o.hide_render = False
    print("RENDERED_EXT_MAG_COMPARE:", out_cmp, flush=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SRC_BLEND))
    ob_mag = bpy.data.objects["SM_M4_EnergyAccel_Magazine"]
    ob_ext = build_ext_magazine_native_splice(ob_mag)

    head = export_ext_mag_bin(ob_ext, ATT_DIR / "SM_M4_EnergyAccel_ExtMagazine.bin")

    manifest_path = EXP_DIR / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["attachments"] = [a for a in manifest["attachments"] if a["name"] != "SM_M4_EnergyAccel_ExtMagazine"]
    manifest["attachments"].append(head)
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    render_icon_and_compare(ob_mag, ob_ext)
    bpy.ops.wm.save_as_mainfile(filepath=str(SRC_BLEND))
    print("M4_ENERGY_EXTMAG_V5_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
