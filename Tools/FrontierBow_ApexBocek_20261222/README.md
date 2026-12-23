# 边境复合弓（Frontier Compound Bow）· Apex Legends Bocek R6 动作升级离线审片与对比 R1

- **范围**：仅离线动作重定向、可编辑 Blender 母版、原版 vs 目标左右同步对比审片与多角度特写审计；**未修改** `Content/` UE 正式资产、`Source/` C++ 代码，未编译或启动 UE5。
- **动作源（只读引用）**：
  - 本地 Workshop GMA：`E:/SteamLibrary/steamapps/workshop/content/4000/2813902415/gmpublisher.gma`（`[ArcCW] Apex Legends SWEPs`）
  - 源模型：`models/weapons/c_apex_compound_bow.mdl`（MDL v48，106 骨，60 条原生动作序列，SHA-256 `3a09817ba64d946f12d4fc24a428b3cc79f2e16f4552009b4e132ab684f2bc89`）
  - 左屏对照原版手模：`E:/SteamLibrary/steamapps/common/GarrysMod/garrysmod/garrysmod_dir.vpk` → `models/weapons/c_arms_cstrike.mdl`
- **目标正式模型源（只读引用）**：
  - 弓体与偏心轮骨架：`SourceAssets/FrontierCompoundBow20261122/RigContactR2/FrontierCompoundBow_R2.blend`（含 4K PBR 与 `wheel_geometry.py` 椭圆偏心轮/双控制缆/主弦切线几何）
  - 箭矢：`SourceAssets/DarkBow20260925/ArmsV2/WoodArrow_Editable.blend`（76.0 cm 木箭）
  - 第一人称手部：纯净开放姿态 V9 裸手（`Work/DE50XViewStudy_R4_20261216/bind.npz` + `SourceAssets/BareSkinV9M4_20261017/Work/T_M4SkinV9_*`）

## 核心产出位置（按工程存储规则 4.1）

| 类别 | 路径 |
| :--- | :--- |
| 脚本与管线 | `D:/FPS3D/FPSGAME/Tools/FrontierBow_ApexBocek_20261222/` |
| 可重建工作中间文件 | `D:/FPS3D/FPSGAME/Work/FrontierBow_ApexBocek_20261222/` |
| 可编辑 Blender 5.1 母版与溯源清单 | `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/FrontierBow_ApexBocek_20261222/R1/`（`FrontierBow_ApexBocek_V9_R1.blend`、`Library.json`、`Audio.json`、`calibration.json`、`ReadbackAudit.json`、`parts_meta.json`、`Files.json`） |
| 离线审片页与左右同步对比成品 | `F:/FPSGAMEData/ArtReviews/Weapons/FrontierBow_ApexBocek_20261222/R1/`（`Index.html`、`FrontierBow_Compare_SideBySide.mp4`、`FrontierBow_Compare_SlowMo.mp4`、`FrontierBow_All.mp4`、`01_Standard.mp4`..`04_Movement.mp4`、`FrontierBow_Quarter.mp4`、`FrontierBow_Hero.png`、`FrontierBow_Compare_Stills.png`、`FrontierBow_Closeups.png`、`FrontierBow_Keyframes_Audit.png`） |

## 24 条 60Hz 动作与定量审计指标（`ReadbackAudit.json`）

- **4 章节 24 段 60Hz 动作**：
  - `01_Standard`（6）：`draw_first`、`draw`、`holster`、`idle`、`inspect`、`melee`
  - `02_HipDrawFire`（7）：`hip_draw`（含 108% 过拉越峰→100% 省力点回落）、`hip_hold`、`hip_letdown`、`hip_fire_full`、`hip_fire_quick`、`hip_fire_last`、`hip_cycle_demo`
  - `03_AimDrawFire`（7）：`ads_in`（32.5% 预张力）、`ads_idle`、`ads_out`、`ads_draw`、`ads_hold`、`ads_letdown`、`ads_cycle_demo`
  - `04_Movement`（4）：`sprint_in`、`sprint_loop`（3×循环）、`sprint_out`、`idle_empty`
- **关键量化指标**：
  - 54 根 V9 骨骼最大骨长误差：`0.00066%`
  - 全部 27 组状态接缝最大跳变：`0.0031 cm`（13 组 `0.0000 cm`）
  - 推弓左手（斜切人体工学握把逐 Z 层 SDF 优化）：最小表面 SDF `-0.0921 cm`，五指指尖 `+0.064 ~ +0.183 cm`，手部最高 `Z = 7.343 cm`（低于箭道 `9.07 cm` 留出 `1.73 cm` 净空）
  - 拉弦右手（真实 29 英寸贴腮拉距 `39.5 cm` + 三指地中海勾弦）：满拉食指距弦 `0.104 cm`、中指距弦 `0.091 cm`、掌心 X 净空 `+1.88 cm`；撒放新箭取箭与首装搭箭阶段箭尾实时锁附于右手拇指/食指指尖捏持点并平滑落弦
  - 同步 48kHz 立体声音轨：24 条，全部源自 GMA `2813902415` 原包 Bocek `.ogg` 机械与弦声

## 一键重建命令（Windows PowerShell）

```powershell
$Tool = "D:\FPS3D\FPSGAME\Tools\FrontierBow_ApexBocek_20261222"
$Blender = "E:\Program Files\Blender Foundation\Blender 5.1\blender.exe"

python "$Tool\ingest.py"
& $Blender -b --python-exit-code 1 --python "$Tool\prep_bow_models.py"
python "$Tool\optimize_grip.py"
python "$Tool\library.py"
python "$Tool\audio.py"
python "$Tool\verify_audit.py"
& $Blender -b --python-exit-code 1 --python "$Tool\master.py"
& $Blender -b --python-exit-code 1 --python "$Tool\film_blender.py"
python "$Tool\encode_review.py"
```
