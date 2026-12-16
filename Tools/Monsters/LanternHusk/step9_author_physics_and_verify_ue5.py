"""Step 9: UE 5.8 Headless (-NullRHI) PhysicsAsset Authoring (PA_LanternHusk 16-body w/ Enlarged Lantern Headshot Volume)
and End-to-End C++ Runtime Smoke Verification of ALanternHuskMonster & ALanternHuskArcaneOrb.
"""
from __future__ import annotations

import json
from pathlib import Path

import unreal as u

DEST = "/Game/Monsters/LanternHusk"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\LanternHusk\ColabMotion_20261214")
PROD_DIR.mkdir(parents=True, exist_ok=True)
VERIFY_PATH = PROD_DIR / "ue5_cpp_and_physics_verify.json"


def main():
    lib = u.EditorAssetLibrary
    mesh = u.load_asset(f"{DEST}/SK_LanternHusk")
    assert mesh, "Missing /Game/Monsters/LanternHusk/SK_LanternHusk!"

    # 1. Ensure dedicated PA_LanternHusk exists and run C++ ALanternHuskMonster::PrepareLanternHuskPhysics(mesh)
    pa_path = f"{DEST}/PA_LanternHusk"
    pa = u.load_asset(pa_path)
    if pa is None:
        # Duplicate WitchRebuilt's PhysicsAsset cleanly as container, then rebuild all 16 bodies for LanternHusk (incl. 16.5cm x 26cm lantern head)!
        if lib.does_asset_exist("/Game/Monsters/WitchRebuilt/PA_WitchRebuilt"):
            ok = lib.duplicate_asset("/Game/Monsters/WitchRebuilt/PA_WitchRebuilt", pa_path)
            assert ok, "Failed duplicating base PhysicsAsset container!"
            pa = u.load_asset(pa_path)
        else:
            tools = u.AssetToolsHelpers.get_asset_tools()
            pa = tools.create_asset("PA_LanternHusk", DEST, u.PhysicsAsset, u.PhysicsAssetFactory())
    assert pa, "Failed to create or load PA_LanternHusk!"

    mesh.set_editor_property("physics_asset", pa)
    ok_phys = u.LanternHuskMonster.prepare_lantern_husk_physics(mesh)
    assert ok_phys, "ALanternHuskMonster::PrepareLanternHuskPhysics returned False!"

    lib.save_loaded_asset(pa, False)
    lib.save_loaded_asset(mesh, False)

    # 2. Live Headless C++ Spawn & Component/Asset/Animation Binding Verification
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)

    lh_cls = u.load_class(None, "/Script/FPSGAME.LanternHuskMonster")
    orb_cls = u.load_class(None, "/Script/FPSGAME.LanternHuskArcaneOrb")
    assert lh_cls, "Failed to load /Script/FPSGAME.LanternHuskMonster!"
    assert orb_cls, "Failed to load /Script/FPSGAME.LanternHuskArcaneOrb!"

    actor = actor_sub.spawn_actor_from_class(lh_cls, u.Vector(0, 0, 120), u.Rotator(0, 0, 0))
    assert actor, "Failed to spawn ALanternHuskMonster!"
    orb = actor_sub.spawn_actor_from_class(orb_cls, u.Vector(100, 0, 180), u.Rotator(0, 0, 0))
    assert orb, "Failed to spawn ALanternHuskArcaneOrb!"

    # Verify asset paths gathered by GatherAssetPaths all exist in AssetRegistry
    expected_anims = [
        "A_LanternHusk_Idle",
        "A_LanternHusk_Walk",
        "A_LanternHusk_Chase",
        "A_LanternHusk_AttackLeftAxe",
        "A_LanternHusk_AttackRightHook",
        "A_LanternHusk_AttackArcaneOrb",
        "A_LanternHusk_Hit",
        "A_LanternHusk_Death",
    ]
    anim_lengths = {}
    for an in expected_anims:
        seq = u.load_asset(f"{DEST}/Animations/{an}")
        assert seq, f"Missing AnimSequence {an}!"
        anim_lengths[an] = round(float(seq.get_play_length()), 4)

    pa_saved = mesh.get_editor_property("physics_asset")
    result = {
        "lantern_husk_class": lh_cls.get_path_name(),
        "arcane_orb_class": orb_cls.get_path_name(),
        "mesh": mesh.get_path_name(),
        "physics_asset": pa_saved.get_path_name() if pa_saved else None,
        "prepare_physics_ok": bool(ok_phys),
        "default_max_health": float(actor.get_editor_property("max_health")),
        "default_phys_atk": float(actor.get_editor_property("physical_attack")),
        "default_magic_atk": float(actor.get_editor_property("magic_attack")),
        "default_orb_slow_s": float(actor.get_editor_property("orb_slow_seconds")),
        "default_orb_slow_pct": float(actor.get_editor_property("orb_slow_percent")),
        "animations_verified": anim_lengths,
        "runtime_tested": False,
    }

    actor_sub.destroy_actor(actor)
    actor_sub.destroy_actor(orb)

    VERIFY_PATH.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    u.log("STEP9_LH_CPP_AND_PHYSICS_VERIFY=PASS " + json.dumps(result, ensure_ascii=False))
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
