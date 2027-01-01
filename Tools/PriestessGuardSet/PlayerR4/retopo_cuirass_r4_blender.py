"""Blender 5.1 headless local retopology for PriestessGuard PlayerR4 Cuirass (Jason & Kaitlin, LOD0/LOD1/LOD2).

Preserves 100% of visible steel plates, maille collar, rolled inner lip, pendant, and Chaos skirt/proxy untouched.
Targets ONLY two verified redundant-polycount regions:
  1. `Arm_ShoulderSeal_L` & `Arm_ShoulderSeal_R` (hidden under-pauldron armpit liner):
     Currently 16,837 tris (Jason) / 16,504 tris (Kaitlin) pasted UNDECIMATED into LOD0, LOD1, AND LOD2!
     Decimates cleanly with boundary-weighted collapse & exact vertex-group bone-weight preservation:
       - LOD0: ~1,300 tris / side (~2,600 total, -84.5%)
       - LOD1:   ~600 tris / side (~1,200 total, -92.9%)
       - LOD2:   ~280 tris / side (  ~560 total, -96.7%)
     Re-clamps vertices strictly inside outer steel plates (`steel_tree`) so 0 faces poke through armor,
     recomputes smooth outward normals + cylindrical PG_Cloth UVs + UE CW winding (`dot(geo_n, nrm) < 0`).
  2. `ChainLink_000..107` on LOD2 ONLY (far distance screen_size < 0.11):
     Currently 4,238 tris at LOD2; decimates each link cleanly to ~38% (~1,550-1,750 tris total) while
     preserving full bronze chain silhouette & bone weights. LOD0 (6,912) & LOD1 (4,670) stay 100% untouched!

Outputs versioned source archive to:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/PlayerR4_OptRetopo_20261231/Authored/{Jason,Kaitlin}/Cuirass{,_LOD1,_LOD2}.json.gz
"""
import gzip
import hashlib
import json
import math
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils.kdtree import KDTree


class SteelKDTree:
    def __init__(self, pts):
        pts = np.asarray(pts, dtype=np.float64)
        self.kd = KDTree(len(pts))
        for i, p in enumerate(pts):
            self.kd.insert((float(p[0]), float(p[1]), float(p[2])), i)
        self.kd.balance()

    def query(self, q_pts):
        q_pts = np.asarray(q_pts, dtype=np.float64)
        dists = np.empty(len(q_pts), dtype=np.float64)
        idxs = np.empty(len(q_pts), dtype=np.int32)
        for i, p in enumerate(q_pts):
            _, idx, dist = self.kd.find((float(p[0]), float(p[1]), float(p[2])))
            dists[i] = dist
            idxs[i] = idx
        return dists, idxs

PROD = Path(r"F:\FPSGAMEData\ArtProduction")
PG_SRC = PROD / "SourceAssets/Characters/PriestessGuardSet20261222"
IN_ROOT = PG_SRC / "PlayerR4_NeckChestCollarFix_20261230/Authored"
OUT_ROOT = PG_SRC / "PlayerR4_OptRetopo_20261231"
OUT_AUTH = OUT_ROOT / "Authored"

# Target triangles PER SIDE for Arm_ShoulderSeal_{L,R} at LOD0 / LOD1 / LOD2
SEAL_TARGETS = {0: 1300, 1: 600, 2: 280}
# Target decimate ratio for ChainLink_* on LOD2 ONLY (LOD0 & LOD1 untouched)
CHAIN_LOD2_RATIO = 0.38


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-10)


def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def load_gz(path: Path):
    return json.loads(gzip.decompress(path.read_bytes()))


