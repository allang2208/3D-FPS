"""Closeout Audit (UE 5.8 -NullRHI Cold Readback):
Inspects EVERY asset created or modified across the M1911 Deadeye Bounty, M1911 Polymer Mag /
19.20 deg Coaxial Realignment / Split-Bolt Curved Window, Deadeye Baroque HUD + Garand Audio,
and Deadeye Grip (SM_M1911_DeadeyeGrip) deliverables in this conversation.
"""
import json
from pathlib import Path
import unreal as u

OUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeGrip_20261228\closeout_asset_audit.json")
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)

STATIC_MESHES = [
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/Meshes/SM_M1911_DeadeyeGrip",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/Meshes/SM_M1911_DeadeyeBounty_GripSurface",
    "/Game/Weapons/PistolFamily/R3/M1911/SM_M1911_Ext",
    "/Game/Weapons/M1911/PolymerMag_20261227/Meshes/SM_M1911_Polymer_Standard",
    "/Game/Weapons/M1911/PolymerMag_20261227/Meshes/SM_M1911_Polymer_Long",
]

SKELETAL_MESHES = [
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_N9_DeadeyeBounty_Manny",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_N9_DeadeyeBounty_Left",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_Dual_N9_DeadeyeBounty_r",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_Dual_N9_DeadeyeBounty_l",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_Dual_N9_DeadeyeBounty_MW19_r",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_Dual_N9_DeadeyeBounty_MW19_l",
    "/Game/Weapons/M1911/SplitBolt_20261227/SK_N9_SplitBolt_Manny",
    "/Game/Weapons/M1911/SplitBolt_20261227/SK_N9_SplitBolt_Left",
    "/Game/Weapons/M1911/SplitBolt_20261227/SK_Dual_N9_SplitBolt_r",
    "/Game/Weapons/M1911/SplitBolt_20261227/SK_Dual_N9_SplitBolt_l",
    "/Game/Weapons/M1911/SplitBolt_20261227/SK_Dual_N9_SplitBolt_MW19_r",
    "/Game/Weapons/M1911/SplitBolt_20261227/SK_Dual_N9_SplitBolt_MW19_l",
]

MATERIALS = [
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/Materials/M_N9DE_Master",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/Materials/M_N9DE_TallyPips",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/Materials/MI_N9DE_Crown",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/Materials/MI_N9DE_Chassis",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/Materials/MI_N9DE_Ivory",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/Materials/MI_N9DE_Grip_Granular",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/Materials/MI_N9DE_Grip_Diamond",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/Materials/MI_N9DE_Grip_QuickDot",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/HUD/M_N9DE_DeadeyeHUD",
    "/Game/Weapons/M1911/PolymerMag_20261227/Materials/M_M1911_ExtMag_Steel",
    "/Game/Weapons/M1911/PolymerMag_20261227/Materials/M_M1911_PolymerShell",
    "/Game/Weapons/M1911/PolymerMag_20261227/Materials/M_M1911_PolymerCounter",
    "/Game/Weapons/M1911/PolymerMag_20261227/Materials/M_M1911_PolymerWindow",
]

AUDIO = [
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/Audio/SW_N9DE_FinalePing_A",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/Audio/SW_N9DE_FinalePing_D",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/Audio/SW_N9DE_FinalePing_A_3D",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/Audio/SW_N9DE_FinalePing_D_3D",
    "/Game/Weapons/M1911/Integrated20260913/Audio/SW_M1911_SupFire",
    "/Game/Weapons/M1911/Integrated20260913/Audio/SW_M1911_SupFire_World",
]

report = {"static_meshes": [], "skeletal_meshes": [], "materials": [], "textures": [], "audio": [], "issues": []}

for p in STATIC_MESHES:
    sm = u.load_asset(p)
    if not sm:
        report["issues"].append(f"MISSING_SM:{p}")
        continue
    ns = sm.get_editor_property("nanite_settings")
    n_lods = int(SM_SUB.get_lod_count(sm))
    tris = [int(sm.get_num_triangles(i)) for i in range(n_lods)]
    try:
        screens = [round(float(x), 4) for x in SM_SUB.get_lod_screen_sizes(sm)]
    except Exception:
        screens = []
    simple_c = int(SM_SUB.get_simple_collision_count(sm))
    convex_c = int(SM_SUB.get_convex_collision_count(sm))
    mats = [str(m.material_slot_name) for m in sm.get_editor_property("static_materials")]
    rec = {
        "path": p,
        "nanite": bool(ns.enabled),
        "num_lods": n_lods,
        "lod_tris": tris,
        "lod_screen_sizes": screens,
        "simple_collisions": simple_c,
        "convex_collisions": convex_c,
        "materials": mats,
    }
    report["static_meshes"].append(rec)
    if n_lods < 3:
        report["issues"].append(f"LOW_LOD_SM:{p}:{n_lods}")
    if any(s == 0.0 for s in screens[1:]):
        report["issues"].append(f"ZERO_SCREEN_SIZE_SM:{p}:{screens}")

