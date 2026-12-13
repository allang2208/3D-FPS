# CrystalCorruptedMiner & SingingMiner Red Event #13 跨盘制作源索引

- **实际制作源目录（F 盘）**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrystalCorruptedMiner/`
  - `BlenderMaster/CrystalCorruptedMiner_Master.blend`（基于 `MineZombies/BlenderMaster/MinerZombie_Master_V2.blend` 55 骨母版）
  - `Exports/Character/SK_CrystalCorruptedMiner.fbx`
  - `Exports/Props/SM_DungeonEvent_SingingMinerSack.fbx`
  - `Exports/Animations/A_CrystalMiner_{Chant,CrystalBurst,WallMineLoop,FrenziedCharge}.fbx`（`Chant` 源出 Colab HY-Motion `v02` + `polish_chant_v02.py` 60fps 仰头抽搐/钉地/0.58s蓝环同步精修；`CrystalBurst` 经 `polish_crystal_burst_seam.py` 60fps 首尾衔接精修至距 `Idle` 2.5 cm 与脚底 0.00 cm 钉地；`FrenziedCharge` 源出 Colab HY-Motion `v02` + `polish_frenzied_charge_v02.py` V3.2 60fps 十字镐外展腕关节校准、防背转收势与右脚低步着地/重心转移精修）
  - `ColabMotion_R1/{crystal_miner_chant,crystal_miner_frenzy_charge}/`（各 4 候选 `.npz/.bvh`、`provenance.json`、预览图/GIF）
  - `retarget_manifest.json` / `retarget_report.json` / `chant_v02_polish_report.json` / `frenzied_charge_v02_polish_report.json` / `ue_import_receipt.json`
- **正式 UE 5.8 包（F 盘 `Content/`）**：
  - `/Game/Monsters/MineZombies/CrystalCorruptedMiner/{Meshes/SK_CrystalCorruptedMiner,Materials/MI_CrystalCorruptedMiner_Crystal,Animations/A_CrystalMiner_{Chant,CrystalBurst,WallMineLoop,FrenziedCharge},VFX/M_CrystalChantWave,VFX/M_CrystalChantMote}`
  - `/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_SingingMinerSack`
- **审查截图与报告（F 盘）**：`F:/FPSGAMEData/ArtReviews/CrystalCorruptedMiner_20261209/`（含 `ChantWaveV3_CAD_D3D12/chant_v3_cad_8panel_d3d12.png` 方案 C+A+D 8 镜对比、`crystal_miner_frenzy_charge_8panel_d3d12.png` 狂暴挥击 V3.2 8 联、`crystal_miner_helmet_4panel_d3d12.png` 安全帽被动四联贴合与 `FullAudit_D3D12/{hand_grip_8panel_macro.png,full_audit_report.json}` 全量审计）
- **工程脚本目录（D 盘）**：`D:/FPS3D/FPSGAME/Tools/Monsters/CrystalCorruptedMiner/`（含 `polish_crystal_burst_seam.py`、`audit_crystal_miner_full.py`、`verify_chant_vs_foreman_wave_d3d12.py`、`verify_helmet_passive_d3d12.py`）
