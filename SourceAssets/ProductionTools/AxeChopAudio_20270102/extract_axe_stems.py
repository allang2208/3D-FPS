"""Read-only lossless extraction of real studio wood-chop & heavy timber impact SoundWaves
from UE5 Content into SourceAssets/ProductionTools/AxeChopAudio_20270102/RawPool.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Build")
from ue_python_queue import require_ue_ticket

require_ue_ticket(__file__, writes=False)

import unreal

OUT_DIR = Path(r"D:\FPS3D\FPSGAME\SourceAssets\ProductionTools\AxeChopAudio_20270102\RawPool")
OUT_DIR.mkdir(parents=True, exist_ok=True)

UE_SOUNDWAVES = {
    "fgs_axe_chop_tree": "/Game/FreeGameSoundsVol1/SFX/Tool_Axe_Chop_Tree/Tool_Axe_Chop_Tree_01.Tool_Axe_Chop_Tree_01",
    "ebs_tree_chop_01": "/Game/EasyBuildingSystem/Audio/Sounds/Interactions/Chopping/SFX_Tree_Chop_001.SFX_Tree_Chop_001",
    "ebs_tree_chop_02": "/Game/EasyBuildingSystem/Audio/Sounds/Interactions/Chopping/SFX_Tree_Chop_002.SFX_Tree_Chop_002",
    "ebs_tree_chop_03": "/Game/EasyBuildingSystem/Audio/Sounds/Interactions/Chopping/SFX_Tree_Chop_003.SFX_Tree_Chop_003",
    "ebs_tree_chop_04": "/Game/EasyBuildingSystem/Audio/Sounds/Interactions/Chopping/SFX_Tree_Chop_004.SFX_Tree_Chop_004",
    "ebs_building_destruct": "/Game/EasyBuildingSystem/Audio/Sounds/Interactions/Building/SFX_Building_Destruct.SFX_Building_Destruct",
    "fgs_strip_bark": "/Game/FreeGameSoundsVol1/SFX/Gather_Strip_Bark/Gather_Strip_Bark_01.Gather_Strip_Bark_01",
    "fgs_bone_crack": "/Game/FreeGameSoundsVol1/SFX/Gore_Bone_Crack/Gore_Bone_Crack_01.Gore_Bone_Crack_01",
    "shield_shockwave": "/Game/Weapons/Shields/WoodenBuckler20261128/Audio/S_Shield_Shockwave_01.S_Shield_Shockwave_01",
    "wh_ground_impact": "/Game/Weapons/SteelWarhammer20261014/GroundImpactAudioV1/S_Warhammer_GroundImpact.S_Warhammer_GroundImpact",
    "siege_treb_impact": "/Game/WorldGeneration/TemperateHills/HighVillageDefense/SiegeEngines/Audio/S_TrebuchetImpact.S_TrebuchetImpact",
}

results = {}
for key, obj_path in UE_SOUNDWAVES.items():
    dst = OUT_DIR / f"{key}.wav"
    asset = unreal.load_asset(obj_path)
    if not asset:
        results[key] = {"source": obj_path, "ok": False, "err": "load_asset_failed"}
        continue
    task = unreal.AssetExportTask()
    task.object = asset
    task.filename = str(dst)
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    ok = unreal.Exporter.run_asset_export_task(task)
    exists = dst.is_file() and dst.stat().st_size > 44
    results[key] = {
        "source": obj_path,
        "ok": bool(ok and exists),
        "bytes": dst.stat().st_size if exists else 0,
    }

(OUT_DIR / "extract_manifest.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
ok_cnt = sum(1 for v in results.values() if v.get("ok"))
unreal.log(f"[AXE_CHOP_POOL] Extracted {ok_cnt}/{len(results)} stems -> {OUT_DIR}")
for k, v in results.items():
    unreal.log(f"  {k:22s}: ok={v['ok']} bytes={v.get('bytes', 0)}")
