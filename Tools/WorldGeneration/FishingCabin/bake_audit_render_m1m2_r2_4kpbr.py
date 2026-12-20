"""FishingCabin-R2 Master Pipeline:
  1. Pre-Audit (`--pre-audit-only`): Fast triangle-level Z-fighting & topology audit on R2 Hero source .blends
  2. Tight Cardinal Multi-Set UV Packing + UV Triangle Export for 9-Panel UV Packing Proof Sheet
  3. RTX 3080 Ti Cycles OptiX 4096x4096 Full-PBR GPU Baking (BC, N_GL, R, M, AO, H) across all sets
  4. Pure-4K-PBR Re-Bind + Clean FBX Export + Final Forensic Audit
  5. 12-Shot Cycles OptiX AgX 4K-PBR Hero Overview + Extreme Macro Close-Up Studio Rendering
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

THIS_DIR = Path(__file__).resolve().parent
TOOLS_HL = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/HunterLodge")
for _p in (THIS_DIR, TOOLS_HL):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from collections import defaultdict
from audit_hunter_lodge_forensics import poly2d_clip_area
from fc_r2_materials_and_uv import (
    BLEND_DIR,
    FBX_DIR,
    REV_DIR,
    SRC_ROOT,
    TEX4K_DIR,
    TEXTURE_SETS,
    TEXTURE_SET_CN,
    bake_texture_set_4k,
    bind_pure_baked_4k_pbr,
    generate_rectilinear_uvs_and_pack_sets,
    load_image_cached,
)

SHORE_4K_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/ForestFloor-Quixel")


def audit_mesh_object(obj: bpy.types.Object) -> dict:
    """Identical forensic coplanar Z-fighting & watertightness auditor running directly on an in-memory mesh object."""
    mesh = obj.data
    mat_names = [m.name.split(".")[0] if m else "None" for m in mesh.materials]
    mesh.calc_loop_triangles()
    mw = obj.matrix_world
    verts_cm = [((mw @ v.co) * 100.0) for v in mesh.vertices]

    bm = bmesh.new()
    bm.from_mesh(mesh)
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    non_manifold = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    bm.free()

    tris = []
    buckets = defaultdict(list)
    for ti, lt in enumerate(mesh.loop_triangles):
        v0, v1, v2 = verts_cm[lt.vertices[0]], verts_cm[lt.vertices[1]], verts_cm[lt.vertices[2]]
        cr = (v1 - v0).cross(v2 - v0)
        area = 0.5 * cr.length
        if area < 0.25:
            continue
        n = cr.normalized()
        cn = n.copy()
        if (cn.x < -1e-4) or (abs(cn.x) <= 1e-4 and cn.y < -1e-4) or (abs(cn.x) <= 1e-4 and abs(cn.y) <= 1e-4 and cn.z < 0.0):
            cn = -cn
        d = cn.dot(v0)
        mn = Vector((min(v0.x, v1.x, v2.x), min(v0.y, v1.y, v2.y), min(v0.z, v1.z, v2.z)))
        mx = Vector((max(v0.x, v1.x, v2.x), max(v0.y, v1.y, v2.y), max(v0.z, v1.z, v2.z)))
        mat_n = mat_names[lt.material_index] if lt.material_index < len(mat_names) else "None"
        idx = len(tris)
        tris.append((ti, v0, v1, v2, n, cn, d, mn, mx, mat_n, area, set(lt.vertices)))
        nk = (int(round(cn.x * 20)), int(round(cn.y * 20)), int(round(cn.z * 20)))
        dk = int(math.floor(d / 0.5))
        for dd in (dk - 1, dk, dk + 1):
            buckets[(nk, dd)].append(idx)

    seen_pairs = set()
    same_area = diff_area = 0.0
    same_cnt = diff_cnt = 0
    clusters = defaultdict(lambda: {"count": 0, "area_cm2": 0.0, "samples": []})

    for b_idx in buckets.values():
        nb = len(b_idx)
        if nb < 2:
            continue
        for i in range(nb):
            ia = b_idx[i]
            _, a0, a1, a2, na, cna, da, mna, mxa, ma, _, va = tris[ia]
            for j in range(i + 1, nb):
                ib = b_idx[j]
                pk = (ia, ib) if ia < ib else (ib, ia)
                if pk in seen_pairs:
                    continue
                seen_pairs.add(pk)
                _, b0, b1, b2, nb_v, cnb, db, mnb, mxb, mb, _, vb = tris[ib]
                if va & vb:
                    continue
                if na.dot(nb_v) < 0.996 or abs(da - db) > 0.35:
                    continue
                if mxa.x < mnb.x - 0.1 or mxb.x < mna.x - 0.1 or mxa.y < mnb.y - 0.1 or mxb.y < mna.y - 0.1 or mxa.z < mnb.z - 0.1 or mxb.z < mna.z - 0.1:
                    continue
                # Project onto dominant 2D plane
                ax, ay, az = abs(cna.x), abs(cna.y), abs(cna.z)
                if az >= ax and az >= ay:
                    pa = [(a0.x, a0.y), (a1.x, a1.y), (a2.x, a2.y)]
                    pb = [(b0.x, b0.y), (b1.x, b1.y), (b2.x, b2.y)]
                    ax_lbl = f"Z@{int(round(da / 5.0) * 5)}"
                elif ax >= ay and ax >= az:
                    pa = [(a0.y, a0.z), (a1.y, a1.z), (a2.y, a2.z)]
                    pb = [(b0.y, b0.z), (b1.y, b1.z), (b2.y, b2.z)]
                    ax_lbl = f"X@{int(round(da / 5.0) * 5)}"
                else:
                    pa = [(a0.x, a0.z), (a1.x, a1.z), (a2.x, a2.z)]
                    pb = [(b0.x, b0.z), (b1.x, b1.z), (b2.x, b2.z)]
                    ax_lbl = f"Y@{int(round(da / 5.0) * 5)}"
                ov = poly2d_clip_area(pa, pb)
                if ov < 0.5:
                    continue
                if ma == mb:
                    same_area += ov
                    same_cnt += 1
                else:
                    diff_area += ov
                    diff_cnt += 1
                key = f"{min(ma, mb)} vs {max(ma, mb)} | {ax_lbl}"
                cl = clusters[key]
                cl["count"] += 1
                cl["area_cm2"] += ov
                if len(cl["samples"]) < 3:
                    mid = (a0 + a1 + a2 + b0 + b1 + b2) / 6.0
                    cl["samples"].append([round(mid.x, 1), round(mid.y, 1), round(mid.z, 1), round(abs(da - db), 2), round(ov, 1)])

    top_cl = sorted(
        [{"cluster": k, "count": v["count"], "area_cm2": round(v["area_cm2"], 1), "samples": v["samples"]} for k, v in clusters.items()],
        key=lambda x: -x["area_cm2"],
    )
    return {
        "triangles": len(mesh.loop_triangles),
        "open_edges": open_edges,
        "non_manifold": non_manifold,
        "diff_mat_zfight_cm2": round(diff_area, 1),
        "diff_mat_zfight_pairs": diff_cnt,
        "same_mat_zfight_cm2": round(same_area, 1),
        "same_mat_zfight_pairs": same_cnt,
        "top_zfight_clusters": top_cl[:15],
    }


def dump_uv_tris_for_set(obj: bpy.types.Object, set_idx: int, out_npy: Path):
    """Export triangulated UV0 coordinates (N, 3, 2) float32 for exact pixel-level UV Sheet rendering & overlap verification."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    set_layer = bm.faces.layers.int.get("fc_uv_set")
    uv_l = bm.loops.layers.uv.get("UVMap")
    tris = []
    for f in bm.faces:
        if (f[set_layer] if set_layer else -1) != set_idx:
            continue
        uvs = [l[uv_l].uv for l in f.loops]
        for k in range(1, len(uvs) - 1):
            tris.append(((uvs[0].x, uvs[0].y), (uvs[k].x, uvs[k].y), (uvs[k + 1].x, uvs[k + 1].y)))
    bm.free()
    arr = np.asarray(tris, dtype=np.float32)
    out_npy.parent.mkdir(parents=True, exist_ok=True)
    np.save(str(out_npy), arr)


