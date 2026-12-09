"""Forensic Blender 5.1 Coplanar Z-Fighting, Watertightness & Reference Asset Profile Auditor for HunterLodge.

Scans ALL 29 LOD0 FBX meshes in HunterLodge/R1_20261207/{ArchFBX,PropsFBX} for:
  - Coplanar overlapping triangles (same-material & different-material Z-fighting, plane_dist < 0.35 cm, area > 0.5 cm^2)
  - Open boundary edges & non-manifold edges
  - Vertex color ('Col') channel ranges (R=crevice, G=mud/moss, B=edge wear)
Also probes exact 3D vertex/height profiles of:
  - SM_WHQ_medieval_fireplace (Quixel GLTF): open-back rim profile per Z slice, firebox cavity & ash floor Z!
  - WH_CHEST (SM_vigiaeoga_tier_2.gltf): lid height profile across XY!
  - WH_BARREL (SM_tmgpcg2fa_tier_2.gltf): recessed head Z vs raised chime rim Z!
  - SM_VillageDoorLeaf_Normandy120_{L,R}.fbx & SM_VillageDoorFrame_Normandy120.fbx: exact doorway clearances!
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HunterLodge/R1_20261207")
OUT_JSON = Path("F:/FPSGAMEData/ArtProduction/HunterLodge/R6_20261208/forensic_audit_r6_clean.json")


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def poly2d_clip_area(poly_a: list[tuple[float, float]], poly_b: list[tuple[float, float]]) -> float:
    """Sutherland-Hodgman 2D convex polygon intersection area (both in cm)."""
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def ensure_ccw(p):
        area2 = sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))
        return p if area2 >= 0 else list(reversed(p))

    out = ensure_ccw(poly_a)
    clip = ensure_ccw(poly_b)
    if not out or not clip:
        return 0.0
    for i in range(len(clip)):
        cp1 = clip[i]
        cp2 = clip[(i + 1) % len(clip)]
        inp = out
        out = []
        if not inp:
            break
        s = inp[-1]
        for e in inp:
            e_in = cross(cp1, cp2, e) >= -1e-6
            s_in = cross(cp1, cp2, s) >= -1e-6
            if e_in:
                if not s_in:
                    out.append(_seg_intersect(s, e, cp1, cp2))
                out.append(e)
            elif s_in:
                out.append(_seg_intersect(s, e, cp1, cp2))
            s = e
    if len(out) < 3:
        return 0.0
    area2 = sum(out[i][0] * out[(i + 1) % len(out)][1] - out[(i + 1) % len(out)][0] * out[i][1] for i in range(len(out)))
    return abs(area2) * 0.5


def _seg_intersect(p1, p2, p3, p4):
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = p3
    x4, y4 = p4
    den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(den) < 1e-12:
        return p2
    px = ((x1 * y2 - y1 * x2) * (x3 - x4) - (x1 - x2) * (x3 * y4 - y3 * x4)) / den
    py = ((x1 * y2 - y1 * x2) * (y3 - y4) - (y1 - y2) * (x3 * y4 - y3 * x4)) / den
    return (px, py)


def audit_fbx_mesh(fbx_path: Path) -> dict:
    clear_scene()
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not objs:
        return {"error": "no mesh"}
    obj = objs[0]
    mesh = obj.data
    mat_names = [m.name.split(".")[0] if m else "None" for m in mesh.materials]

    # Collect triangles in UE cm space: (x*100, -y*100, z*100)
    mesh.calc_loop_triangles()
    mw = obj.matrix_world
    verts_cm = []
    for v in mesh.vertices:
        w = mw @ v.co
        verts_cm.append(Vector((w.x * 100.0, -w.y * 100.0, w.z * 100.0)))

    # Open/non-manifold edges
    bm = bmesh.new()
    bm.from_mesh(mesh)
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    non_manifold = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    bm.free()

    # Vertex color stats
    vcol_stats = {}
    if mesh.color_attributes:
        ca = mesh.color_attributes[0]
        rs, gs, bs = [], [], []
        for item in ca.data:
            c = item.color
            rs.append(c[0])
            gs.append(c[1])
            bs.append(c[2])
        if rs:
            vcol_stats = {
                "R": [round(min(rs), 3), round(sum(rs) / len(rs), 3), round(max(rs), 3)],
                "G": [round(min(gs), 3), round(sum(gs) / len(gs), 3), round(max(gs), 3)],
                "B": [round(min(bs), 3), round(sum(bs) / len(bs), 3), round(max(bs), 3)],
            }

    # Build triangle list & bucket by quantized canonical plane normal + offset for fast coplanar detection
    tris = []
    buckets = defaultdict(list)
    for ti, lt in enumerate(mesh.loop_triangles):
        v0, v1, v2 = verts_cm[lt.vertices[0]], verts_cm[lt.vertices[1]], verts_cm[lt.vertices[2]]
        e1 = v1 - v0
        e2 = v2 - v0
        cr = e1.cross(e2)
        area = 0.5 * cr.length
        if area < 0.2:
            continue
        n = cr.normalized()
        # Canonicalize normal orientation so opposite-facing coplanar faces also land in the same bucket
        cn = n.copy()
        if (cn.x < -1e-4) or (abs(cn.x) <= 1e-4 and cn.y < -1e-4) or (abs(cn.x) <= 1e-4 and abs(cn.y) <= 1e-4 and cn.z < 0.0):
            cn = -cn
        d = cn.dot(v0)
        mn = Vector((min(v0.x, v1.x, v2.x), min(v0.y, v1.y, v2.y), min(v0.z, v1.z, v2.z)))
        mx = Vector((max(v0.x, v1.x, v2.x), max(v0.y, v1.y, v2.y), max(v0.z, v1.z, v2.z)))
        mat_n = mat_names[lt.material_index] if lt.material_index < len(mat_names) else "None"
        rec = (ti, v0, v1, v2, n, cn, d, mn, mx, mat_n, area, set(lt.vertices))
        idx = len(tris)
        tris.append(rec)
        # Insert into neighboring plane-d bins (0.5 cm bins) and normal bins
        nk = (int(round(cn.x * 20)), int(round(cn.y * 20)), int(round(cn.z * 20)))
        dk = int(math.floor(d / 0.5))
        for dd in (dk - 1, dk, dk + 1):
            buckets[(nk, dd)].append(idx)

    seen_pairs = set()
    same_mat_area = 0.0
    diff_mat_area = 0.0
    same_mat_cnt = 0
    diff_mat_cnt = 0
    clusters = defaultdict(lambda: {"count": 0, "area_cm2": 0.0, "samples": []})

    for b_indices in buckets.values():
        m = len(b_indices)
        if m < 2 or m > 1200:
            # For huge buckets (e.g., all floor triangles on same plane), sub-bucket spatially in 100cm cells!
            if m > 1200:
                sub = defaultdict(list)
                for ii in b_indices:
                    r = tris[ii]
                    x0, x1 = int(math.floor(r[7].x / 80.0)), int(math.floor(r[8].x / 80.0))
                    y0, y1 = int(math.floor(r[7].y / 80.0)), int(math.floor(r[8].y / 80.0))
                    z0, z1 = int(math.floor(r[7].z / 80.0)), int(math.floor(r[8].z / 80.0))
                    for gx in range(x0, x1 + 1):
                        for gy in range(y0, y1 + 1):
                            for gz in range(z0, z1 + 1):
                                sub[(gx, gy, gz)].append(ii)
                sub_lists = list(sub.values())
            else:
                sub_lists = [b_indices]
        else:
            sub_lists = [b_indices]

        for lst in sub_lists:
            nl = len(lst)
            for a_i in range(nl):
                ia = lst[a_i]
                ta = tris[ia]
                for b_i in range(a_i + 1, nl):
                    ib = lst[b_i]
                    pair_key = (ia, ib) if ia < ib else (ib, ia)
                    if pair_key in seen_pairs:
                        continue
                    tb = tris[ib]
                    # Skip triangles sharing vertices from same manifold mesh strip
                    if ta[11] & tb[11]:
                        continue
                    # Fast AABB reject (+0.4 cm tolerance)
                    if (ta[8].x + 0.4 < tb[7].x or tb[8].x + 0.4 < ta[7].x or
                        ta[8].y + 0.4 < tb[7].y or tb[8].y + 0.4 < ta[7].y or
                        ta[8].z + 0.4 < tb[7].z or tb[8].z + 0.4 < ta[7].z):
                        continue
                    # Check coplanarity & SAME facing direction (opposite facing back-to-back <0.35cm also matters for thin walls; check |dot|>0.996 and dot>0 for visible Z-fight)
                    dot_n = ta[4].dot(tb[4])
                    if dot_n < 0.994:
                        continue
                    # Plane distance
                    pdist = abs(ta[4].dot(tb[1] - ta[1]))
                    if pdist > 0.38:
                        continue
                    seen_pairs.add(pair_key)
                    # Project onto 2D basis perpendicular to normal
                    n = ta[4]
                    up = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.9 else Vector((1.0, 0.0, 0.0))
                    u_ax = n.cross(up).normalized()
                    v_ax = n.cross(u_ax).normalized()
                    pa = [(ta[k].dot(u_ax), ta[k].dot(v_ax)) for k in (1, 2, 3)]
                    pb = [(tb[k].dot(u_ax), tb[k].dot(v_ax)) for k in (1, 2, 3)]
                    ov_area = poly2d_clip_area(pa, pb)
                    if ov_area < 0.5:
                        continue
                    if ta[9] == tb[9]:
                        same_mat_cnt += 1
                        same_mat_area += ov_area
                    else:
                        diff_mat_cnt += 1
                        diff_mat_area += ov_area
                    # Cluster key: (mat_pair, major normal axis, plane coord rounded to 5cm)
                    mats_k = " vs ".join(sorted((ta[9], tb[9])))
                    ax_i = max(range(3), key=lambda k: abs(n[k]))
                    ax_lbl = ("+X" if n.x > 0 else "-X", "+Y" if n.y > 0 else "-Y", "+Z" if n.z > 0 else "-Z")[ax_i]
                    mid = (ta[1] + ta[2] + ta[3] + tb[1] + tb[2] + tb[3]) / 6.0
                    ckey = f"{mats_k} | {ax_lbl}@{round(mid[ax_i] / 5.0) * 5:.0f}"
                    cl = clusters[ckey]
                    cl["count"] += 1
                    cl["area_cm2"] += ov_area
                    if len(cl["samples"]) < 3:
                        cl["samples"].append([round(mid.x, 1), round(mid.y, 1), round(mid.z, 1), round(pdist, 2), round(ov_area, 1)])

    top_clusters = sorted(
        [{"cluster": k, "count": v["count"], "area_cm2": round(v["area_cm2"], 1), "samples": v["samples"]}
         for k, v in clusters.items()],
        key=lambda x: -x["area_cm2"],
    )[:18]

    return {
        "tris": len(mesh.loop_triangles),
        "open_edges": open_edges,
        "non_manifold": non_manifold,
        "vcol": vcol_stats,
        "diff_mat_zfight_pairs": diff_mat_cnt,
        "diff_mat_zfight_cm2": round(diff_mat_area, 1),
        "same_mat_zfight_pairs": same_mat_cnt,
        "same_mat_zfight_cm2": round(same_mat_area, 1),
        "top_zfight_clusters": top_clusters,
    }


def probe_external_assets() -> dict:
    out = {}

    # 1. Quixel SM_WHQ_medieval_fireplace
    fp_dir = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutR2/Fab/medieval_fireplace")
    fp_file = next((p for p in fp_dir.glob("*.gltf")), None) or next((p for p in fp_dir.glob("*.fbx")), None)
    if fp_file:
        clear_scene()
        if fp_file.suffix.lower() == ".gltf":
            bpy.ops.import_scene.gltf(filepath=str(fp_file))
        else:
            bpy.ops.import_scene.fbx(filepath=str(fp_file))
        objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        pts = []
        open_pts = []
        for o in objs:
            mw = o.matrix_world
            bm = bmesh.new()
            bm.from_mesh(o.data)
            for v in bm.verts:
                w = mw @ v.co
                pts.append((w.x * 100.0, w.y * 100.0, w.z * 100.0))
            for e in bm.edges:
                if len(e.link_faces) == 1:
                    for v in e.verts:
                        w = mw @ v.co
                        open_pts.append((w.x * 100.0, w.y * 100.0, w.z * 100.0))
            bm.free()
        # Slice profile by Z (every 20 cm) showing X span, Y span, and open-edge bounds!
        z_slices = {}
        for z0 in range(0, 180, 20):
            sl = [p for p in pts if z0 <= p[2] < z0 + 20]
            osl = [p for p in open_pts if z0 <= p[2] < z0 + 20]
            if sl:
                # Also probe interior center opening (|X| < 25) to find hearth ash floor Z & back wall Y!
                ctr = [p for p in sl if abs(p[0]) < 22.0]
                z_slices[f"Z_{z0}_{z0+20}"] = {
                    "x_minmax": [round(min(p[0] for p in sl), 1), round(max(p[0] for p in sl), 1)],
                    "y_minmax": [round(min(p[1] for p in sl), 1), round(max(p[1] for p in sl), 1)],
                    "ctr_y_minmax": [round(min(p[1] for p in ctr), 1), round(max(p[1] for p in ctr), 1)] if ctr else None,
                    "open_y_minmax": [round(min(p[1] for p in osl), 1), round(max(p[1] for p in osl), 1)] if osl else None,
                    "open_x_minmax": [round(min(p[0] for p in osl), 1), round(max(p[0] for p in osl), 1)] if osl else None,
                }
        out["medieval_fireplace_gltf"] = {
            "file": str(fp_file),
            "total_verts": len(pts),
            "open_boundary_verts": len(open_pts),
            "bounds_cm": {
                "min": [round(min(p[i] for p in pts), 2) for i in range(3)],
                "max": [round(max(p[i] for p in pts), 2) for i in range(3)],
            },
            "z_slices": z_slices,
        }

    # 2. WH_BARREL & WH_CHEST top-surface Z profile!
    for key, gpath in (
        ("WH_BARREL", Path("F:/FPSGAMEData/ArtProduction/HillsVillageWarehouse/R1/StagedGLTF/barrel/SM_tmgpcg2fa_tier_2.gltf")),
        ("WH_CHEST", Path("F:/FPSGAMEData/ArtProduction/HillsVillageWarehouse/R1/StagedGLTF/chest/SM_vigiaeoga_tier_2.gltf")),
    ):
        if not gpath.exists():
            continue
        clear_scene()
        bpy.ops.import_scene.gltf(filepath=str(gpath))
        objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        pts = []
        for o in objs:
            mw = o.matrix_world
            for v in o.data.vertices:
                w = mw @ v.co
                pts.append((w.x * 100.0, w.y * 100.0, w.z * 100.0))
        zmin, zmax = min(p[2] for p in pts), max(p[2] for p in pts)
        top_pts = [p for p in pts if p[2] > zmax - 15.0]
        inner_top = [p for p in top_pts if math.hypot(p[0], p[1]) < 15.0]
        outer_top = [p for p in top_pts if math.hypot(p[0], p[1]) >= 18.0]
        out[key] = {
            "bounds_cm": {
                "min": [round(min(p[i] for p in pts), 2) for i in range(3)],
                "max": [round(max(p[i] for p in pts), 2) for i in range(3)],
            },
            "inner_center_top_z_minmax": [round(min(p[2] for p in inner_top), 2), round(max(p[2] for p in inner_top), 2)] if inner_top else None,
            "outer_rim_top_z_minmax": [round(min(p[2] for p in outer_top), 2), round(max(p[2] for p in outer_top), 2)] if outer_top else None,
        }

    # 3. Approved Normandy120 Door Frame & Leaves
    door_dir = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/TemperateHillsVillage/VillageDoorsR1/Exchange")
    for fn in ("SM_VillageDoorFrame_Normandy120.fbx", "SM_VillageDoorLeaf_Normandy120_L.fbx", "SM_VillageDoorLeaf_Normandy120_R.fbx"):
        fp = door_dir / fn
        if not fp.exists():
            continue
        clear_scene()
        bpy.ops.import_scene.fbx(filepath=str(fp))
        objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        pts = []
        for o in objs:
            mw = o.matrix_world
            for v in o.data.vertices:
                w = mw @ v.co
                pts.append((w.x * 100.0, -w.y * 100.0, w.z * 100.0))
        out[fn] = {
            "min_ue_cm": [round(min(p[i] for p in pts), 2) for i in range(3)],
            "max_ue_cm": [round(max(p[i] for p in pts), 2) for i in range(3)],
        }
    return out


def main():
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    mesh_reports = {}
    for sub in ("ArchFBX", "PropsFBX"):
        folder = SRC_ROOT / sub
        for fbx in sorted(folder.glob("*.fbx")):
            if "_LOD1" in fbx.stem or "_LOD2" in fbx.stem:
                continue
            rep = audit_fbx_mesh(fbx)
            mesh_reports[fbx.stem] = rep
            flag = "CLEAN" if (rep["diff_mat_zfight_pairs"] == 0 and rep["same_mat_zfight_pairs"] == 0 and rep["open_edges"] == 0) else "ISSUES"
            print(
                f"[FORENSIC] {fbx.stem:28s} | {flag:6s} | tris={rep['tris']:5d} | open={rep['open_edges']} | "
                f"diffZF={rep['diff_mat_zfight_pairs']:3d}({rep['diff_mat_zfight_cm2']:7.1f}cm2) | "
                f"sameZF={rep['same_mat_zfight_pairs']:3d}({rep['same_mat_zfight_cm2']:7.1f}cm2) | "
                f"VColR={rep['vcol'].get('R')} G={rep['vcol'].get('G')}",
                flush=True,
            )

    ext = probe_external_assets()
    OUT_JSON.write_text(json.dumps({"meshes": mesh_reports, "external_profiles": ext}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"FORENSIC_AUDIT_OK -> {OUT_JSON}", flush=True)


if __name__ == "__main__":
    main()
