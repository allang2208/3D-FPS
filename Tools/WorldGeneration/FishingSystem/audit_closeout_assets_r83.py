"""FishingCabin & Session Closeout Audit v3: Exact StaticMesh tris/LODs/collision, SkeletalMesh LODs/tris,
Materials (`used_with_nanite`), and Textures via direct UE 5.8 UObject APIs (commandlet -NullRHI safe)."""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SCAN_ROOTS = [
    "/Game/ForestPathStudy/VillageRegion/FishingCabin",
    "/Game/Items/ProductionTools/FishingRod",
]
EXTRA_EXACT = [
    "/Game/ForestPathStudy/VillageRegion/Quarry/SM_QRY_WorkerShelter",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/EntranceV2/Meshes/SM_CAV_ExtAdit_V2",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/EntranceV2/Meshes/SM_CAV_ExtLantern_V2",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/EntranceV2/Meshes/SM_CAV_ExtMineCart_V2",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/EntranceV2/Meshes/SM_CAV_ExtSupplyBay_V2",
]

OUT_JSON = Path(r"F:\FPSGAMEData\ArtReviews\HillsForestPath\FishingCabin-R82\closeout_asset_audit.json")
OUT_JSON.parent.mkdir(parents=True, exist_ok=True)


def inspect_body_setup(bs):
    if not bs:
        return "None", 0, 0, {}
    col_flag = str(bs.get_editor_property("collision_trace_flag"))
    agg = bs.get_editor_property("agg_geom")
    boxes = len(agg.get_editor_property("box_elems"))
    spheres = len(agg.get_editor_property("sphere_elems"))
    sphy = len(agg.get_editor_property("sphyl_elems"))
    convex = len(agg.get_editor_property("convex_elems"))
    return col_flag, boxes + spheres + sphy + convex, convex, {
        "box": boxes, "sphere": spheres, "capsule": sphy, "convex": convex
    }


def get_sm_stats(sm):
    num_lods = int(sm.get_num_lods()) if hasattr(sm, "get_num_lods") else -1
    tris = []
    # In UE 5.8 Python, StaticMesh exposes get_num_triangles(lod) or get_num_sections / StaticMeshDescription
    for i in range(max(0, num_lods)):
        t = -1
        for fn_name in ("get_num_triangles", "get_number_tris"):
            if hasattr(sm, fn_name):
                try:
                    t = int(getattr(sm, fn_name)(i))
                    break
                except Exception:
                    pass
        if t < 0 and hasattr(sm, "get_static_mesh_description"):
            try:
                desc = sm.get_static_mesh_description(i)
                if desc and hasattr(desc, "get_triangle_count"):
                    t = int(desc.get_triangle_count())
            except Exception:
                pass
        tris.append(t)
    # Fallback via EditorStaticMeshLibrary if still -1
    if num_lods <= 0 or all(x < 0 for x in tris):
        # Also query source models / lod screen sizes
        pass
    screen_sizes = []
    try:
        ss_arr = u.EditorStaticMeshLibrary.get_lod_screen_sizes(sm)
        screen_sizes = [round(float(x), 3) for x in ss_arr]
    except Exception:
        pass
    return num_lods, tris, screen_sizes


