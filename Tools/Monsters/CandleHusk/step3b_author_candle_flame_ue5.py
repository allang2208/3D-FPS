"""
Step 3b (V1.5): Clone project-approved NS_TorchFlame (MI_TorchSoft_Flame01/02, zero custom flame shaders,
strictly obeying ue5-lighting-workflow §3.6) into /Game/Monsters/CandleHusk/VFX/NS_CandleHusk_CandleFlame
with explicit exact-centimeter candle flame SpriteSize (~3.0 x 5.8 cm outer orange + ~1.8 x 3.6 cm golden core)
and gentle LocalSpace updraft right above each braided candle wick!
"""
from __future__ import annotations

import json
import unreal as u

DONOR = "/Game/Props/RomanColumn20260915/NS_TorchFlame"
DEST_PATH = "/Game/Monsters/CandleHusk/VFX/NS_CandleHusk_CandleFlame"

LIB = u.EditorAssetLibrary
API = u.get_default_object(u.NiagaraToolset_System)
FLOAT = "/Script/Niagara.NiagaraFloat"
VEC2 = "/Script/CoreUObject.Vector2D"
VEC3 = "/Script/CoreUObject.Vector"
POS = "/Script/Niagara.NiagaraPosition"
HLSL_KIND = "/Script/NiagaraEditor.NiagaraExt_StackInputData_HlslExpression"

SEED = "frac(float(Particles.UniqueID)*.61803398875+.173)"
VAR = "frac(float(Particles.UniqueID)*.41421356237+.317)"
VAR2 = "frac(float(Particles.UniqueID)*.75487766625+.091)"
ANG = "(float(Particles.UniqueID)*2.39996323+.4)"
N = "Particles.NormalizedAge"


def ref(system, emitter: str, stage: str = "", module: str = "", renderer: int = -1):
    r = u.NiagaraExt_StackItemReference()
    for k, v in dict(
        system=system,
        emitter_name=emitter,
        script_name=stage,
        module_name=module,
        renderer_index=renderer,
    ).items():
        r.set_editor_property(k, v)
    return r


def set_opt(system, emitter: str, script: str, module: str, param: str, typ: str, val: str):
    ok = u.RainAssetEditor.set_input(system, emitter, script, module, param, typ, val)
    u.log(f"CANDLE_FLAME_SET {emitter}.{module}.{param} -> ok={ok}")
    if not ok:
        raise RuntimeError(f"Failed setting {emitter}.{module}.{param}={val}")


def append_set_params(system, emitter: str, stage: str, fields):
    entries = []
    for fld, kind in fields:
        entry = u.NiagaraExt_SetParameterEntry()
        entry.import_text(f'(Variable=(Name="{fld}",Type=(ClassStructOrEnum="{kind}",UnderlyingType=2)))')
        entries.append(entry)
    result = API.call_method("AddSetParametersModule", (ref(system, emitter, stage), entries))
    return str(result.get_editor_property("module_name"))


