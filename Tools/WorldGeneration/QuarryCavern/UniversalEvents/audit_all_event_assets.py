import os, json
from pathlib import Path
import unreal as u

lib = u.EditorAssetLibrary
reg = u.AssetRegistryHelpers.get_asset_registry()
assets = lib.list_assets("/Game/Dungeons/UniversalEvents", recursive=True, include_folder=False)
print(f"[AUDIT] Total assets under /Game/Dungeons/UniversalEvents: {len(assets)}")

meshes, mats, texs, others = [], [], [], []
issues = []

for pkg in sorted(assets):
    obj = lib.load_asset(pkg)
    if obj is None:
        issues.append(f"MISSING_LOAD: {pkg}")
        continue
    cls = obj.get_class().get_name()
    if cls == "StaticMesh":
        ns = obj.get_editor_property("nanite_settings")
        nanite_on = bool(ns.enabled)
        fb_pct = float(ns.fallback_percent_triangles)
        tris = int(obj.get_num_triangles(0))
        bs = obj.get_editor_property("body_setup")
        ctf = str(bs.get_editor_property("collision_trace_flag")) if bs else "None"
        slots = []
        for i in range(len(obj.static_materials)):
            m = obj.get_material(i)
            mname = m.get_name() if m else "None"
            base = m.get_base_material() if m else None
            b_nanite = bool(base.get_editor_property("used_with_nanite")) if base else False
            b_2sided = bool(base.get_editor_property("two_sided")) if base else False
            b_blend = str(base.get_editor_property("blend_mode")) if base else "None"
            slots.append({"slot": i, "mat": mname, "nanite_flag": b_nanite, "two_sided": b_2sided, "blend": b_blend})
            if nanite_on and not b_nanite and "TRANSLUCENT" not in b_blend and "ADDITIVE" not in b_blend:
                issues.append(f"NANITE_MAT_FLAG_OFF: {obj.get_name()} slot {i} ({mname})")
        meshes.append({"name": obj.get_name(), "pkg": pkg, "nanite": nanite_on, "fb_pct": round(fb_pct, 3), "lod0_tris": tris, "collision": ctf, "slots": slots})
        if not nanite_on and "Pillar" not in obj.get_name():
            issues.append(f"NANITE_DISABLED: {obj.get_name()} ({tris} tris)")
    elif cls in ("Material", "MaterialInstanceConstant"):
        base = obj.get_base_material() if cls == "MaterialInstanceConstant" else obj
        mats.append({
            "name": obj.get_name(), "cls": cls,
            "nanite": bool(base.get_editor_property("used_with_nanite")) if base else False,
            "two_sided": bool(base.get_editor_property("two_sided")) if base else False,
            "blend": str(base.get_editor_property("blend_mode")) if base else "None",
        })
    elif cls == "Texture2D":
        sx = int(obj.blueprint_get_size_x())
        sy = int(obj.blueprint_get_size_y())
        ms = int(obj.get_editor_property("max_texture_size"))
        ns_flag = bool(obj.get_editor_property("never_stream"))
        comp = str(obj.get_editor_property("compression_settings"))
        srgb = bool(obj.get_editor_property("srgb"))
        texs.append({"name": obj.get_name(), "size": f"{sx}x{sy}", "max_size": ms, "never_stream": ns_flag, "comp": comp, "srgb": srgb})
        if ns_flag:
            issues.append(f"NEVER_STREAM_TRUE: {obj.get_name()} ({sx}x{sy})")
        if max(sx, sy) > 2048 and (ms == 0 or ms > 2048):
            issues.append(f"OVER_2K_TEX: {obj.get_name()} ({sx}x{sy}, max={ms})")
    else:
        others.append({"name": obj.get_name(), "cls": cls})

report = {"meshes": meshes, "materials": mats, "textures": texs, "others": others, "issues": issues}
out = Path(r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\audit_universal_events_assets.json")
out.write_text(json.dumps(report, indent=2), encoding="utf-8")
print("[AUDIT-SUMMARY] meshes=", len(meshes), "mats=", len(mats), "texs=", len(texs), "others=", len(others), "issues=", len(issues))
for m in meshes:
    print(f"  SM {m['name']:36s} nanite={str(m['nanite']):5s} fb={m['fb_pct']:.2f} tris={m['lod0_tris']:7d} coll={m['collision']} slots={[(s['mat'], s['nanite_flag'], s['two_sided']) for s in m['slots']]}")
for t in texs:
    print(f"  TX {t['name']:34s} {t['size']:9s} max={t['max_size']:4d} ns={str(t['never_stream']):5s} srgb={str(t['srgb']):5s} {t['comp']}")
for iss in issues:
    print("  ISSUE:", iss)
