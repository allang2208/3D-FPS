# 沙漠之鹰「金色子弹 Golden bullet」与手枪/步枪改造专项收尾发布记录（2026-12-28）

本批为 2026-12-26 至 2026-12-28 **7 项武器/改造件专项交付、收尾全景审计 9 项 P0 联机/性能加固、跨盘可逆归档至 `trash/` 与 SKILL 知识沉淀** 的正式发布记录。严格遵循 `FPSGAME/WORKFLOW.md §4.1 / §7 / §8`，基于 `origin/main` 通过独立隔离临时索引精确重放本批改动并推送，不夹带并行会话未发布内容，不提交任何 UE `.uasset`、Blender/FBX 模型、贴图、音频或审片截图。

## 1. 本批核心交付（7 项主交付 + 9 项收尾 P0 加固）

1. **全 6 系步枪（含传说枪身）大弹鼓直插零穿模修复 × G18 + VEX-30M 装备栏图标异物根治**（`M4A1DrumAndBoltSlapFix_20261226` / `PlanA_M16QBZASH12SlapFix_20261226`）：
   - 修复 46 条直插步枪大弹鼓换弹轨迹误用 AK rock-and-lock 倾角导致的弹井/护壳穿模，并将 `M4A1MW19Assets.h` / `AKMMW19Assets.h` `KnockoutDrumRelativeTransform` 校准至 `f45` `0.0000 mm` 零差交接；
   - 修复 `UColdSteelWeaponIcons` 复用角色 Rig 切枪未清 `ASH12Eclipse` / `M4EnergyAccelerator` / `X13Reserve` 残件导致的 G18 图标浮空异物问题；
   - （注：同期空仓拍枪节奏后续已由 `49dfac6fd` 的 `MW19BoltSlapR8Restore_20261226` 统一还原为原味 MW19 R8，同时完整保留本批大弹鼓直插零穿模。）
2. **全 6 款手枪专属改造枪口 4K PBR 硬表面 CAD 升级**（`PistolExclusiveMuzzles_20261226`）：
   - 覆盖 `RSh-12`（大口径制退器 / 大口径重消音器）、`Pit Viper 2011`（SI 补偿器）、`Dan Wesson 715`（3 款枪口），全部基于实测宿主骨架坐标零错位衔接，Non-Nanite 4-LOD、`0` 碰撞、原生 `WeaponWetness`。
3. **全 4 把手枪专属客制化握把防滑纹 3D CAD 贴面重塑**（`PistolGripSurfaces_20261226`）：
   - 覆盖 `M1911`、`G18`、`Pit Viper 2011`、`RSh-12`（原厂/加重/快拔），上下边水平 `0.000°`、左右边严格平行握把真实斜率，13 套 4K Embree PBR + Non-Nanite 4-LOD + `0` 碰撞 + 原生 `WeaponWetness`。
4. **沙漠之鹰 `.50 AE` 全 6 槽通用半自动手枪改造系统接入与后坐力闭环**（`DesertEagleGunsmith_20261227`）：
   - 12 套毫米级实测贴合通用改造网格 + 专属 17.5° 共形 4K PBR 防滑纹 + 6 张图标，全链路接入 `DesertEagleAssets.h` / `CommonHK416Parts.h` / `PanoramicRedDotAssets.h` / `MuzzleBrakeAssets.h` / `SuppressorAssets.h` / `RedLaserSeats.inl` 与 `gunsmith.json`，并核验减后坐力改造件同步联动枪口上跳与准星回弹。
5. **全枪械改造件与 15 把传说枪身原生雨湿全量覆盖**（`WeaponWetnessCoverage_20261227`）：
   - 181 份不透明武器母材 100% 原生注入 `WeaponWetness`（`0` 额外贴图采样器、保留全部传说动态 MID），补齐沙漠之鹰制退器文案并通过 `validate_modification_copy_standard.py` 零违规校验。
6. **沙漠之鹰首款传说枪身改造「金色子弹 Golden bullet」**（`DesertEagleSovereignPyre_20261227` · `SOVEREIGN PYRE V3-Pro R9`）：
   - **V3-Pro R9 精雕与零失真减面**：全下机匣改用实机 `BVHTree` 实心内嵌 `45°` CNC 嵌金倒角（`embed ≥ 1.85 mm`、`proud ≤ 0.28 mm`、`max_float_gap_mm = 0.0`），R7 原厂/Ferro 同轴三阶沉孔瑞士钟表紧固件，R8 零失真 `WeightedNormal` 减面使枪身由 `221,490 → 84,480` tris（`-61.9%`，持平原厂 `75,866` tris），3 套 V10 骨架（单持 `124,408` / 双持 R `102,989` / L `102,992` tris，4-LOD，`90/8/8` Morphs）+ 5 件纯加法 VFX 静态网格（`8–1,344` tris）。
   - **「金色子弹」连招玩法与后台满弹闭环**：常驻子弹伤害 `+50%`；末发嵌入目标触发头顶金色准星与持续浮动粒子，6 s 内目标承受任意来源攻击每次叠加 `+10%` 利息倍率，到期或切回沙鹰换弹完毕瞬间引爆金色光柱与四散粒子造成真实伤害，结算后自动将沙鹰当前弹容补满并跳过换弹（切枪收起亦生效）。