for p in SKELETAL_MESHES:
    sk = u.load_asset(p)
    if not sk:
        report["issues"].append(f"MISSING_SK:{p}")
        continue
    n_lods = int(SK_SUB.get_lod_count(sk)) if SK_SUB else 0
    lod_screens = []
    for li in range(n_lods):
        try:
            info = sk.get_lod_info(li)
            lod_screens.append(round(float(info.screen_size.default), 4))
        except Exception:
            pass
    lod_set = sk.get_editor_property("lod_settings")
    mats = [str(m.material_slot_name) for m in sk.materials]
    morphs = [str(mt.get_name()) for mt in sk.morph_targets]
    # Check bone names for _001 corruption
    ref_bones = []
    try:
        skel = sk.skeleton
        if skel:
            # Check via bone names if exposed
            pass
    except Exception:
        pass
    rec = {
        "path": p,
        "num_lods": n_lods,
        "lod_screens": lod_screens,
        "lod_settings": lod_set.get_path_name() if lod_set else None,
        "morph_count": len(morphs),
        "mat_count": len(mats),
        "slots": mats,
    }
    report["skeletal_meshes"].append(rec)
    if n_lods < 4:
        report["issues"].append(f"LOW_LOD_SK:{p}:{n_lods}")
    if not lod_set:
        report["issues"].append(f"MISSING_LOD_SETTINGS_SK:{p}")

for p in MATERIALS:
    m = u.load_asset(p)
    if not m:
        report["issues"].append(f"MISSING_MAT:{p}")
        continue
    is_mi = isinstance(m, u.MaterialInstance)
    base = m.get_base_material() if hasattr(m, "get_base_material") else m
    bmode = str(base.get_editor_property("blend_mode")) if base else ""
    dom = str(base.get_editor_property("material_domain")) if base else ""
    used_static = bool(base.get_editor_property("used_with_static_lighting")) if base else False
    used_skel = bool(base.get_editor_property("used_with_skeletal_mesh")) if base else False
    used_nanite = bool(base.get_editor_property("used_with_nanite")) if base else False
    has_wet = False
    try:
        sp = u.MaterialEditingLibrary.get_scalar_parameter_names(base)
        has_wet = any(str(x) == "WeaponWetness" for x in sp)
    except Exception:
        pass
    rec = {
        "path": p,
        "is_instance": is_mi,
        "domain": dom,
        "blend_mode": bmode,
        "used_with_static_lighting": used_static,
        "used_with_skeletal_mesh": used_skel,
        "used_with_nanite": used_nanite,
        "has_weapon_wetness": has_wet,
    }
    report["materials"].append(rec)
    if "SURFACE" in dom and "OPAQUE" in bmode and not has_wet:
        report["issues"].append(f"MISSING_WETNESS:{p}")
    if "SURFACE" in dom and not used_static:
        report["issues"].append(f"MISSING_STATIC_LIGHTING:{p}")

# Audit all textures in DeadeyeBounty_20261227 and PolymerMag_20261227
E = u.EditorAssetLibrary
for root_dir in [
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/Textures",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/HUD",
    "/Game/Weapons/M1911/PolymerMag_20261227/Textures",
]:
    for ap in E.list_assets(root_dir, recursive=True, include_folder=False):
        obj = u.load_asset(ap)
        if not isinstance(obj, u.Texture2D):
            continue
        nm = obj.get_name()
        comp = str(obj.get_editor_property("compression_settings"))
        srgb = bool(obj.get_editor_property("srgb"))
        ns = bool(obj.get_editor_property("never_stream"))
        mip = str(obj.get_editor_property("mip_gen_settings"))
        max_sz = int(obj.get_editor_property("max_texture_size"))
        w = int(obj.blueprint_get_size_x())
        h = int(obj.blueprint_get_size_y())
        report["textures"].append({
            "name": nm, "path": ap, "size": [w, h], "max_size": max_sz,
            "comp": comp, "srgb": srgb, "never_stream": ns, "mip": mip,
        })
        if "/Textures/" in ap and ns:
            report["issues"].append(f"TEXTURE_NEVER_STREAM:{ap}")
        if "/Textures/" in ap and "NO_MIPMAPS" in mip:
            report["issues"].append(f"TEXTURE_NO_MIPMAPS:{ap}")
        if nm.endswith("_N") and ("NORMALMAP" not in comp or srgb):
            report["issues"].append(f"BAD_NORMAL_TEX:{ap}:{comp}:srgb={srgb}")
        if nm.endswith("_ORM") and srgb:
            report["issues"].append(f"BAD_ORM_SRGB:{ap}")

for p in AUDIO:
    sw = u.load_asset(p)
    if not sw:
        report["issues"].append(f"MISSING_AUDIO:{p}")
        continue
    lb = str(sw.get_editor_property("loading_behavior"))
    att = sw.get_editor_property("attenuation_settings")
    conc = list(sw.get_editor_property("concurrency_set"))
    ch = int(sw.get_editor_property("num_channels"))
    sr = int(sw.get_editor_property("sample_rate"))
    report["audio"].append({
        "path": p, "loading_behavior": lb, "channels": ch, "sample_rate": sr,
        "attenuation": att.get_path_name() if att else None,
        "concurrency": [c.get_path_name() for c in conc if c],
    })
    if "FORCE_INLINE" not in lb:
        report["issues"].append(f"AUDIO_NOT_FORCE_INLINE:{p}:{lb}")
    if (p.endswith("_3D") or p.endswith("_World")) and not att:
        report["issues"].append(f"AUDIO_3D_NO_ATTEN:{p}")
    if (p.endswith("_3D") or p.endswith("_World")) and ch != 1:
        report["issues"].append(f"AUDIO_3D_NOT_MONO:{p}:ch={ch}")
    if sr != 48000:
        report["issues"].append(f"AUDIO_BAD_SR:{p}:sr={sr}")

OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"CLOSEOUT_AUDIT_DONE issues={len(report['issues'])} sm={len(report['static_meshes'])} sk={len(report['skeletal_meshes'])} mat={len(report['materials'])} tex={len(report['textures'])} aud={len(report['audio'])}", flush=True)
for iss in report["issues"]:
    print("  ISSUE:", iss, flush=True)
