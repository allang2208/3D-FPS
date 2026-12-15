"""Step 11: Read-only UE 5.8 -NullRHI closeout audit for all M16AstralOrrery_20261215 assets
(SkeletalMesh, StaticMeshes, Materials, Textures, Audio, AnimSequence) -> JSON receipt.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

ROOT = "/Game/Weapons/M16A2/AstralOrrery_20261215"
OUT = Path(r"F:\FPSGAMEData\ArtProduction\M16AstralOrrery_20261215\closeout_asset_audit_receipt.json")

E = u.EditorAssetLibrary
SMSub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

assets = sorted(E.list_assets(ROOT, recursive=True, include_folder=False))
report = {
    "root": ROOT,
    "total_assets": len(assets),
    "skeletal_meshes": [],
    "static_meshes": [],
    "textures": [],
    "materials": [],
    "sounds": [],
    "animations": [],
    "other": [],
    "problems": [],
}

for pkg in assets:
    obj = u.load_asset(pkg)
    if obj is None:
        report["problems"].append(f"FAILED_LOAD: {pkg}")
        continue
    cls = obj.get_class().get_name()
    if isinstance(obj, u.SkeletalMesh):
        lods = int(obj.get_num_lods()) if hasattr(obj, "get_num_lods") else -1
        # Check LOD screen sizes & tri counts via SkeletalMeshEditorSubsystem if available
        lod_info = []
        sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
        if sk_sub and hasattr(sk_sub, "get_lod_count"):
            lods = int(sk_sub.get_lod_count(obj))
        lod_settings = obj.get_editor_property("lod_settings")
        mats = [str(m.material_slot_name) for m in obj.materials]
        entry = {
            "path": obj.get_path_name(),
            "lods": lods,
            "lod_settings": lod_settings.get_path_name() if lod_settings else None,
            "material_slots": len(mats),
            "slot_names": mats,
        }
        report["skeletal_meshes"].append(entry)
        if lods < 4:
            report["problems"].append(f"SK_LOW_LOD: {pkg} lods={lods}")
    elif isinstance(obj, u.StaticMesh):
        ns = obj.get_editor_property("nanite_settings")
        nanite_on = bool(ns.get_editor_property("enabled")) if ns else False
        lod_count = int(SMSub.get_lod_count(obj))
        lod_tris = [int(obj.get_num_triangles(i)) for i in range(lod_count)]
        # Read simple/convex collision count from body_setup
        bs = obj.get_editor_property("body_setup")
        simple_cnt = 0
        trace_flag = None
        if bs:
            trace_flag = str(bs.get_editor_property("collision_trace_flag"))
            agg = bs.get_editor_property("agg_geom")
            if agg:
                for fld in ("sphere_elems", "box_elems", "sphyl_elems", "convex_elems"):
                    try:
                        simple_cnt += len(agg.get_editor_property(fld))
                    except Exception:
                        pass
        bounds = obj.get_bounds()
        mats = []
        for slot in obj.static_materials:
            mi = slot.material_interface
            mats.append(mi.get_path_name() if mi else None)
        entry = {
            "path": obj.get_path_name(),
            "nanite": nanite_on,
            "lods": lod_count,
            "lod_tris": lod_tris,
            "simple_collision": simple_cnt,
            "trace_flag": trace_flag,
            "extent_cm": [round(float(bounds.box_extent.x), 2), round(float(bounds.box_extent.y), 2), round(float(bounds.box_extent.z), 2)],
            "materials": mats,
        }
        report["static_meshes"].append(entry)
    elif isinstance(obj, u.Texture2D):
        w = int(obj.blueprint_get_size_x())
        h = int(obj.blueprint_get_size_y())
        never_stream = bool(obj.get_editor_property("never_stream"))
        srgb = bool(obj.get_editor_property("srgb"))
        comp = str(obj.get_editor_property("compression_settings"))
        entry = {
            "path": obj.get_path_name(),
            "size": f"{w}x{h}",
            "never_stream": never_stream,
            "srgb": srgb,
            "compression": comp,
        }
        report["textures"].append(entry)
        if never_stream:
            report["problems"].append(f"TEX_NEVER_STREAM: {pkg}")
    elif isinstance(obj, u.MaterialInterface):
        is_master = isinstance(obj, u.Material)
        blend = str(obj.get_blend_mode()) if hasattr(obj, "get_blend_mode") else None
        two_sided = bool(obj.get_editor_property("two_sided")) if is_master else None
        used_nanite = bool(obj.get_editor_property("used_with_nanite")) if is_master and hasattr(obj, "get_editor_property") else None
        report["materials"].append({
            "path": obj.get_path_name(),
            "class": cls,
            "blend": blend,
            "two_sided": two_sided,
            "used_with_nanite": used_nanite,
        })
    elif isinstance(obj, u.SoundWave):
        dur = round(float(obj.get_editor_property("duration")), 3)
        att = obj.get_editor_property("attenuation_settings")
        report["sounds"].append({
            "path": obj.get_path_name(),
            "duration_s": dur,
            "attenuation": att.get_path_name() if att else None,
        })
    elif isinstance(obj, u.AnimSequence):
        dur = round(float(obj.get_play_length()), 4)
        report["animations"].append({
            "path": obj.get_path_name(),
            "duration_s": dur,
        })
    else:
        report["other"].append({"path": obj.get_path_name(), "class": cls})

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("CLOSEOUT_ASSET_AUDIT_DONE: " + json.dumps({
    "total": report["total_assets"],
    "sk": len(report["skeletal_meshes"]),
    "sm": len(report["static_meshes"]),
    "tex": len(report["textures"]),
    "mat": len(report["materials"]),
    "snd": len(report["sounds"]),
    "anim": len(report["animations"]),
    "problems": report["problems"],
}, ensure_ascii=False))
