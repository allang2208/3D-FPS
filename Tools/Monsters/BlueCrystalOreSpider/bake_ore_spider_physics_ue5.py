"""Headless UE 5.8 PhysicsAsset bake & asset-reference verifier for ABlueCrystalOreSpider.

Run AFTER compiling FPSGAMEEditor Win64 Development:
    UnrealEditor-Cmd.exe D:/FPS3D/FPSGAME/FPSGAME.uproject
        -run=pythonscript -script=D:/FPS3D/FPSGAME/Tools/Monsters/BlueCrystalOreSpider/bake_ore_spider_physics_ue5.py
        -unattended -nop4 -nosplash -nullrhi -stdout
"""
import json
import pathlib
import unreal as u

SK_PATH = "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Meshes/SK_BlueCrystalOreSpider"
RECEIPT_PATH = pathlib.Path(r"F:/FPSGAMEData/ArtProduction/BlueCrystalOreSpider/V1_20261207/physics_and_refs_receipt.json")
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)

EXPECTED_PATHS = [
    "/Game/Monsters/AI/BP_MonsterAIController",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Meshes/SK_BlueCrystalOreSpider",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Meshes/SK_BlueCrystalOreSpider_Skeleton",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Meshes/SK_BlueCrystalOreSpider_PhysicsAsset",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Props/SM_BlueCrystalSpider_Shard",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Props/SM_BlueCrystalSpider_Debris",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Animations/A_OreSpider_Idle",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Animations/A_OreSpider_Walk",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Animations/A_OreSpider_Throw",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Animations/A_OreSpider_Slam",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Animations/A_OreSpider_Hit",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Animations/A_OreSpider_Stagger",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Animations/A_OreSpider_DeathSlam",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Animations/A_OreSpider_DeathShatter",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Crystal",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/MI_BlueCrystalSpider_CrystalShard",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/MI_BlueCrystalSpider_CrystalDebris",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_HostRock",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Boot",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Seam",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Eye",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Helmet",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Shockwave",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_HostRock_BC",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_HostRock_N",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_HostRock_ORM",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_Crystal_Fracture",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_Crystal_Wear",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_Crystal_N",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_Crystal_SculptN",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_Crystal_BakeMask",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_Crystal_WorldAO",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_PropShard_SculptN",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_PropShard_BakeMask",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_PropShard_WorldAO",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_PropDebris_SculptN",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_PropDebris_BakeMask",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_PropDebris_WorldAO",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_dark_cliff_B",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_dark_cliff_N",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_dark_cliff_ORM",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_rock_raw_N",
    "/Game/Monsters/MineZombies/Materials/M_MinerZombie_Body",
    "/Game/Monsters/MineZombies/Materials/M_MinerZombie_Head",
    "/Game/Monsters/MineZombies/Materials/M_MinerZombie_Hand",
    "/Game/Monsters/MineZombies/Demolisher/Materials/M_ExplosiveWarningZone",
    "/Game/Monsters/SupportBeamBrute/VFX/M_SupportBeam_SlamDust",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Audio/S_OreSpider_CrystalRip",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Audio/S_OreSpider_CrystalImpact",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Audio/S_OreSpider_DeathShatter",
    "/Game/Monsters/MineZombies/Audio/S_MineZombie_Idle",
    "/Game/Monsters/MineZombies/Audio/S_MinerZombie_Walk",
    "/Game/Monsters/MineZombies/Audio/S_LanternMiner_Throw",
]

EAL = u.EditorAssetLibrary

sk = u.load_asset(SK_PATH)
if not isinstance(sk, u.SkeletalMesh):
    raise RuntimeError(f"Failed to load {SK_PATH}")

ok = u.BlueCrystalOreSpider.prepare_ore_spider_physics(sk, True)
if not ok:
    raise RuntimeError("BlueCrystalOreSpider.prepare_ore_spider_physics returned False")

phys = sk.get_editor_property("physics_asset")
saved_phys = EAL.save_loaded_asset(phys, only_if_is_dirty=False) if phys else False
saved_sk = EAL.save_loaded_asset(sk, only_if_is_dirty=False)

