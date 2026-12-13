"""Fresh-process UE 5.8 readback & contract verification for TownEnergy AmberR4 closeout."""
from pathlib import Path
import json
import unreal as u

ROOT = "/Game/WorldGeneration/HillsNightRaid/TownEnergy/AmberR4"
MESHES = ["SM_TE_Plinth", "SM_TE_Crystal", "SM_TE_Harness", "SM_TE_Veins", "SM_TE_Link", "SM_TE_Dust"]
MATERIALS = ["M_TE_Rock", "M_TE_Receiver", "M_TE_Bronze", "M_TE_Iron", "M_TE_Moss", "M_TE_Crystal", "M_TE_Dark", "M_TE_Veins", "M_TE_Dust"]
TEXTURES = ["T_TE_Masonry", "T_TE_Forged", "T_TE_Caustic", "T_TE_Silk"]

lib = u.EditorAssetLibrary
sm = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.StaticMeshEditorSubsystem()
project = Path(__file__).resolve().parents[3]
out_dir = (project / "Content").resolve().parent / "ArtProduction/TownEnergy/Closeout20261213"
out_dir.mkdir(parents=True, exist_ok=True)


def main():
    report = {"meshes": {}, "materials": {}, "textures": {}, "problems": []}
    mat_nanite = {}

    for name in MATERIALS:
        path = f"{ROOT}/{name}"
        m = lib.load_asset(path)
        if not m:
            report["problems"].append(f"missing_material:{path}")
            continue
        used_nanite = bool(m.get_editor_property("used_with_nanite"))
        mat_nanite[name] = used_nanite
        report["materials"][name] = {
            "blend_mode": str(m.get_editor_property("blend_mode")),
            "shading_model": str(m.get_editor_property("shading_model")),
            "used_with_nanite": used_nanite,
            "used_with_ism": bool(m.get_editor_property("used_with_instanced_static_meshes")),
        }

    for name in MESHES:
        path = f"{ROOT}/{name}"
        mesh = lib.load_asset(path)
        if not mesh:
            report["problems"].append(f"missing_mesh:{path}")
            continue
        ns = mesh.get_editor_property("nanite_settings")
        nanite_on = bool(ns.get_editor_property("enabled"))
        lods = int(sm.get_lod_count(mesh))
        screen_sizes = list(sm.get_lod_screen_sizes(mesh))
        lod_rows = []
        for i in range(lods):
            tris = int(mesh.get_num_triangles(i))
            verts = int(sm.get_number_verts(mesh, i))
            ss = round(float(screen_sizes[i]), 4) if i < len(screen_sizes) else -1.0
            lod_rows.append({"lod": i, "tris": tris, "verts": verts, "screen_size": ss})
        for i in range(1, len(lod_rows)):
            if lod_rows[i]["tris"] > lod_rows[i - 1]["tris"]:
                report["problems"].append(
                    f"lod_inversion:{name}:LOD{i-1}={lod_rows[i-1]['tris']}<LOD{i}={lod_rows[i]['tris']}"
                )
        slots = []
        for s in mesh.static_materials:
            mi = s.material_interface
            mname = mi.get_name() if mi else ""
            slots.append({"slot": str(s.material_slot_name), "mat": mname})
            if nanite_on and mname and not mat_nanite.get(mname, False):
                report["problems"].append(f"nanite_material_missing_usage:{name}:{mname}")
        body = mesh.get_editor_property("body_setup")
        agg = body.get_editor_property("agg_geom") if body else None
        boxes = len(agg.get_editor_property("box_elems")) if agg else 0
        has_gpu_nanite = None
        if nanite_on and hasattr(u, "PlazaInstanceTools") and hasattr(u.PlazaInstanceTools, "has_valid_nanite_data"):
            has_gpu_nanite = bool(u.PlazaInstanceTools.has_valid_nanite_data(mesh))
            if not has_gpu_nanite:
                report["problems"].append(f"nanite_no_gpu_data:{name}")
        report["meshes"][name] = {
            "nanite_enabled": nanite_on,
            "explicit_tangents": bool(ns.get_editor_property("explicit_tangents")),
            "fallback_target": str(ns.get_editor_property("fallback_target")),
            "fallback_percent_triangles": float(ns.get_editor_property("fallback_percent_triangles")),
            "has_gpu_nanite": has_gpu_nanite,
            "num_lods": lods,
            "lods": lod_rows,
            "boxes": boxes,
            "ctf": str(body.get_editor_property("collision_trace_flag")) if body else "",
            "slots": slots,
            "tangent_basis": str(lib.get_metadata_tag(mesh, "TangentBasis")),
        }

    for name in TEXTURES:
        path = f"{ROOT}/{name}"
        t = lib.load_asset(path)
        if not t:
            report["problems"].append(f"missing_texture:{path}")
            continue
        report["textures"][name] = {
            "size": [int(t.blueprint_get_size_x()), int(t.blueprint_get_size_y())],
            "srgb": bool(t.get_editor_property("srgb")),
            "never_stream": bool(t.get_editor_property("never_stream")),
            "compression": str(t.get_editor_property("compression_settings")),
        }

    cdo = u.get_default_object(u.ChapelShrine)
    report["cdo"] = {
        "replicates": bool(cdo.get_editor_property("replicates")),
        "always_relevant": bool(cdo.get_editor_property("always_relevant")),
    }
    if not report["cdo"]["replicates"] or not report["cdo"]["always_relevant"]:
        report["problems"].append("chapel_shrine_cdo_replication_mismatch")

    out_path = out_dir / "readback_final.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"TE_CLOSEOUT_READBACK_DONE problems={len(report['problems'])} path={out_path}")
    if report["problems"]:
        for p in report["problems"]:
            u.log_error("TE_CLOSEOUT_PROBLEM " + p)


if __name__ == "__main__":
    main()
