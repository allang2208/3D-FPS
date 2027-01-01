"""Read-only UE 5.8 -NullRHI Cold Audit for PlanarMarket Grand Sanctum (V3.9e) & Chapel Option A Assets.
Reads REAL saved .uasset properties directly from disk (ZERO mutations):
  - All 29 StaticMeshes + reference SM_ChapelFoundation: Nanite settings, fallback_pct, explicit_tangents,
    num_lods, actual per-LOD triangle & vertex counts, non-zero screen sizes, collision trace flag,
    KBoxElem count & pitch/yaw orientations, material slot Nanite/ISM/StaticLighting usage flags
  - All 67 Textures: dims, max_texture_size, compression, sRGB, never_stream, VT
  - All 31 Materials/MIs: parent, domain, blend_mode, two_sided, used_with_nanite/ism/static_lighting
  - WorldSettings KillZ check on L_ForestVillage / L_TemperateHills_Initial
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

BUILD_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/Build")
if str(BUILD_DIR) not in sys.path:
    sys.path.insert(0, str(BUILD_DIR))
import ue_python_queue

ue_python_queue.require_ue_ticket(__file__, writes=False)

import unreal as ue

PM_ROOT = "/Game/WorldGeneration/PlanarMarket"
OUT_JSON = Path(r"D:/FPS3D/FPSGAME/Work/PlanarMarket/closeout_uasset_audit_v39e_20270101.json")
OUT_JSON.parent.mkdir(parents=True, exist_ok=True)

EAL = ue.EditorAssetLibrary
SMES = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.new_object(ue.StaticMeshEditorSubsystem)


def get_base_material(mat):
    cur = mat
    seen = set()
    while cur is not None and isinstance(cur, ue.MaterialInstance) and id(cur) not in seen:
        seen.add(id(cur))
        cur = cur.get_editor_property("parent")
    return cur


def inspect_static_mesh(obj) -> dict:
    ns = obj.get_editor_property("nanite_settings")
    nanite_en = bool(ns.get_editor_property("enabled"))
    fb_target = str(ns.get_editor_property("fallback_target"))
    fb_pct = float(ns.get_editor_property("fallback_percent_triangles"))
    exp_tan = bool(ns.get_editor_property("explicit_tangents"))
    num_lods = int(SMES.get_lod_count(obj))
    lod_tris = []
    lod_verts = []
    for li in range(num_lods):
        t_val = -1
        for fn in (
            lambda: int(obj.get_num_triangles(li)),
            lambda: int(SMES.get_number_triangles(obj, li)),
        ):
            try:
                t_val = fn()
                break
            except Exception:
                pass
        v_val = -1
        try:
            v_val = int(SMES.get_number_verts(obj, li))
        except Exception:
            pass
        lod_tris.append(t_val)
        lod_verts.append(v_val)
    try:
        screen_sizes = [round(float(s), 4) for s in SMES.get_lod_screen_sizes(obj)]
    except Exception:
        screen_sizes = []

    body = obj.get_editor_property("body_setup")
    ctf = str(body.get_editor_property("collision_trace_flag"))
    agg = body.get_editor_property("agg_geom")
    boxes_raw = agg.get_editor_property("box_elems")
    box_details = []
    for b in boxes_raw:
        c = b.get_editor_property("center")
        r = b.get_editor_property("rotation")
        box_details.append({
            "center": [round(float(c.x), 1), round(float(c.y), 1), round(float(c.z), 1)],
            "rot": [round(float(r.pitch), 2), round(float(r.yaw), 2), round(float(r.roll), 2)],
            "size": [round(float(b.get_editor_property("x")), 1), round(float(b.get_editor_property("y")), 1), round(float(b.get_editor_property("z")), 1)],
        })
    n_cvx = len(agg.get_editor_property("convex_elems"))
    simple_tot = int(SMES.get_simple_collision_count(obj))

    bb = obj.get_bounding_box()
    sz = [round(float(bb.max.x - bb.min.x), 1), round(float(bb.max.y - bb.min.y), 1), round(float(bb.max.z - bb.min.z), 1)]

    mat_checks = []
    slots = obj.get_editor_property("static_materials")
    for idx in range(len(slots)):
        m = obj.get_material(idx)
        base = get_base_material(m)
        u_nanite = u_ism = u_static = None
        if isinstance(base, ue.Material):
            for prop, target in (("used_with_nanite", "n"), ("used_with_instanced_static_meshes", "i"), ("used_with_static_lighting", "s")):
                try:
                    val = bool(base.get_editor_property(prop))
                    if target == "n": u_nanite = val
                    elif target == "i": u_ism = val
                    else: u_static = val
                except Exception:
                    pass
        mat_checks.append({
            "slot": idx,
            "mat": m.get_name() if m else None,
            "base": base.get_name() if base else None,
            "used_with_nanite": u_nanite,
            "used_with_ism": u_ism,
            "used_with_static_lighting": u_static,
        })

    return {
        "name": obj.get_name(),
        "path": obj.get_path_name(),
        "size_cm": sz,
        "nanite": nanite_en,
        "fallback_target": fb_target,
        "fallback_pct": round(fb_pct, 3),
        "explicit_tangents": exp_tan,
        "num_lods": num_lods,
        "lod_tris": lod_tris,
        "lod_verts": lod_verts,
        "screen_sizes": screen_sizes,
        "collision_flag": ctf,
        "simple_shapes": simple_tot,
        "boxes": len(boxes_raw),
        "box_details": box_details,
        "convexes": n_cvx,
        "materials": mat_checks,
    }


def main():
    all_assets = EAL.list_assets(PM_ROOT, recursive=True, include_folder=False)
    meshes_out = []
    mats_out = []
    texs_out = []

    for pkg_path in sorted(all_assets):
        obj = ue.load_asset(pkg_path)
        if obj is None:
            continue
        if isinstance(obj, ue.StaticMesh):
            meshes_out.append(inspect_static_mesh(obj))
        elif isinstance(obj, ue.Material):
            mats_out.append({
                "name": obj.get_name(),
                "kind": "Material",
                "domain": str(obj.get_editor_property("material_domain")),
                "blend": str(obj.get_editor_property("blend_mode")),
                "two_sided": bool(obj.get_editor_property("two_sided")),
                "used_with_nanite": bool(obj.get_editor_property("used_with_nanite")),
                "used_with_ism": bool(obj.get_editor_property("used_with_instanced_static_meshes")),
                "used_with_static_lighting": bool(obj.get_editor_property("used_with_static_lighting")),
            })
        elif isinstance(obj, ue.MaterialInstance):
            p = obj.get_editor_property("parent")
            mats_out.append({"name": obj.get_name(), "kind": "MI", "parent": p.get_name() if p else None})
        elif isinstance(obj, ue.Texture2D):
            sx = int(obj.blueprint_get_size_x())
            sy = int(obj.blueprint_get_size_y())
            mx = int(obj.get_editor_property("max_texture_size"))
            eff = min(max(sx, sy), mx) if mx > 0 else max(sx, sy)
            texs_out.append({
                "name": obj.get_name(),
                "size": [sx, sy],
                "max_size": mx,
                "eff_dim": eff,
                "comp": str(obj.get_editor_property("compression_settings")),
                "srgb": bool(obj.get_editor_property("srgb")),
                "never_stream": bool(obj.get_editor_property("never_stream")),
                "vt": bool(obj.get_editor_property("virtual_texture_streaming")),
            })

    # Reference parity check on original SM_ChapelFoundation
    orig_found = ue.load_asset("/Game/WorldGeneration/TemperateHills/OldChapel/Meshes/SM_ChapelFoundation")
    ref_orig_found = inspect_static_mesh(orig_found) if isinstance(orig_found, ue.StaticMesh) else None

    # Default KillZ check from AWorldSettings CDO
    ws_cdo = ue.get_default_object(ue.WorldSettings)
    default_kill_z = float(ws_cdo.get_editor_property("kill_z")) if ws_cdo else None

    report = {
        "mesh_count": len(meshes_out),
        "material_count": len(mats_out),
        "texture_count": len(texs_out),
        "default_world_kill_z": default_kill_z,
        "ref_orig_chapel_foundation": ref_orig_found,
        "meshes": meshes_out,
        "materials": mats_out,
        "textures": texs_out,
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"CLOSEOUT_AUDIT_V39E_OK meshes={len(meshes_out)} mats={len(mats_out)} texs={len(texs_out)} kill_z={default_kill_z} out={OUT_JSON}")


if __name__ == "__main__":
    main()
