"""Step 22: Losslessly extract real studio SoundWave stems from UE5 Content into
F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/Audio/GroundSlamV2_20261218/RealPool
for deterministic Active-RMS multi-band explosive shockwave ground slam authoring.
"""

import json
import os
import shutil
import unreal

OUT_DIR = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher\Audio\GroundSlamV2_20261218\RealPool"
os.makedirs(OUT_DIR, exist_ok=True)

DIRECT_WAV_COPIES = {
    "xm108_blast": r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\XM108Frag\Audio\S_XM108_BlastCrack.wav",
    "m84x_detonate": r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\M84XStun\Audio\S_M84X_StunDetonate.wav",
    "astral_plasma": r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M16AstralOrrery_20261215\Audio\Masters\SW_M16Astral_PlasmaBlast.wav",
    "brute_fist_slam": r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\Audio\FinalMasters_V3\S_SupportBeam_FistSlam.wav",
    "brute_charge_imp": r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\Audio\FinalMasters_V3\S_SupportBeam_ChargeImpact.wav",
    "old_crystal_impact": r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalOreSpider\Audio\Master48k\S_OreSpider_CrystalImpact.wav",
}

UE_SOUNDWAVES = {
    "tj_singularity": "/Game/Skills/ThunderJudgment/Audio/S_TJ_Stage3_SingularityDetonate.S_TJ_Stage3_SingularityDetonate",
    "thunder_hammer": "/Game/Weapons/ThunderGodHammer20261028/HeavyThunderV1/S_ThunderHammerStrike.S_ThunderHammerStrike",
    "shield_shockwave": "/Game/Weapons/Shields/WoodenBuckler20261128/Audio/S_Shield_Shockwave_01.S_Shield_Shockwave_01",
    "siege_treb_impact": "/Game/WorldGeneration/TemperateHills/HighVillageDefense/SiegeEngines/Audio/S_TrebuchetImpact.S_TrebuchetImpact",
    "wh_ground_impact": "/Game/Weapons/SteelWarhammer20261014/GroundImpactAudioV1/S_Warhammer_GroundImpact.S_Warhammer_GroundImpact",
    "m66_slam": "/Game/Monsters/IncineratorBossM66/NetworkAudioV19/S_M66_SlamImpact_V19.S_M66_SlamImpact_V19",
    "heque_pressure": "/Game/Monsters/HeQue/RiftPressureV02/Audio/S_HeQue_PressureImpactV02.S_HeQue_PressureImpactV02",
    "th_thunder1": "/Game/Thunder_Sounds/WAV/WAV_Thunder_Lightning_I_Without_rain_wind_background_noise.WAV_Thunder_Lightning_I_Without_rain_wind_background_noise",
    "th_thunder2": "/Game/Thunder_Sounds/WAV/WAV_Thunder_Lightning_II_Without_rain_wind_background_noise.WAV_Thunder_Lightning_II_Without_rain_wind_background_noise",
    "th_thunder3": "/Game/Thunder_Sounds/WAV/WAV_Thunder_Lightning_III_Without_rain_wind_background_noise.WAV_Thunder_Lightning_III_Without_rain_wind_background_noise",
    "ebs_destruct": "/Game/EasyBuildingSystem/Audio/Sounds/Interactions/Building/SFX_Building_Destruct.SFX_Building_Destruct",
    "fgs_hard_stone": "/Game/FreeGameSoundsVol1/SFX/Pickaxe_Strike_Hard_Stone/Pickaxe_Strike_Hard_Stone_01.Pickaxe_Strike_Hard_Stone_01",
    "fgs_rock": "/Game/FreeGameSoundsVol1/SFX/Pickaxe_Strike_Rock/Pickaxe_Strike_Rock_01.Pickaxe_Strike_Rock_01",
    "fgs_fireball1": "/Game/FreeGameSoundsVol1/SFX/Spell_Fireball/Spell_Fireball_01.Spell_Fireball_01",
    "mco_laser_tail": "/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserTail.SW_MCO_LaserTail",
}

results = {}

for key, src in DIRECT_WAV_COPIES.items():
    dst = os.path.join(OUT_DIR, f"{key}.wav")
    if os.path.exists(src):
        shutil.copy2(src, dst)
        results[key] = {"source": src, "ok": True, "bytes": os.path.getsize(dst)}
    else:
        results[key] = {"source": src, "ok": False, "err": "missing"}

for key, obj_path in UE_SOUNDWAVES.items():
    dst = os.path.join(OUT_DIR, f"{key}.wav")
    asset = unreal.load_asset(obj_path)
    if not asset:
        results[key] = {"source": obj_path, "ok": False, "err": "load_asset_failed"}
        continue
    task = unreal.AssetExportTask()
    task.object = asset
    task.filename = dst
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    ok = unreal.Exporter.run_asset_export_task(task)
    exists = os.path.exists(dst) and os.path.getsize(dst) > 44
    results[key] = {
        "source": obj_path,
        "ok": bool(ok and exists),
        "bytes": os.path.getsize(dst) if exists else 0,
    }

manifest_path = os.path.join(OUT_DIR, "pool_manifest.json")
with open(manifest_path, "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2, ensure_ascii=False)

ok_cnt = sum(1 for v in results.values() if v.get("ok"))
unreal.log(f"[CW_SLAM_POOL] Extracted {ok_cnt}/{len(results)} stems -> {OUT_DIR}")
for k, v in results.items():
    unreal.log(f"  {k:20s}: ok={v['ok']} bytes={v.get('bytes', 0)}")
