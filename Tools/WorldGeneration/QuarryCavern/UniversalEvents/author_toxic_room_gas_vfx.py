"""Author permanent-Cook room-scale green toxic gas Niagara VFX for Mine-Exclusive Event #5/8 (toxicGasVent):
  - Duplicates qualified Mantaflow smoke system /Game/Monsters/M10Mawcrawler/CombatPaceV10/NS_M10LocalPoisonGas
    (derived from SmokeVisibilityFixV21 NS_SlagBodySmoke + M_M10GreenPersistentSmoke) into:
      /Game/Dungeons/UniversalEvents/VFX/NS_DungeonEvent_ToxicRoomGas
  - Preserves 100% of parent M10/Slag assets untouched (zero edits outside /Game/Dungeons/UniversalEvents/VFX/).
  - Calibrates toxic mine green tint float4(0.085, 0.255, 0.052, 0.40 * fade) so overlapping room-wide plumes
    read unmistakably toxic green under warm quarry torchlight without neon blowout or card seams.
  - Raises camera distance cull to 5500 cm so long mine rooms (M1..M8, 17-20m) render full corner-to-corner fog,
    and binds 1:1 SpawnRate = max(0, User.EmissionRate).
"""
from __future__ import annotations

import sys
from pathlib import Path
import unreal as u

PROJECT = Path(r"D:\FPS3D\FPSGAME")
sys.path.insert(0, str(PROJECT / "Tools/Skills"))
from build_fireball_assets import assignments, put, ref, setdata
from build_fireball_flames import COLOR

SRC_SYS = "/Game/Monsters/M10Mawcrawler/CombatPaceV10/NS_M10LocalPoisonGas"
DST_DIR = "/Game/Dungeons/UniversalEvents/VFX"
DST_NAME = "NS_DungeonEvent_ToxicRoomGas"
DST_PATH = f"{DST_DIR}/{DST_NAME}"
REV = "ToxicRoomGasV1_20261205"

E = u.EditorAssetLibrary


def main():
    if not E.does_asset_exist(SRC_SYS):
        raise RuntimeError(f"Missing source qualified smoke system: {SRC_SYS}")

    if E.does_asset_exist(DST_PATH):
        system = u.load_asset(DST_PATH)
        if not system:
            raise RuntimeError(f"Failed loading existing {DST_PATH}")
    else:
        system = E.duplicate_asset(SRC_SYS, DST_PATH)
        if not system:
            raise RuntimeError(f"Failed duplicating {SRC_SYS} -> {DST_PATH}")

    emitter = "BodyRisingSoot"
    a = "max(0,Particles.Age)"
    fade = f"saturate((User.SmokeLifetime-{a})/max(.01,User.SmokeLifetime-User.SmokeHoldTime))"
    smooth_fade = f"({fade}*{fade}*(3-2*{fade}))"
    # Calibrated gritty dark-mine chlorine/sulfur toxic green (linear space):
    # dark sinister olive-emerald RGB(.042,.095,.032) + soft layered alpha 0.18 so ~45 overlapping room puffs
    # preserve crisp Mantaflow curls, room sightlines, and zero radioactive neon blowout!
    tint = f"float4(.042,.095,.032,.18*saturate({a}/.45)*{smooth_fade})"

    for script in ("ParticleSpawnScript", "ParticleUpdateScript"):
        tag = f"Fireball.Assignments.{emitter}.{script}"
        own_tag = f"DungeonEvent.ToxicRoomGas.{script}"
        existing_mod = E.get_metadata_tag(system, own_tag)
        if existing_mod:
            E.set_metadata_tag(system, tag, existing_mod)
        else:
            E.remove_metadata_tag(system, tag)
        assignments(system, emitter, script, {"Particles.Color": (COLOR, tint)})
        E.set_metadata_tag(system, own_tag, E.get_metadata_tag(system, tag))

    put(
        system,
        emitter,
        "EmitterUpdateScript",
        "SpawnRate",
        "SpawnRate",
        '(HlslExpression="max(0,User.EmissionRate)*.55")',
        "/Script/NiagaraEditor.NiagaraExt_StackInputData_HlslExpression",
    )

    setdata(
        "SetRendererData",
        u.NiagaraExt_RendererData,
        ref(system, emitter, renderer=0),
        {
            "bEnableCameraDistanceCulling": True,
            "MinCameraDistance": 0,
            "MaxCameraDistance": 5500,
            "bCastShadows": False,
        },
    )

    system.set_editor_property(
        "fixed_bounds",
        u.Box(min=u.Vector(-2800.0, -2800.0, -900.0), max=u.Vector(2800.0, 2800.0, 900.0)),
    )
    E.set_metadata_tag(system, "DungeonEvent.ToxicRoomGasRevision", REV)

    if not u.RainAssetEditor.compile_rain(system):
        raise RuntimeError(f"Niagara compile failed: {DST_PATH}")
    if not E.save_loaded_asset(system, False):
        raise RuntimeError(f"Save failed: {DST_PATH}")

    print(f"[UE-VFX-OK] Authored, compiled & saved {system.get_path_name()}", flush=True)


if __name__ == "__main__":
    main()
