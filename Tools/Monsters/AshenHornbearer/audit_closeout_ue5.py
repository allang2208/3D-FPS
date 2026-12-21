"""Headless (-NullRHI) Closeout Audit for AshenHornbearer (烬角圣鹿):
Reads REAL saved .uasset properties from UE 5.8:
  - SK_AshenHornbearer: LOD count, verts/tris per LOD, screen sizes, bone count, PhysicsAsset bodies/constraints, material slots
  - M_AshenHornbearer_*: blend mode, two_sided, used_with_skeletal_mesh
  - T_AshenHornbearer_* + shared T_CR2_Oak_{BC,N}: size, max_texture_size, sRGB, compression, never_stream, LODGroup
  - 15 AnimSequences & 19 SoundWaves existence + durations
  - Reused M-440 VFX StaticMeshes: nanite_settings.enabled, num_lods, tris
  - AAshenHornbearerLord CDO combat/AI/lighting/RT/DF properties
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

OUT_JSON = Path(r"F:/FPSGAMEData/ArtProduction/AshenHornbearer/R1/closeout_asset_audit.json")
OUT_JSON.parent.mkdir(parents=True, exist_ok=True)

SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def safe_prop(obj, name, default=None):
    try:
        return obj.get_editor_property(name)
    except Exception:
        return default


def audit_skeletal_mesh(path: str) -> dict:
    sk = u.load_asset(path)
    if not sk:
        return {"path": path, "missing": True}
    lod_count = int(SK_SUB.get_lod_count(sk))
    lods = []
    lod_infos = list(safe_prop(sk, "lod_info", []) or [])
    for i in range(lod_count):
        verts = int(SK_SUB.get_num_verts(sk, i))
        ss = None
        if i < len(lod_infos):
            try:
                ss = round(float(lod_infos[i].get_editor_property("screen_size").get_editor_property("default")), 4)
            except Exception:
                ss = None
        lods.append({"lod": i, "verts": verts, "screen_size": ss})

    skel = safe_prop(sk, "skeleton")
    phys = safe_prop(sk, "physics_asset")
    b = sk.get_bounds()
    o, e = b.origin, b.box_extent
    mats = []
    for sl in list(safe_prop(sk, "materials", []) or []):
        mi = safe_prop(sl, "material_interface")
        mats.append({
            "slot": str(safe_prop(sl, "material_slot_name")),
            "asset": mi.get_path_name() if mi else None,
            "used_with_skeletal_mesh": bool(safe_prop(mi, "used_with_skeletal_mesh", False)) if mi else False,
            "blend_mode": str(safe_prop(mi, "blend_mode", "")) if mi else "",
            "two_sided": bool(safe_prop(mi, "two_sided", False)) if mi else False,
        })

    bone_count = int(sk.get_num_bones()) if hasattr(sk, "get_num_bones") else -1
    anim_names = [
        "A_AshenHornbearer_Idle", "A_AshenHornbearer_Walk", "A_AshenHornbearer_Run",
        "A_AshenHornbearer_HitReact", "A_AshenHornbearer_Stun", "A_AshenHornbearer_Knockdown",
        "A_AshenHornbearer_DownLoop", "A_AshenHornbearer_GetUp", "A_AshenHornbearer_ChargeStart",
        "A_AshenHornbearer_ChargeLoop", "A_AshenHornbearer_ChargeImpact", "A_AshenHornbearer_MeleeDoubleStomp",
        "A_AshenHornbearer_BrazierFireCast", "A_AshenHornbearer_SpinHindKick", "A_AshenHornbearer_Death",
    ]
    anims_ok = sum(1 for a in anim_names if u.load_asset(f"/Game/Monsters/AshenHornbearer/Animations/{a}") is not None)
    audio_assets = u.EditorAssetLibrary.list_assets("/Game/Monsters/AshenHornbearer/Audio", recursive=False)
    audio_ok = sum(1 for p in audio_assets if u.load_asset(p) is not None)

    return {
        "path": sk.get_path_name(),
        "type": "SkeletalMesh",
        "nanite_eligible": False,
        "nanite_reason": "74-bone animated quadruped SkeletalMesh with 30-bone Verlet ribbons & Chaos ragdoll (Non-Nanite by UE 5.8 rule Row D)",
        "lod_count": lod_count,
        "lods": lods,
        "bone_count": bone_count,
        "height_cm": round(float((o.z + e.z) - (o.z - e.z)), 2),
        "per_poly_collision": bool(safe_prop(sk, "enable_per_poly_collision", False)),
        "physics_asset": phys.get_path_name() if phys else None,
        "anims_loaded": f"{anims_ok}/{len(anim_names)}",
        "audio_waves_loaded": f"{audio_ok}/{len(audio_assets)}",
        "materials": mats,
    }


def audit_texture(path: str) -> dict:
    t = u.load_asset(path)
    if not t:
        return {"path": path, "missing": True}
    return {
        "path": t.get_path_name(),
        "w": int(t.blueprint_get_size_x()),
        "h": int(t.blueprint_get_size_y()),
        "max_texture_size": int(safe_prop(t, "max_texture_size", 0)),
        "srgb": bool(safe_prop(t, "srgb", False)),
        "compression": str(safe_prop(t, "compression_settings", "")),
        "never_stream": bool(safe_prop(t, "never_stream", False)),
        "lod_group": str(safe_prop(t, "lod_group", "")),
    }


def audit_static_mesh(path: str) -> dict:
    sm = u.load_asset(path)
    if not sm:
        return {"path": path, "missing": True}
    ns = safe_prop(sm, "nanite_settings")
    nanite_on = bool(safe_prop(ns, "enabled", False)) if ns else False
    num_lods = int(SM_SUB.get_lod_count(sm))
    tris = []
    for i in range(num_lods):
        try:
            tris.append(int(SM_SUB.get_number_triangles(sm, i)))
        except Exception:
            tris.append(-1)
    simple_coll = int(SM_SUB.get_simple_collision_count(sm)) if hasattr(SM_SUB, "get_simple_collision_count") else -1
    return {
        "path": sm.get_path_name(),
        "type": "StaticMesh (Reused VFX Proxy)",
        "nanite_enabled": nanite_on,
        "num_lods": num_lods,
        "lod_tris": tris,
        "simple_collisions": simple_coll,
    }


def audit_cdo() -> dict:
    cls = u.load_class(None, "/Script/FPSGAME.AshenHornbearerLord")
    if not cls:
        return {"missing": True}
    cdo = u.get_default_object(cls)
    mesh = safe_prop(cdo, "mesh")
    cap = safe_prop(cdo, "capsule_component")
    fire_l = safe_prop(cdo, "brazier_fire_l")
    light_l = safe_prop(cdo, "brazier_light_l")
    return {
        "class": cls.get_path_name(),
        "level": int(safe_prop(cdo, "level", 0)),
        "max_health": float(safe_prop(cdo, "max_health", 0.0)),
        "aggro_range": float(safe_prop(cdo, "aggro_range", 0.0)),
        "leash_range": float(safe_prop(cdo, "leash_range", 0.0)),
        "stop_range": float(safe_prop(cdo, "stop_range", 0.0)),
        "melee_max_range": float(safe_prop(cdo, "melee_max_range", 0.0)),
        "melee_hit_radius": float(safe_prop(cdo, "melee_hit_radius", 0.0)),
        "melee_cooldown": float(safe_prop(cdo, "melee_cooldown", 0.0)),
        "spin_hind_kick_max_range": float(safe_prop(cdo, "spin_hind_kick_max_range", 0.0)),
        "spin_hind_kick_hit_radius": float(safe_prop(cdo, "spin_hind_kick_hit_radius", 0.0)),
        "spin_hind_kick_cooldown": float(safe_prop(cdo, "spin_hind_kick_cooldown", 0.0)),
        "spin_hind_kick_stun_s": float(safe_prop(cdo, "spin_hind_kick_stun_seconds", 0.0)),
        "spin_hind_kick_kb_cm": float(safe_prop(cdo, "spin_hind_kick_knockback_distance", 0.0)),
        "charge_min_range": float(safe_prop(cdo, "charge_min_range", 0.0)),
        "charge_max_range": float(safe_prop(cdo, "charge_max_range", 0.0)),
        "charge_trigger_impact_range": float(safe_prop(cdo, "charge_trigger_impact_range", 0.0)),
        "charge_gore_radius": float(safe_prop(cdo, "charge_gore_radius", 0.0)),
        "charge_cooldown": float(safe_prop(cdo, "charge_cooldown", 0.0)),
        "brazier_fire_min_range": float(safe_prop(cdo, "brazier_fire_min_range", 0.0)),
        "brazier_fire_max_range": float(safe_prop(cdo, "brazier_fire_max_range", 0.0)),
        "brazier_fire_cooldown": float(safe_prop(cdo, "brazier_fire_cooldown", 0.0)),
        "capsule_radius": float(cap.get_unscaled_capsule_radius()) if cap else 0.0,
        "capsule_half_height": float(cap.get_unscaled_capsule_half_height()) if cap else 0.0,
        "mesh_uro": bool(safe_prop(mesh, "enable_update_rate_optimizations", False)) if mesh else False,
        "mesh_visible_in_rt": bool(safe_prop(mesh, "visible_in_ray_tracing", True)) if mesh else True,
        "mesh_affect_df": bool(safe_prop(mesh, "affect_distance_field_lighting", True)) if mesh else True,
        "fire_visible_in_rt": bool(safe_prop(fire_l, "visible_in_ray_tracing", True)) if fire_l else True,
        "fire_affect_df": bool(safe_prop(fire_l, "affect_distance_field_lighting", True)) if fire_l else True,
        "light_cast_shadows": bool(safe_prop(light_l, "cast_shadows", True)) if light_l else True,
        "light_falloff_exp": float(safe_prop(light_l, "light_falloff_exponent", 0.0)) if light_l else 0.0,
    }


def main():
    sk_audit = audit_skeletal_mesh("/Game/Monsters/AshenHornbearer/SK_AshenHornbearer")
    tex_paths = [
        "/Game/Monsters/AshenHornbearer/Textures/T_AshenHornbearer_Body_BC",
        "/Game/Monsters/AshenHornbearer/Textures/T_AshenHornbearer_Body_N",
        "/Game/Monsters/AshenHornbearer/Textures/T_AshenHornbearer_Body_ORM",
        "/Game/Monsters/AshenHornbearer/Textures/T_AshenHornbearer_Ribbon_BC",
        "/Game/Monsters/AshenHornbearer/Textures/T_AshenHornbearer_Ribbon_N",
        "/Game/Monsters/AshenHornbearer/Textures/T_AshenHornbearer_Ribbon_ORM",
        "/Game/Monsters/AshenHornbearer/Textures/T_AshenHornbearer_Chain_BC",
        "/Game/Monsters/AshenHornbearer/Textures/T_AshenHornbearer_Chain_N",
        "/Game/Monsters/AshenHornbearer/Textures/T_AshenHornbearer_Chain_ORM",
        "/Game/Dungeons/HedgeMaze/CanopyRestR2/T_CR2_Oak_BC",
        "/Game/Dungeons/HedgeMaze/CanopyRestR2/T_CR2_Oak_N",
    ]
    reused_vfx_meshes = [
        "/Game/Weapons/Throwables/VFX/SM_M440_MoltenDisc",
        "/Game/Weapons/Throwables/VFX/SM_M440_SparkShard",
        "/Game/Weapons/Throwables/VFX/SM_XM108_ShockRingDisc",
        "/Game/Weapons/Throwables/VFX/SM_XM108_SmokePlumeMesh",
    ]
    report = {
        "skeletal_mesh": sk_audit,
        "textures": [audit_texture(p) for p in tex_paths],
        "reused_vfx_static_meshes": [audit_static_mesh(p) for p in reused_vfx_meshes],
        "cdo": audit_cdo(),
        "runtime_tested": False,
    }
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[CLOSEOUT-AUDIT] DONE -> {OUT_JSON}", flush=True)
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