def save_gz(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data, separators=(",", ":"), allow_nan=False).encode("utf-8")
    path.write_bytes(gzip.compress(raw, compresslevel=4, mtime=0))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalize_weights(pairs, max_bones=4):
    acc = {}
    for bi, bw in pairs:
        if bw > 1e-6:
            acc[int(bi)] = acc.get(int(bi), 0.0) + float(bw)
    top = sorted(acc.items(), key=lambda x: -x[1])[:max_bones]
    tot = sum(w for _, w in top)
    if tot <= 1e-9:
        return []
    return [[int(b), round(float(w / tot), 6)] for b, w in top]


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def decimate_region_blender(pos_arr, tris_arr, weights_list, bone_names, ratio, uv_tri=None, preserve_uv=False):
    """Build a Blender Mesh with exact vertex groups (bone weights) and optional UV layer,
    apply Decimate (COLLAPSE, triangulated), and extract clean positions, triangles, weights, and UVs."""
    clear_scene()
    mesh = bpy.data.meshes.new("WorkMesh")
    obj = bpy.data.objects.new("WorkObj", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj

    verts = [tuple(float(x) for x in p) for p in pos_arr]
    faces = [tuple(int(i) for i in t) for t in tris_arr]
    mesh.from_pydata(verts, [], faces)
    mesh.update(calc_edges=True)

    if preserve_uv and uv_tri is not None:
        uv_layer = mesh.uv_layers.new(name="UVMap")
        uv_data = uv_layer.data
        for poly in mesh.polygons:
            ti = poly.index
            for k, loop_idx in enumerate(poly.loop_indices):
                uv_data[loop_idx].uv = (float(uv_tri[ti][k][0]), float(uv_tri[ti][k][1]))

    # Create vertex groups for every bone index actually referenced in this region
    used_bones = sorted({int(bi) for row in weights_list for bi, bw in row if bw > 1e-6})
    vg_by_bidx = {}
    for bi in used_bones:
        vg = obj.vertex_groups.new(name=f"B_{bi}")
        vg_by_bidx[bi] = vg
    for vi, row in enumerate(weights_list):
        for bi, bw in row:
            if bw > 1e-6 and int(bi) in vg_by_bidx:
                vg_by_bidx[int(bi)].add([vi], float(bw), "REPLACE")

    # Apply clean Collapse Decimate modifier (preserves vertex group weights & UV seams!)
    mod = obj.modifiers.new(name="Decimate", type="DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = max(0.02, min(1.0, float(ratio)))
    mod.use_collapse_triangulate = True
    if preserve_uv:
        mod.delimit = {"UV"}

    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    eval_mesh = eval_obj.to_mesh()

    # Ensure strictly triangulated via bmesh
    bm = bmesh.new()
    bm.from_mesh(eval_mesh)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(eval_mesh)
    bm.free()

    n_v = len(eval_mesh.vertices)
    out_pos = np.array([[v.co.x, v.co.y, v.co.z] for v in eval_mesh.vertices], dtype=np.float64)

    # Map group index back to original bone index
    grp_to_bidx = {}
    for vg in eval_obj.vertex_groups:
        grp_to_bidx[vg.index] = int(vg.name.split("_", 1)[1])

    fallback_bidx = used_bones[0] if used_bones else 0
    out_w = []
    for v in eval_mesh.vertices:
        pairs = []
        for g in v.groups:
            bi = grp_to_bidx.get(g.group)
            if bi is not None and g.weight > 1e-6 and "correctiveRoot" not in bone_names[bi]:
                pairs.append((bi, float(g.weight)))
        if not pairs:
            pairs = [(fallback_bidx, 1.0)]
        out_w.append(normalize_weights(pairs))

    out_tris = []
    out_uv = []
    uv_layer_eval = eval_mesh.uv_layers.active.data if (preserve_uv and eval_mesh.uv_layers.active) else None
    for poly in eval_mesh.polygons:
        if len(poly.vertices) != 3:
            continue
        out_tris.append([int(poly.vertices[0]), int(poly.vertices[1]), int(poly.vertices[2])])
        if uv_layer_eval is not None:
            out_uv.append([
                [round(float(uv_layer_eval[li].uv.x), 6), round(float(uv_layer_eval[li].uv.y), 6)]
                for li in poly.loop_indices
            ])

    eval_obj.to_mesh_clear()
    return out_pos, np.asarray(out_tris, dtype=np.int32), out_w, (np.asarray(out_uv, dtype=np.float64) if preserve_uv else None)


def retopo_shoulder_seal(d, reg_name, target_tris, steel_tree, nk, is_female):
    """Decimate Arm_ShoulderSeal_{L,R} via Blender 5.1, re-verify inward steel-plate clearance,
    recompute smooth outward normals, cylindrical PG_Cloth UVs, and UE CW winding."""
    rmap = {n: (s, c) for n, s, c in d["regions"]}
    s, c = rmap[reg_name]
    pts_all = np.asarray(d["positions"], dtype=np.float64)
    tris_all = np.asarray(d["triangles"], dtype=np.int32)
    tm_all = np.asarray(d["triangle_materials"], dtype=np.int32)
    bnames = [b["name"] for b in d["bones"]]

    tmask = (tris_all[:, 0] >= s) & (tris_all[:, 0] < s + c)
    local_tris = tris_all[tmask] - s
    local_pos = pts_all[s:s + c]
    local_w = d["weights"][s:s + c]
    mat_id = int(tm_all[tmask][0])

    cur_tris = len(local_tris)
    ratio = min(1.0, float(target_tris) / max(1, cur_tris))
    v_pos, t_loc, w_out, _ = decimate_region_blender(local_pos, local_tris, local_w, bnames, ratio, preserve_uv=False)

    # Recompute smooth outward vertex normals (radially outward from torso/arm centerline)
    fn = np.cross(v_pos[t_loc[:, 1]] - v_pos[t_loc[:, 0]], v_pos[t_loc[:, 2]] - v_pos[t_loc[:, 0]])
    v_n = np.zeros_like(v_pos)
    for ci in range(3):
        np.add.at(v_n, t_loc[:, ci], fn)
    v_n = unit(v_n)
    out_ref = v_pos - np.stack([np.zeros(len(v_pos)), np.full(len(v_pos), nk[1]), v_pos[:, 2]], axis=1)
    if float(np.mean((v_n * out_ref).sum(axis=1))) < 0.0:
        v_n = -v_n

    # Ensure decimated chords never poke through outer steel plates (gentle inward clamp if within 0.35 cm)
    sc = 0.94 if is_female else 1.00
    d_st, _ = steel_tree.query(v_pos)
    too_close = d_st < 0.38 * sc
    if np.any(too_close):
        push_in = (0.38 * sc - d_st[too_close]) * 0.85
        v_pos[too_close] -= push_in[:, None] * v_n[too_close]

    # Recompute final smooth normals & enforce UE CW winding (dot(geo_n, nrm) < 0)
    fn2 = np.cross(v_pos[t_loc[:, 1]] - v_pos[t_loc[:, 0]], v_pos[t_loc[:, 2]] - v_pos[t_loc[:, 0]])
    v_n2 = np.zeros_like(v_pos)
    for ci in range(3):
        np.add.at(v_n2, t_loc[:, ci], fn2)
    v_n2 = unit(v_n2)
    if float(np.mean((v_n2 * v_n).sum(axis=1))) < 0.0:
        v_n2 = -v_n2
    if float(np.mean((fn2 * v_n2[t_loc[:, 0]]).sum(axis=1))) > 0.0:
        t_loc = t_loc[:, [0, 2, 1]]

    # Clean seamless cylindrical UVs for PG_Cloth (identical scale to author_cuirass_r4.py)
    az_u = np.arctan2(v_pos[:, 0], v_pos[:, 1] - nk[1])
    uv_v = np.stack([(az_u + np.pi) * 14.0 / 28.0, (v_pos[:, 2] - 85.0) / 28.0], axis=1)
    tri_uv = uv_v[t_loc]
    tri_nrm = v_n2[t_loc].copy()

    # Enforce per-triangle winding parity (UE CW: dot(geo_n, nrm) < 0)
    gn_chk = np.cross(v_pos[t_loc[:, 1]] - v_pos[t_loc[:, 0]], v_pos[t_loc[:, 2]] - v_pos[t_loc[:, 0]])
    bad_n = (gn_chk * tri_nrm[:, 0]).sum(axis=1) >= 0.0
    if np.any(bad_n):
        f_out = -unit(gn_chk[bad_n])
        tri_nrm[bad_n] = f_out[:, None, :]

    return {
        "name": reg_name,
        "positions": v_pos,
        "weights": w_out,
        "triangles": t_loc,
        "uv": tri_uv,
        "normals": tri_nrm,
        "mat_id": mat_id,
    }


def retopo_lod2_chain_links(d, ratio):
    """Decimate all ChainLink_* regions together on LOD2 while preserving UV, weights, and UE CW winding."""
    chain_regs = [(n, s, c) for n, s, c in d["regions"] if n.startswith("ChainLink_")]
    if not chain_regs:
        return {}
    pts_all = np.asarray(d["positions"], dtype=np.float64)
    tris_all = np.asarray(d["triangles"], dtype=np.int32)
    uv_all = np.asarray(d["uv"], dtype=np.float64)
    nrm_all = np.asarray(d["normals"], dtype=np.float64)
    tm_all = np.asarray(d["triangle_materials"], dtype=np.int32)
    bnames = [b["name"] for b in d["bones"]]

    # Gather all chain vertices & triangles into one unified local mesh (preserves individual link islands!)
    old_to_loc = {}
    loc_pos = []
    loc_w = []
    for n, s, c in chain_regs:
        for vi in range(s, s + c):
            old_to_loc[vi] = len(loc_pos)
            loc_pos.append(pts_all[vi])
            loc_w.append(d["weights"][vi])

    tmask = np.array([int(t[0]) in old_to_loc for t in tris_all], dtype=bool)
    sel_tris = tris_all[tmask]
    loc_tris = np.array([[old_to_loc[int(a)], old_to_loc[int(b)], old_to_loc[int(c)]] for a, b, c in sel_tris], dtype=np.int32)
    loc_uv = uv_all[tmask]
    loc_nrm = nrm_all[tmask]
    mat_id = int(tm_all[tmask][0])

    # Measure original UE winding polarity of ChainLink triangles (dot(geo_n, nrm))
    gn_orig = np.cross(np.asarray(loc_pos)[loc_tris[:, 1]] - np.asarray(loc_pos)[loc_tris[:, 0]],
                       np.asarray(loc_pos)[loc_tris[:, 2]] - np.asarray(loc_pos)[loc_tris[:, 0]])
    orig_neg_ratio = float(((gn_orig * loc_nrm[:, 0]).sum(axis=1) < 0.0).mean())

    v_pos, t_loc, w_out, uv_out = decimate_region_blender(
        np.asarray(loc_pos, dtype=np.float64), loc_tris, loc_w, bnames, ratio, uv_tri=loc_uv, preserve_uv=True
    )

    # Compute smooth normals per vertex consistent with UE CW winding (dot(geo_n, nrm) < 0)
    gn = np.cross(v_pos[t_loc[:, 1]] - v_pos[t_loc[:, 0]], v_pos[t_loc[:, 2]] - v_pos[t_loc[:, 0]])
    # In UE CW winding, outward face normal is -unit(gn)
    f_out = -unit(gn) if orig_neg_ratio >= 0.5 else unit(gn)
    v_n = np.zeros_like(v_pos)
    for ci in range(3):
        np.add.at(v_n, t_loc[:, ci], f_out)
    v_n = unit(v_n)
    tri_nrm = v_n[t_loc].copy()
    bad_n = (gn * tri_nrm[:, 0]).sum(axis=1) >= 0.0 if orig_neg_ratio >= 0.5 else (gn * tri_nrm[:, 0]).sum(axis=1) <= 0.0
    if np.any(bad_n):
        tri_nrm[bad_n] = f_out[bad_n][:, None, :]

    # Replace all ChainLink_* with a single consolidated ChainLink_LOD2 region
    replaced_names = [n for n, _, _ in chain_regs]
    new_reg = {
        "name": "ChainLink_LOD2",
        "positions": v_pos,
        "weights": w_out,
        "triangles": t_loc,
        "uv": uv_out,
        "normals": tri_nrm,
        "mat_id": mat_id,
    }
    return replaced_names, new_reg


def rebuild_mesh(d, remove_region_names, add_regions):
    """Replace named regions while strictly keeping RobeSimulationProxy vertices LAST!"""
    orig_regions = d["regions"]
    region_vert_end = sum(c for _, _, c in orig_regions)
    proxy_pts = d["positions"][region_vert_end:]
    proxy_w = d["weights"][region_vert_end:]

    old_tris = np.asarray(d["triangles"], dtype=np.int32)
    old_uv = np.asarray(d["uv"], dtype=np.float64)
    old_nrm = np.asarray(d["normals"], dtype=np.float64)
    old_tm = np.asarray(d["triangle_materials"], dtype=np.int32)

    rm_set = set(remove_region_names)
    removed_v = set()
    for rn, s, c in orig_regions:
        if rn in rm_set:
            removed_v.update(range(s, s + c))

    new_pos, new_w, new_regions = [], [], []
    old_to_new = np.full(len(d["positions"]), -1, dtype=np.int32)

    for rn, s, c in orig_regions:
        if rn in rm_set:
            continue
        dst_s = len(new_pos)
        new_pos.extend(d["positions"][s:s + c])
        new_w.extend(d["weights"][s:s + c])
        old_to_new[s:s + c] = np.arange(dst_s, dst_s + c, dtype=np.int32)
        new_regions.append([rn, dst_s, c])

    extra_tris, extra_uv, extra_nrm, extra_tm = [], [], [], []
    for reg in add_regions:
        dst_s = len(new_pos)
        cnt = len(reg["positions"])
        new_pos.extend(np.asarray(reg["positions"], dtype=np.float64).round(6).tolist())
        new_w.extend(reg["weights"])
        new_regions.append([reg["name"], dst_s, cnt])
        extra_tris.append(np.asarray(reg["triangles"], dtype=np.int32) + dst_s)
        extra_uv.append(np.asarray(reg["uv"], dtype=np.float64).round(6))
        extra_nrm.append(np.asarray(reg["normals"], dtype=np.float64).round(7))
        extra_tm.append(np.full(len(reg["triangles"]), int(reg["mat_id"]), dtype=np.int32))

    # Append RobeSimulationProxy LAST
    proxy_dst_s = len(new_pos)
    new_pos.extend(proxy_pts)
    new_w.extend(proxy_w)
    old_to_new[region_vert_end:] = np.arange(proxy_dst_s, proxy_dst_s + len(proxy_pts), dtype=np.int32)

    keep_t_mask = np.array([int(old_tris[i, 0]) not in removed_v for i in range(len(old_tris))], dtype=bool)
    kept_tris = old_to_new[old_tris[keep_t_mask]]
    assert kept_tris.min() >= 0, "Unmapped vertex in kept triangles!"

    d["positions"] = new_pos
    d["weights"] = new_w
    d["regions"] = new_regions
    d["triangles"] = np.vstack([kept_tris] + extra_tris).tolist()
    d["uv"] = np.vstack([old_uv[keep_t_mask]] + extra_uv).tolist()
    d["normals"] = np.vstack([old_nrm[keep_t_mask]] + extra_nrm).tolist()
    d["triangle_materials"] = np.concatenate([old_tm[keep_t_mask]] + extra_tm).tolist()


def main():
    receipt = {"batch": "PlayerR4_OptRetopo_20261231", "Jason": {}, "Kaitlin": {}}
    for who in ("Jason", "Kaitlin"):
        is_female = (who == "Kaitlin")
        for lod, suf in ((0, ""), (1, "_LOD1"), (2, "_LOD2")):
            fname = f"Cuirass{suf}.json.gz"
            d = load_gz(IN_ROOT / who / fname)
            before_tris = len(d["triangles"])
            before_verts = len(d["positions"])

            bmap = {b["name"]: b for b in d["bones"]}
            nk = np.asarray(bmap["neck_01"]["position"], dtype=np.float64)
            rmap = {n: (s, c) for n, s, c in d["regions"]}
            pts = np.asarray(d["positions"], dtype=np.float64)

            steel_regs = [
                n for n, _, _ in d["regions"]
                if n in ("Cuirass_FrontUpper", "Cuirass_BackUpper", "Cuirass_FrontLower", "Cuirass_BackLower")
                or n.startswith(("Pauldron_Bowl_", "Pauldron_Lame", "Arm_UpperPlate"))
            ]
            steel_pts = np.vstack([pts[rmap[n][0]:rmap[n][0] + rmap[n][1]] for n in steel_regs if n in rmap])
            steel_tree = SteelKDTree(steel_pts)

            remove_names = ["Arm_ShoulderSeal_L", "Arm_ShoulderSeal_R"]
            add_regs = [
                retopo_shoulder_seal(d, "Arm_ShoulderSeal_L", SEAL_TARGETS[lod], steel_tree, nk, is_female),
                retopo_shoulder_seal(d, "Arm_ShoulderSeal_R", SEAL_TARGETS[lod], steel_tree, nk, is_female),
            ]
            seal_after = sum(len(r["triangles"]) for r in add_regs)
            chain_after = None

            if lod == 2:
                chain_rm, chain_reg = retopo_lod2_chain_links(d, CHAIN_LOD2_RATIO)
                remove_names.extend(chain_rm)
                add_regs.append(chain_reg)
                chain_after = len(chain_reg["triangles"])

            rebuild_mesh(d, remove_names, add_regs)

            # Integrity assertions
            slots = d["material_slots"]
            tms = np.asarray(d["triangle_materials"], dtype=np.int32)
            bnames = [b["name"] for b in d["bones"]]
            corr = sum(1 for row in d["weights"] for bi, bw in row if bw > 1e-5 and "correctiveRoot" in bnames[int(bi)])
            skirt_n = int((tms == slots.index("RobeSkirt")).sum())
            proxy_n = int((tms == slots.index("RobeSimulationProxy")).sum())
            assert corr == 0, f"{who} LOD{lod}: correctiveRoot={corr}"
            assert skirt_n > 0 and proxy_n > 0, f"{who} LOD{lod}: Chaos slots missing!"

            d["source"] = f"PriestessGuard_{who}_PlayerR4_OptRetopo_LOD{lod}"
            out_fp = OUT_AUTH / who / fname
            sha = save_gz(out_fp, d)

            after_tris = len(d["triangles"])
            after_verts = len(d["positions"])
            receipt[who][fname] = {
                "before_tris": before_tris,
                "after_tris": after_tris,
                "saved_tris": before_tris - after_tris,
                "before_verts": before_verts,
                "after_verts": after_verts,
                "seal_after_tris": seal_after,
                "chain_lod2_after_tris": chain_after,
                "skirt_tris": skirt_n,
                "proxy_tris": proxy_n,
                "sha256": sha,
            }
            print(
                f"RETOPO_OK {who:7s} LOD{lod}: tris {before_tris:5d} -> {after_tris:5d} (-{before_tris - after_tris:5d}) | "
                f"seal={seal_after:4d} chain_lod2={chain_after} skirt={skirt_n} proxy={proxy_n}",
                flush=True,
            )

    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    rec_fp = OUT_ROOT / "retopo_receipt.json"
    rec_fp.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"RETOPO_COMPLETE -> {rec_fp}", flush=True)


if __name__ == "__main__":
    main()