def main():
    if LIB.does_asset_exist(DEST_PATH):
        LIB.delete_asset(DEST_PATH)
    assert LIB.duplicate_asset(DONOR, DEST_PATH), f"Failed duplicating {DONOR} -> {DEST_PATH}"
    sys_obj = u.load_asset(DEST_PATH)
    assert sys_obj, f"Cannot load cloned {DEST_PATH}"

    # Inspect & strip EVERY donor emitter except NE_Flame_01 & NE_Flame_02 (removes giant 50cm torch plume emitter!)
    all_emitters = [
        str(e.get_editor_property("emitter_name"))
        for e in API.call_method("GetSystemSummary", (sys_obj,)).get_editor_property("emitters")
    ]
    u.log(f"CANDLE_FLAME_DONOR_EMITTERS={all_emitters}")
    for em_name in all_emitters:
        if em_name not in ("NE_Flame_01", "NE_Flame_02"):
            API.call_method("RemoveEmitter", (ref(sys_obj, em_name),))
            u.log(f"CANDLE_FLAME_REMOVED_EXTRA_EMITTER={em_name}")

    # Explicit exact-cm candle flame dimensions + upright gentle sway (±8 deg, zero 360-deg starburst spin!):
    #   - NE_Flame_01 (outer warm orange-amber teardrop): ~3.8 x 7.4 cm tapering smoothly upward
    #   - NE_Flame_02 (inner bright golden-white core):   ~2.3 x 4.6 cm hugging wick tip
    configs = (
        # (emitter, lmin, lmax, rate, rad_cm, z0_cm, vz_cm_s, w_cm, h_cm)
        ("NE_Flame_01", 0.26, 0.38, 28.0, 0.20, 2.00, 6.8, 3.9, 7.6),
        ("NE_Flame_02", 0.20, 0.30, 22.0, 0.12, 1.45, 5.2, 2.4, 4.8),
    )
    for em, lmin, lmax, rate, rad, z0, vz, w_cm, h_cm in configs:
        # Enforce LocalSpace = True so Position is exact local cm above wick & per-candle component scale works!
        ed = u.NiagaraExt_EmitterData()
        ed.set_editor_property("property_values", json.dumps({"bLocalSpace": True}))
        API.call_method("SetEmitterData", (ref(sys_obj, em), ed))

        set_opt(sys_obj, em, "ParticleSpawnScript", "InitializeParticle", "Lifetime Min", FLOAT, f"(Value={lmin:.4f})")
        set_opt(sys_obj, em, "ParticleSpawnScript", "InitializeParticle", "Lifetime Max", FLOAT, f"(Value={lmax:.4f})")
        set_opt(sys_obj, em, "EmitterUpdateScript", "SpawnRate", "SpawnRate", FLOAT, f"(Value={rate:.2f})")
        set_opt(sys_obj, em, "ParticleSpawnScript", "SphereLocation", "Sphere Radius", FLOAT, f"(Value={rad:.3f})")

        # 1. ParticleSpawnScript override: exact wick-tip position, gentle updraft velocity, upright rotation & candle SpriteSize
        spawn_mod = append_set_params(
            sys_obj,
            em,
            "ParticleSpawnScript",
            [
                ("Particles.Position", POS),
                ("Particles.Velocity", VEC3),
                ("Particles.SpriteSize", VEC2),
                ("Particles.SpriteRotation", FLOAT),
            ],
        )
        pos_hlsl = f"float3(cos({ANG})*{rad:.2f}*{VAR}, sin({ANG})*{rad:.2f}*{VAR}, {z0:.2f} + 0.40*{SEED})"
        vel_hlsl = f"float3(({SEED}-0.5)*1.0, ({VAR}-0.5)*1.0, {vz:.2f} + {VAR2}*2.8)"
        size_spawn = f"float2({w_cm:.2f}*(0.85+0.30*{SEED}), {h_cm:.2f}*(0.85+0.30*{VAR}))"
        rot_hlsl = f"({SEED}-0.5)*14.0"
        set_opt(sys_obj, em, "ParticleSpawnScript", spawn_mod, "Particles.Position", HLSL_KIND, f'(HlslExpression="{pos_hlsl}")')
        set_opt(sys_obj, em, "ParticleSpawnScript", spawn_mod, "Particles.Velocity", HLSL_KIND, f'(HlslExpression="{vel_hlsl}")')
        set_opt(sys_obj, em, "ParticleSpawnScript", spawn_mod, "Particles.SpriteSize", HLSL_KIND, f'(HlslExpression="{size_spawn}")')
        set_opt(sys_obj, em, "ParticleSpawnScript", spawn_mod, "Particles.SpriteRotation", HLSL_KIND, f'(HlslExpression="{rot_hlsl}")')

        # 2. ParticleUpdateScript FINAL override (after donor ScaleSpriteSize!): exact tapering candle teardrop size & upright sway!
        upd_mod = append_set_params(
            sys_obj,
            em,
            "ParticleUpdateScript",
            [("Particles.SpriteSize", VEC2), ("Particles.SpriteRotation", FLOAT)],
        )
        size_upd = (
            f"float2("
            f"{w_cm:.2f}*(0.85+0.30*{SEED})*lerp(1.00, 0.30, pow(saturate({N}), 0.85)), "
            f"{h_cm:.2f}*(0.85+0.30*{VAR})*lerp(0.78, 1.08, sin(saturate({N})*3.14159)))"
        )
        set_opt(sys_obj, em, "ParticleUpdateScript", upd_mod, "Particles.SpriteSize", HLSL_KIND, f'(HlslExpression="{size_upd}")')
        set_opt(sys_obj, em, "ParticleUpdateScript", upd_mod, "Particles.SpriteRotation", HLSL_KIND, f'(HlslExpression="{rot_hlsl}")')

    # Disable shadows on every sprite renderer inside the cloned candle flame system
    for r in u.ObjectIterator(u.NiagaraSpriteRendererProperties):
        owner = r.get_outer()
        while owner and owner != sys_obj:
            owner = owner.get_outer()
        if owner == sys_obj:
            r.set_editor_property("cast_shadows", False)

    assert u.RainAssetEditor.compile_rain(sys_obj), "NS_CandleHusk_CandleFlame Niagara compilation failed!"
    assert u.EditorLoadingAndSavingUtils.save_packages([sys_obj.get_outermost()], False), "Failed saving NS_CandleHusk_CandleFlame!"
    u.log("STEP3B_CANDLE_FLAME_V15=PASS " + sys_obj.get_path_name())
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