7. **收尾全景审计 9 项 P0 联机/性能/资产加固**（`fpsgame-task-closeout-audit`）：
   - UE 5.8 `-NullRHI` 全量冷启核验 24 StaticMesh + 3 SkeletalMesh + 38 Material + 46 Texture 全绿（`closeout_asset_audit.json`）；
   - 修复目标侧清空 `ServerMarks` 遗漏 `NotifyAllShootersSummary` 导致射手 HUD/自发光/120 Hz Tick 泄漏、单/双持末发强制自动换弹打断 6 s 连招、远端 3D 音效缺 `USoundAttenuation`、`GetPlayerCameraManager(0)` 多人视角错位、瞬态 VFX 三重专服/渲染旗标/`WeaponTransientFX` 漏标、核心 MID 脏缓存与事件驱动 `AdsDim`、远端 `OnRep_HudState` 漏广播 `OnChanged`，以及 `DanWesson715FittedParts.cpp` / `RSH12HeavyGrip.cpp` 幂等关闭 HWRT/DF/GI/`CullDistance=4500 cm`。

## 2. 冗余清理与可逆归档

- 本批共将 **949 份**（`1,302,666,573 B` / `1,242.32 MiB`）冗余、分阶段制品、烘焙中间通道、重复/原始图标、`.blend1`、一次性诊断与审片截图/脚本及对话临时 `.f32` 动画转储移入 `trash/`（`skipped_count=0`，100% 移前/移后 SHA-256 校验通过）：
  - `F:/FPSGAMEData/trash/DesertEagleGoldenBulletAndPistolModsCloseout_20261228/`：`411` 文件，`1,034,743,430 B`（`986.81 MiB`，同盘隔离，不计 F 盘释放量）
  - `D:/FPS3D/FPSGAME/trash/DesertEagleGoldenBulletAndPistolModsCloseout_20261228/`：`183` 文件，`99,452,052 B`（`94.84 MiB`，同盘隔离，不计 D 盘释放量）
  - `C:` 对话 scratch 迁入 `D:/FPS3D/FPSGAME/trash/DesertEagleGoldenBulletAndPistolModsCloseout_20261228/C_Scratch/`：`355` 文件，`168,471,091 B`（`160.67 MiB`，**C 盘实际净释放 `160.67 MiB`**）
- 并行会话正在生成的 `DesertEagleSovereignPyre_20261227/Audio/` 与 `step9a`/`step9b` 音频脚本均 100% 保护留原位未动；全部终稿可编辑 `.blend`、R9 FBX、UE 4K `BaseColor/NormalDX/ORM` 贴图、5 件 VFX FBX、`RefExport`/`RefTruth/host_*`、`Before/` SHA-256 恢复备份与回执均完整保留。
- 汇总见 [retired-summary.json](retired-summary.json)，逐文件 SHA-256 清单存于隔离区外 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleGoldenBulletAndPistolModsCloseout_20261228/retired.json`。

## 3. SKILL 沉淀与验证状态

- 新增 [de50-golden-bullet-and-pistol-cad-contracts.md](../../../skills/ue5-weapon-workflow/references/de50-golden-bullet-and-pistol-cad-contracts.md)，并更新 [skills/ue5-weapon-workflow/SKILL.md](../../../skills/ue5-weapon-workflow/SKILL.md)、[cad-geometry-and-ao-baking.md](../../../skills/_shared/ue5-weapon-cad-relief-workflow/references/cad-geometry-and-ao-baking.md) 与 [closeout-audit-checklist.md](../../../skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md)。
- 本机 `FPSGAMEEditor Win64 Development` 编链零报错（`BUILD_EXIT=0`，`UnrealEditor-FPSGAME.dll` `2026-12-28 18:58:59`，`98,142,208 B`，`OUR_STALE_COUNT=0`）；改造文案校验 `validate_modification_copy_standard.py` `violations=0`；`runtime_tested=false`（未主动启动交互式 UE 或多人 PIE）。
- 本机拆分共享宿主源码钩子与本地二进制资产依赖清单详见 [Integration/order.json](Integration/order.json)。