def run_pre_audit():
    all_ok = True
    for nm in ("SM_FC_FishingCabin", "SM_FC_FishingCabin_Wild", "SM_FC_LakePier", "SM_FC_LakePier_Wild"):
        bpy.ops.wm.open_mainfile(filepath=str(BLEND_DIR / f"{nm}_R2_Source.blend"))
        obj = bpy.data.objects[nm]
        res = audit_mesh_object(obj)
        ok = (
            res.get("open_edges", 1) == 0
            and res.get("non_manifold", 1) == 0
            and res.get("diff_mat_zfight_cm2", 1.0) == 0.0
            and res.get("same_mat_zfight_cm2", 1.0) == 0.0
        )
        if not ok:
            all_ok = False
        print(
            f"[PRE-AUDIT] {nm:26s} | pass={ok} | tris={res.get('triangles')} | open={res.get('open_edges')} | "
            f"nm={res.get('non_manifold')} | diff={res.get('diff_mat_zfight_cm2')}cm2 ({res.get('diff_mat_zfight_pairs')}) | "
            f"same={res.get('same_mat_zfight_cm2')}cm2 ({res.get('same_mat_zfight_pairs')})",
            flush=True,
        )
        if not ok:
            for cl in (res.get("top_zfight_clusters") or [])[:12]:
                print("   ZFIGHT:", cl, flush=True)
    print(f"PRE_AUDIT_ALL_PASS={all_ok}", flush=True)
    return all_ok