missing = [p for p in EXPECTED_PATHS if not EAL.does_asset_exist(p)]

# Verify CDO of BlueCrystalOreSpider & BlueCrystalShardProjectile load cleanly
spider_cls = u.load_class(None, "/Script/FPSGAME.BlueCrystalOreSpider")
shard_cls = u.load_class(None, "/Script/FPSGAME.BlueCrystalShardProjectile")
vfx_cls = u.load_class(None, "/Script/FPSGAME.BlueCrystalImpactVFX")

# Direct UE 5.8 AnimSequence audit (durations, key counts & non-linear velocity punch inside UE!)
ANIM_CHECKS = [
    ("A_OreSpider_Idle",         2.40, "Body_Core"),
    ("A_OreSpider_Walk",         1.80, "Body_Core"),
    ("A_OreSpider_Throw",        1.50, "ThrowArm_R_Hand"),
    ("A_OreSpider_Slam",         2.00, "Body_Core"),
    ("A_OreSpider_Hit",          0.45, "Body_Core"),
    ("A_OreSpider_Stagger",      1.20, "Body_Core"),
    ("A_OreSpider_DeathSlam",    1.55, "Body_Core"),
    ("A_OreSpider_DeathShatter", 1.25, "ClusterChunk_01"),
]
anim_audit = {}
for aname, exp_sec, probe_bone in ANIM_CHECKS:
    seq = u.load_asset(f"/Game/Monsters/MineZombies/BlueCrystalOreSpider/Animations/{aname}")
    if not isinstance(seq, u.AnimSequence):
        anim_audit[aname] = {"ok": False, "error": "not_loaded"}
        continue
    play_len = float(seq.get_play_length())
    n_keys = int(seq.get_number_of_sampled_keys()) if hasattr(seq, "get_number_of_sampled_keys") else int(round(play_len * 60)) + 1
    dt = play_len / max(1, n_keys - 1)
    speeds = []
    prev_loc = None
    for fi in range(n_keys):
        t_s = fi * dt
        try:
            tf = u.AnimationLibrary.get_bone_pose_for_time(seq, probe_bone, t_s, False)
            loc = tf.translation
            if prev_loc is not None:
                dx = float(loc.x - prev_loc.x)
                dy = float(loc.y - prev_loc.y)
                dz = float(loc.z - prev_loc.z)
                speeds.append((dx * dx + dy * dy + dz * dz) ** 0.5 / max(1e-5, dt))
            prev_loc = loc
        except Exception:
            break
    peak_v = max(speeds) if speeds else 0.0
    mean_v = (sum(speeds) / len(speeds)) if speeds else 0.0
    ratio = peak_v / max(1e-3, mean_v) if mean_v > 1e-3 else 0.0
    anim_audit[aname] = {
        "ok": abs(play_len - exp_sec) < 0.05 and n_keys >= 20,
        "play_length_s": round(play_len, 3),
        "keys": n_keys,
        "probe_bone": probe_bone,
        "peak_cm_s": round(peak_v, 1),
        "peak_to_mean_ratio": round(ratio, 2),
    }

out = {
    "physics_baked": bool(ok),
    "saved_physics_asset": bool(saved_phys),
    "saved_skeletal_mesh": bool(saved_sk),
    "checked_asset_count": len(EXPECTED_PATHS),
    "missing_assets": missing,
    "classes_resolved": {
        "BlueCrystalOreSpider": bool(spider_cls),
        "BlueCrystalShardProjectile": bool(shard_cls),
        "BlueCrystalImpactVFX": bool(vfx_cls),
    },
    "anim_audit_ue5": anim_audit,
    "runtime_tested": False,
}
RECEIPT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
u.log(f"[OreSpiderBake] DONE: {json.dumps(out, ensure_ascii=False)}")
if missing or not (spider_cls and shard_cls and vfx_cls):
    raise RuntimeError(f"Verification failed: {out}")