def main():
    ar = u.AssetRegistryHelpers.get_asset_registry()
    ar.wait_for_completion()

    sm_rows, sk_rows, tex_issues, mat_rows = [], [], [], []
    mat_seen, pkg_seen = set(), set()
    sample_sm_methods = []

    def check_mat(mat_if):
        if not mat_if:
            return None
        base = mat_if.get_base_material() if hasattr(mat_if, "get_base_material") else mat_if
        if not base:
            return None
        bp = base.get_path_name()
        if bp not in mat_seen:
            mat_seen.add(bp)
            try:
                bm = str(base.get_editor_property("blend_mode"))
                uwn = bool(base.get_editor_property("used_with_nanite"))
                uwism = bool(base.get_editor_property("used_with_instanced_static_meshes"))
                mat_rows.append({"path": bp, "blend_mode": bm, "used_with_nanite": uwn, "used_with_ism": uwism})
            except Exception as ex:
                mat_rows.append({"path": bp, "err": str(ex)})
        return bp

    def inspect_asset_data(ad):
        nonlocal sample_sm_methods
        cls = str(ad.asset_class_path.asset_name)
        pkg = str(ad.package_name)
        if pkg in pkg_seen:
            return
        pkg_seen.add(pkg)
        if cls == "StaticMesh":
            sm = ad.get_asset()
            if not sm:
                return
            if not sample_sm_methods:
                sample_sm_methods = [m for m in dir(sm) if any(k in m.lower() for k in ("lod", "tri", "vert", "nanite", "desc", "bound"))]
            ns = sm.get_editor_property("nanite_settings")
            nanite_on = bool(ns.get_editor_property("enabled"))
            fb_pct = float(ns.get_editor_property("fallback_percent_triangles"))
            exp_tan = bool(ns.get_editor_property("explicit_tangents"))
            num_lods, tris, scr = get_sm_stats(sm)
            # Also read AssetRegistry tag "Triangles" if available!
            ar_tris = ad.get_tag_value("Triangles")
            ar_lods = ad.get_tag_value("LODs")
            ar_nanite = ad.get_tag_value("NaniteEnabled")
            col_flag, simp_total, conv_cnt, col_detail = inspect_body_setup(sm.get_editor_property("body_setup"))
            mats = []
            for slot in sm.get_editor_property("static_materials"):
                bp = check_mat(slot.get_editor_property("material_interface"))
                if bp:
                    mats.append(bp)
            sm_rows.append({
                "pkg": pkg,
                "nanite": nanite_on,
                "ar_nanite": str(ar_nanite),
                "fallback_pct": round(fb_pct, 3),
                "explicit_tangents": exp_tan,
                "num_lods": num_lods,
                "ar_lods": str(ar_lods),
                "tris": tris,
                "ar_tris": str(ar_tris),
                "lod_screen_sizes": scr,
                "simple_col": simp_total,
                "convex_col": conv_cnt,
                "col_detail": col_detail,
                "col_trace_flag": col_flag,
                "base_mats": sorted(set(mats)),
            })
        elif cls == "SkeletalMesh":
            sk = ad.get_asset()
            if not sk:
                return
            num_lods = int(sk.get_lod_count()) if hasattr(sk, "get_lod_count") else -1
            ar_tris = ad.get_tag_value("Triangles")
            ar_lods = ad.get_tag_value("LODs")
            ar_bones = ad.get_tag_value("Bones")
            mats = []
            try:
                for slot in sk.get_editor_property("materials"):
                    bp = check_mat(slot.get_editor_property("material_interface"))
                    if bp:
                        mats.append(bp)
            except Exception:
                pass
            sk_rows.append({
                "pkg": pkg,
                "num_lods": num_lods,
                "ar_lods": str(ar_lods),
                "ar_tris": str(ar_tris),
                "ar_bones": str(ar_bones),
                "base_mats": sorted(set(mats)),
            })
        elif cls == "Texture2D":
            tex = ad.get_asset()
            if not tex:
                return
            sx = int(tex.blueprint_get_size_x())
            sy = int(tex.blueprint_get_size_y())
            ns = bool(tex.get_editor_property("never_stream"))
            srgb = bool(tex.get_editor_property("srgb"))
            cs = str(tex.get_editor_property("compression_settings"))
            nm = pkg.rsplit("/", 1)[-1]
            issue = []
            if ns and max(sx, sy) >= 1024:
                issue.append("NeverStream=True on >=1K")
            if ("_N" in nm or "Normal" in nm) and (srgb or "NORMALMAP" not in cs.upper()):
                issue.append(f"Normal sRGB={srgb} comp={cs}")
            if ("_ORM" in nm or "_RMA" in nm) and (srgb or "MASKS" not in cs.upper()):
                issue.append(f"ORM sRGB={srgb} comp={cs}")
            if ("_BC" in nm or "BaseColor" in nm or "Albedo" in nm) and not srgb:
                issue.append(f"BC sRGB={srgb}")
            if max(sx, sy) > 4096:
                issue.append(f"Oversize {sx}x{sy}")
            if issue:
                tex_issues.append({"pkg": pkg, "size": f"{sx}x{sy}", "issues": issue})

    for root in SCAN_ROOTS:
        for ad in ar.get_assets_by_path(root, recursive=True):
            inspect_asset_data(ad)

    for ep in EXTRA_EXACT:
        for ad in ar.get_assets_by_package_name(ep):
            inspect_asset_data(ad)

    report = {
        "static_mesh_count": len(sm_rows),
        "skeletal_mesh_count": len(sk_rows),
        "material_count": len(mat_rows),
        "texture_issue_count": len(tex_issues),
        "sample_sm_methods": sample_sm_methods,
        "static_meshes": sorted(sm_rows, key=lambda r: r["pkg"]),
        "skeletal_meshes": sorted(sk_rows, key=lambda r: r["pkg"]),
        "materials": sorted(mat_rows, key=lambda r: r["path"]),
        "texture_issues": tex_issues,
    }
    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    u.log(f"[CLOSEOUT-AUDIT-V3] SM={len(sm_rows)} SK={len(sk_rows)} Mats={len(mat_rows)} TexIssues={len(tex_issues)}")


if __name__ == "__main__":
    main()