def pack_bake_export_all(res: int = 4096, ao_samples: int = 16):
    FBX_DIR.mkdir(parents=True, exist_ok=True)
    REV_DIR.mkdir(parents=True, exist_ok=True)
    uv_dump_dir = REV_DIR / "UVDumps"
    uv_dump_dir.mkdir(parents=True, exist_ok=True)

    uv_sets_ordered: list[dict] = []
    manifest: dict = {"resolution": res, "meshes": {}, "uv_sets": {}}
    forensic_all: dict = {"all_pass": True, "meshes": {}}

    jobs = [
        # (mesh_name, set_indices, out_name_map, record_in_12panel_uv_sheet)
        ("SM_FC_FishingCabin", [0, 1, 2, 3, 4, 5, 6, 7, 8], {}, True),
        ("SM_FC_LakePier", [9, 10, 11], {}, True),
        ("SM_FC_FishingCabin_Wild", [0, 1, 2, 3, 4, 5, 6, 7, 8, 12], {
            0: "Wild_Set01_Cabin_PlinthAndSteps",
            1: "Wild_Set02_Cabin_ChimneyAndHearth",
            2: "Wild_Set03_Cabin_RoofSlates_East",
            3: "Wild_Set04_Cabin_RoofSlates_WestVeranda",
            4: "Wild_Set05_Cabin_TimberFraming",
            5: "Wild_Set06_Cabin_VerandaWood",
            6: "Wild_Set07_Cabin_PlasterWalls",
            7: "Wild_Set08_Cabin_InteriorOakAndLoft",
            8: "Wild_Set09_Cabin_HeroDetailsHardware",
            12: "Set13_Wild_StormDebris",
        }, False),
        ("SM_FC_LakePier_Wild", [9, 10, 11, 12], {
            9: "Wild_Set10_Pier_DeckAndStairs",
            10: "Wild_Set11_Pier_PilingsAndSubstructure",
            11: "Wild_Set12_Pier_HardwareRopeBeacon",
            12: "Wild_Set13_Pier_StormDebris",
        }, False),
    ]

    for nm, set_indices, out_map, rec_primary in jobs:
        src_bl = BLEND_DIR / f"{nm}_R2_Source.blend"
        bpy.ops.wm.open_mainfile(filepath=str(src_bl))
        obj = bpy.data.objects[nm]

        # 1. Tight Cardinal Rectilinear Multi-Set UV Packing (0.00% overlap, strictly 0/90/180/270 deg!)
        uv_stats = generate_rectilinear_uvs_and_pack_sets(obj, margin=0.0006)
        for si in set_indices:
            base_sn = TEXTURE_SETS[si]
            out_sn = out_map.get(si, base_sn)
            if rec_primary:
                npy_fp = uv_dump_dir / f"{out_sn}_tris.npy"
                dump_uv_tris_for_set(obj, si, npy_fp)
                st = uv_stats.get(base_sn, {})
                uv_sets_ordered.append({
                    "set_name": out_sn,
                    "label_cn": TEXTURE_SET_CN.get(out_sn, out_sn),
                    "tris_npy": str(npy_fp),
                    **st,
                })
                manifest["uv_sets"][out_sn] = st

            # 2. RTX 3080 Ti OptiX 4K Full-PBR GPU Baking (BC, N_GL, R, M, H, AO)!
            bake_texture_set_4k(obj, si, res=res, ao_samples=ao_samples, out_set_name=out_sn)

        # 3. Strip source shaders & UV_SourceTile -> Bind ONLY Pure Baked 4K Full-PBR Maps on UVMap (UV0)!
        bind_pure_baked_4k_pbr(obj, set_name_override=out_map)

        # 4. Run Final Forensic Audit on Pure-4K-PBR Final Mesh!
        f_res = audit_mesh_object(obj)
        f_ok = (
            f_res.get("open_edges", 1) == 0
            and f_res.get("non_manifold", 1) == 0
            and f_res.get("diff_mat_zfight_cm2", 1.0) == 0.0
            and f_res.get("same_mat_zfight_cm2", 1.0) == 0.0
        )
        if not f_ok:
            forensic_all["all_pass"] = False
        forensic_all["meshes"][nm] = {"pass": f_ok, **f_res}
        print(
            f"[FINAL-AUDIT] {nm:26s} | pass={f_ok} | tris={f_res.get('triangles')} | open={f_res.get('open_edges')} | "
            f"diff={f_res.get('diff_mat_zfight_cm2')}cm2 | same={f_res.get('same_mat_zfight_cm2')}cm2",
            flush=True,
        )

        # 5. Save Final Pure-4K-PBR .blend & Export Production FBX!
        final_bl = BLEND_DIR / f"{nm}_R2_Pure4KPBR.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(final_bl))

        fbx_out = FBX_DIR / f"{nm}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_out),
            use_selection=True,
            apply_scale_options="FBX_SCALE_ALL",
            global_scale=1.0,
            mesh_smooth_type="FACE",
            add_leaf_bones=False,
            bake_anim=False,
            axis_forward="-Y",
            axis_up="Z",
        )
        manifest["meshes"][nm] = {
            "fbx": str(fbx_out),
            "blend_4kpbr": str(final_bl),
            "triangles": f_res.get("triangles"),
            "materials": [m.name for m in obj.data.materials if m],
            "forensic_pass": f_ok,
        }

    (REV_DIR / "uv_pack_audit_r2.json").write_text(json.dumps({"uv_sets_ordered": uv_sets_ordered}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (REV_DIR / "forensic_audit_m1m2_r2.json").write_text(json.dumps(forensic_all, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (SRC_ROOT / "m1m2_r2_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"R2_4KPBR_BAKE_AND_EXPORT_DONE | all_pass={forensic_all['all_pass']}", flush=True)


# =============================================================================
# 12-SHOT CYCLES OPTIX AGX 4K-PBR HERO OVERVIEW + EXTREME MACRO STUDIO RENDERER
# =============================================================================

def _append_pure_4k_obj(blend_path: Path, obj_name: str) -> bpy.types.Object:
    with bpy.data.libraries.load(str(blend_path), link=False) as (data_from, data_to):
        data_to.objects = [obj_name]
    obj = data_to.objects[0]
    bpy.context.collection.objects.link(obj)
    return obj


def _setup_lakeside_agx_stage(wild: bool = False, interior_mode: bool = False, samples: int = 80):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cabin_nm = "SM_FC_FishingCabin_Wild" if wild else "SM_FC_FishingCabin"
    pier_nm = "SM_FC_LakePier_Wild" if wild else "SM_FC_LakePier"

    cab = _append_pure_4k_obj(BLEND_DIR / f"{cabin_nm}_R2_Pure4KPBR.blend", cabin_nm)
    cab.location = (0.0, 0.0, 0.0)

    if not interior_mode:
        pier = _append_pure_4k_obj(BLEND_DIR / f"{pier_nm}_R2_Pure4KPBR.blend", pier_nm)
        pier.location = (4.90, 0.0, 0.0)

        # Real Quixel 4K Forest Floor Lakeside Bank (sloping gently into Emerald Lake!)
        bm = bmesh.new()
        uv_l = bm.loops.layers.uv.new("UVMap")
        pts = [
            (-16.0, -18.0, -0.02), (2.75, -18.0, -0.02), (6.50, -18.0, -2.35), (24.0, -18.0, -2.55),
            (-16.0, 18.0, -0.02), (2.75, 18.0, -0.02), (6.50, 18.0, -2.35), (24.0, 18.0, -2.55),
        ]
        vs = [bm.verts.new(p) for p in pts]
        for q in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6)):
            f = bm.faces.new([vs[i] for i in q])
            f.smooth = True
            for l in f.loops:
                l[uv_l].uv = (l.vert.co.x / 3.2, l.vert.co.y / 3.2)
        gme = bpy.data.meshes.new("LakesideBank")
        bm.to_mesh(gme)
        bm.free()
        gobj = bpy.data.objects.new("LakesideBank", gme)
        bpy.context.collection.objects.link(gobj)
        gmat = bpy.data.materials.new("Mat_Shore4K")
        gmat.use_nodes = True
        gnt = gmat.node_tree
        gbsdf = gnt.nodes["Principled BSDF"]
        t_gbc = gnt.nodes.new("ShaderNodeTexImage")
        t_gbc.image = load_image_cached(SHORE_4K_DIR / "Forest_Floor_sfjmafua_4K_BaseColor.jpg", "sRGB")
        t_gr = gnt.nodes.new("ShaderNodeTexImage")
        t_gr.image = load_image_cached(SHORE_4K_DIR / "Forest_Floor_sfjmafua_4K_Roughness.jpg", "Non-Color")
        t_gn = gnt.nodes.new("ShaderNodeTexImage")
        t_gn.image = load_image_cached(SHORE_4K_DIR / "Forest_Floor_sfjmafua_4K_Normal.jpg", "Non-Color")
        gnmap = gnt.nodes.new("ShaderNodeNormalMap")
        gnmap.inputs["Strength"].default_value = 0.85
        gnt.links.new(t_gbc.outputs["Color"], gbsdf.inputs["Base Color"])
        gnt.links.new(t_gr.outputs["Color"], gbsdf.inputs["Roughness"])
        gnt.links.new(t_gn.outputs["Color"], gnmap.inputs["Color"])
        gnt.links.new(gnmap.outputs["Normal"], gbsdf.inputs["Normal"])
        gme.materials.append(gmat)

        # Physical Reflective Rippled Emerald Lake Water Plane (Z = -1.45 m!)
        bpy.ops.mesh.primitive_plane_add(size=60.0, location=(14.0, 0.0, -1.45))
        wobj = bpy.context.active_object
        wmat = bpy.data.materials.new("Mat_EmeraldLakeWater")
        wmat.use_nodes = True
        wnt = wmat.node_tree
        wbsdf = wnt.nodes["Principled BSDF"]
        wbsdf.inputs["Base Color"].default_value = (0.025, 0.085, 0.095, 1.0)
        wbsdf.inputs["Roughness"].default_value = 0.045
        wbsdf.inputs["IOR"].default_value = 1.333
        if "Transmission Weight" in wbsdf.inputs:
            wbsdf.inputs["Transmission Weight"].default_value = 0.25
        # Subtle multi-octave lake ripples!
        tc = wnt.nodes.new("ShaderNodeTexCoord")
        nw = wnt.nodes.new("ShaderNodeTexNoise")
        nw.inputs["Scale"].default_value = 32.0
        nw.inputs["Detail"].default_value = 7.0
        nw.inputs["Roughness"].default_value = 0.55
        wb = wnt.nodes.new("ShaderNodeBump")
        wb.inputs["Strength"].default_value = 0.08
        wb.inputs["Distance"].default_value = 0.02
        wnt.links.new(tc.outputs["Object"], nw.inputs["Vector"])
        wnt.links.new(nw.outputs["Fac"], wb.inputs["Height"])
        wnt.links.new(wb.outputs["Normal"], wbsdf.inputs["Normal"])
        wobj.data.materials.append(wmat)

    # Physical Multiple-Scattering Golden-Afternoon Lakeside Sky (calibrated for true UE5 exposure!)
    world = bpy.data.worlds.new("LakesideNishitaWorld")
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground")
    wbg.inputs["Strength"].default_value = 0.12 if not interior_mode else 0.08
    sky = wnt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = True
    sky.sun_elevation = math.radians(20.0)
    sky.sun_rotation = math.radians(-142.0)
    for k_s, v_s in (("sun_intensity", 0.42), ("air_density", 1.35), ("aerosol_density", 1.55), ("ozone_density", 1.5)):
        if hasattr(sky, k_s):
            setattr(sky, k_s, v_s)
    wnt.links.new(sky.outputs["Color"], wbg.inputs["Color"])
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])
    bpy.context.scene.world = world

    # Warm Fireplace Firelight + Warm Fisherman's Beacon Lantern Point Lights (Restored state!)
    if not wild:
        def _add_warm_pt(lname, loc, energy, color, radius):
            ld = bpy.data.lights.new(lname, "POINT")
            ld.energy = energy
            ld.color = color
            ld.shadow_soft_size = radius
            lo = bpy.data.objects.new(lname, ld)
            lo.location = loc
            bpy.context.collection.objects.link(lo)

        if interior_mode:
            # Cozy amber firelight on the firewood logs & dark soot firebox + gentle cool daylight bounce!
            _add_warm_pt("HearthFire", (0.0, -3.12, 0.88), 220.0, (1.0, 0.48, 0.14), 0.24)
            _add_warm_pt("InteriorBounce", (0.4, 0.6, 2.35), 110.0, (0.86, 0.90, 0.98), 1.10)
        else:
            # Subtle warm amber glow inside all 3 brass lanterns (land door, lake door, pier-end beacon!)
            _add_warm_pt("Lamp_LandDoor", (-3.20, 1.08, 2.24), 65.0, (1.0, 0.58, 0.20), 0.14)
            _add_warm_pt("Lamp_LakeDoor", (3.20, 1.08, 2.24), 65.0, (1.0, 0.58, 0.20), 0.14)
            _add_warm_pt("Lamp_PierBeacon", (4.90 + 11.68, -1.12, 1.08), 140.0, (1.0, 0.58, 0.20), 0.16)

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        gpu_ok = False
        for d in prefs.devices:
            if d.type in ("OPTIX", "CUDA"):
                d.use = True
                gpu_ok = True
            else:
                d.use = False
        sc.cycles.device = "GPU" if gpu_ok else "CPU"
    except Exception:
        sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x = 1024
    sc.render.resolution_y = 660
    sc.render.image_settings.file_format = "PNG"
    # Filmic / AgX cinema color management!
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        sc.view_settings.view_transform = "Filmic"
    sc.view_settings.exposure = -0.25 if not interior_mode else 0.15


def _shoot(cam_pos, target, lens, out_path: Path):
    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = lens
    cam_d.clip_end = 500.0
    cam_o = bpy.data.objects.new("Cam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    cam_o.location = Vector(cam_pos)
    cam_o.rotation_euler = (Vector(target) - Vector(cam_pos)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam_o
    bpy.context.scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam_o, do_unlink=True)


def render_all_12_4kpbr_shots(samples: int = 80):
    td = REV_DIR / "Tiles"
    td.mkdir(parents=True, exist_ok=True)

    # Note: In Pure4KPBR .blend, coordinates are direct UE-meter axes:
    #   +X = Lakeward (Cabin X in [-2.7..+4.9], Pier X in [+4.9..+17.4])
    #   -Y = North (Chimney at Y=-4.1m, Pier Lamp Gallows at Y=-1.88m)
    #   +Y = South (Boat Slip at Y=+1.4m, Sun/South gable at Y=+3.6m)
    #   +Z = Up (Water=-1.45, PierDeck=-0.60, CabinFloor=+0.50, Ridge=+5.48, ChimneyCap=+6.87)

    # --- A. RESTORED EXTERIOR OVERVIEW + 5 EXTERIOR MACROS ---
    _setup_lakeside_agx_stage(wild=False, interior_mode=False, samples=samples)
    _shoot((23.8, 14.8, 6.8), (6.9, 0.0, 0.7), 31.0, td / "01_Restored_LakesideHero.png")
    _shoot((-12.4, -10.8, 5.2), (0.2, -0.1, 2.75), 35.0, td / "02_Restored_LandwardChimney.png")
    _shoot((21.5, 9.2, 2.2), (12.8, 0.2, -0.4), 32.0, td / "06_Restored_PierBoatSlip.png")

    # Extreme Close-Up Macro Shots (details under 1-3 m scrutiny!)
    # Macro 1: Sculpted 3D Leaping Trout & Crossed-Oars Plaque + Individual Beveled Slate Shingles + Veranda Joinery!
    _shoot((7.65, 1.45, 3.35), (5.05, 0.0, 2.95), 52.0, td / "M1_Macro_TroutCrest_Slates.png")
    # Macro 2: Sculpted 3D Fieldstone Chimney/Quoins + Patinated Copper Gutter/Downspout + Louvered Shutter Iron Strap Hinges!
    _shoot((-6.25, -5.85, 2.55), (-2.15, -2.65, 2.05), 42.0, td / "M2_Macro_StoneChimney_Shutter.png")
    # Macro 4: Organic Round Debarked Lake Pilings + Waterline Algae + Bolted Iron Collars + Carriage-Bolted Deck Planks!
    _shoot((10.90, 3.65, -0.25), (9.80, 0.35, -0.95), 44.0, td / "M4_Macro_RoundPilings_DeckBolts.png")
    # Macro 5: 2.5-Turn Stanchion-Wrapped Braided Hemp Rope + Cast-Iron Horn Cleat + Boat-Slip Timber & Rope Hull Fenders!
    _shoot((13.85, 3.85, 0.42), (11.65, 1.15, -0.78), 46.0, td / "M5_Macro_WrappedRope_BoatFenders.png")
    # Macro 6: Scroll-Forged Iron Pier-End Lantern Gallows + 5-Link Iron Chain + Brass/Glass Beacon + Bronze Rod-Rest Rack!
    _shoot((19.55, 2.45, 1.05), (16.55, -0.45, 0.45), 40.0, td / "M6_Macro_LanternGallows_RodRack.png")

    # --- B. RESTORED INTERIOR HEARTH & FIREPLACE IRONWORK MACRO ---
    _setup_lakeside_agx_stage(wild=False, interior_mode=True, samples=samples)
    _shoot((0.45, 2.55, 1.95), (0.0, -2.95, 2.05), 24.0, td / "03_Restored_InteriorHearth.png")
    _shoot((0.65, -0.45, 1.52), (-0.05, -3.15, 1.38), 38.0, td / "M3_Macro_Hearth_Ironwork.png")

    # --- C. WILD STORM-RAVAGED EXTERIOR VIEWS ---
    _setup_lakeside_agx_stage(wild=True, interior_mode=False, samples=samples)
    _shoot((23.8, 14.8, 6.8), (6.9, 0.0, 0.7), 31.0, td / "04_Wild_LakesideHero.png")
    _shoot((-12.4, -10.8, 5.2), (0.2, -0.1, 2.75), 35.0, td / "05_Wild_LandwardChimney.png")
    print("ALL_12_4KPBR_SHOTS_RENDERED_OK", flush=True)


def rebind_saved_4k_and_export():
    """Fast 8-second re-bind of ALREADY baked 4K PBR maps onto all 4 saved Pure4KPBR meshes (restoring Glass/Glow slots from Source)!"""
    from collections import Counter
    jobs = [
        ("SM_FC_FishingCabin", {}),
        ("SM_FC_LakePier", {}),
        ("SM_FC_FishingCabin_Wild", {
            0: "Wild_Set01_Cabin_PlinthAndSteps",
            1: "Wild_Set02_Cabin_ChimneyAndHearth",
            2: "Wild_Set03_Cabin_RoofSlates_East",
            3: "Wild_Set04_Cabin_RoofSlates_WestVeranda",
            4: "Wild_Set05_Cabin_TimberFraming",
            5: "Wild_Set06_Cabin_VerandaWood",
            6: "Wild_Set07_Cabin_PlasterWalls",
            7: "Wild_Set08_Cabin_InteriorOakAndLoft",
            8: "Wild_Set09_Cabin_HeroDetailsHardware",
            12: "Set13_Wild_StormDebris",
        }),
        ("SM_FC_LakePier_Wild", {
            9: "Wild_Set10_Pier_DeckAndStairs",
            10: "Wild_Set11_Pier_PilingsAndSubstructure",
            11: "Wild_Set12_Pier_HardwareRopeBeacon",
            12: "Wild_Set13_Pier_StormDebris",
        }),
    ]
    for nm, out_map in jobs:
        # Read original Glass/LanternGlow face indices from R2_Source.blend
        bpy.ops.wm.open_mainfile(filepath=str(BLEND_DIR / f"{nm}_R2_Source.blend"))
        src_me = bpy.data.objects[nm].data
        special_faces = {}
        for p in src_me.polygons:
            mn = src_me.materials[p.material_index].name if p.material_index < len(src_me.materials) else ""
            if "AntiqueGlass" in mn:
                special_faces[p.index] = "Mat_FC_AntiqueGlass"
            elif "LanternGlow" in mn:
                special_faces[p.index] = "Mat_FC_LanternGlow"

        # Open Pure4KPBR.blend (which ALREADY holds exact packed UVMap + fc_uv_set!)
        final_bl = BLEND_DIR / f"{nm}_R2_Pure4KPBR.blend"
        bpy.ops.wm.open_mainfile(filepath=str(final_bl))
        obj = bpy.data.objects[nm]
        me = obj.data

        # Temporarily restore special_faces material tags onto a dummy list so bind_pure_baked_4k_pbr preserves Glass & Glow!
        if special_faces:
            dummy_mats = [bpy.data.materials.new("_tmp_opaque"), bpy.data.materials.new("SrcMat_AntiqueGlass"), bpy.data.materials.new("SrcMat_LanternGlow")]
            me.materials.clear()
            for dm in dummy_mats:
                me.materials.append(dm)
            for p in me.polygons:
                sp = special_faces.get(p.index)
                if sp == "Mat_FC_AntiqueGlass":
                    p.material_index = 1
                elif sp == "Mat_FC_LanternGlow":
                    p.material_index = 2
                else:
                    p.material_index = 0

        bind_pure_baked_4k_pbr(obj, set_name_override=out_map)
        cnt = Counter(me.materials[p.material_index].name for p in me.polygons)
        print(f"[REBIND-OK] {nm:26s} | slots={len(me.materials)} | dist={dict(cnt)}", flush=True)

        bpy.ops.wm.save_as_mainfile(filepath=str(final_bl))
        fbx_out = FBX_DIR / f"{nm}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_out),
            use_selection=True,
            apply_scale_options="FBX_SCALE_ALL",
            global_scale=1.0,
            mesh_smooth_type="FACE",
            add_leaf_bones=False,
            bake_anim=False,
            axis_forward="-Y",
            axis_up="Z",
        )


def main():
    if "--pre-audit-only" in sys.argv:
        ok = run_pre_audit()
        sys.exit(0 if ok else 2)
    if "--rebind-and-render" in sys.argv:
        rebind_saved_4k_and_export()
        render_all_12_4kpbr_shots(samples=80)
        return
    if "--render-only" in sys.argv:
        render_all_12_4kpbr_shots(samples=80)
        return
    pack_bake_export_all(res=4096, ao_samples=16)
    render_all_12_4kpbr_shots(samples=80)


if __name__ == "__main__":
    main()
