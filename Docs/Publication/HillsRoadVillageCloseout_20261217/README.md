# 丘陵道路升级与村庄全境封锁 3A 翻新收尾 · 2026-12-17

本批归口 **7 轮连续交付与全景收尾加固**（`RoadVerge-R58` 道路方案 A+B 与无直切接缝着色器、`VillageDivisionUpgrade-R1` 全村 43 套外景母材雨湿与城墙/矮墙 v3.2 锁相浮雕及墙脚接地、`VillageLayoutV2-R2-AAA` + 酒馆 R2 性能深优、`VillageSixFixes-R1` 6 项精修与主神空间靶子同步、`VillageOptP012` 188 张贴图瘦身 `-2,238.6 MiB` + 17 骨模 4-LOD + 5 旧模 3A 翻新、`VillageOutdoorSupplyAndRoundOpt-R1` 露天工具物资箱 1:1 拼装与 15 模型回退减负、`VillageAB-R1` 全村路灯 `5→1` 3A Nanite 化/5 旧模翻新/双柱跨街挂旗/告示板/4 店微叙事/25 处叙事贴花，以及 `CloseoutAudit-R1` 11 项 P0 联机/打包/资产加固）。

日常制作根为 `D:/FPS3D/FPSGAME`，正式 `Content/` 联接至 `F:/FPSGAMEData/Content/`。Git 仅收录本批源码、配置、着色器、作者与导入脚本、发布回执摘要及沉淀技能，不分发 UE 二进制（`.uasset`/`.umap`）、贴图/模型原件、工作宿主、日志或实拍截图。

## 交付与恢复路径

- **正式 UE 资产包（F 盘 `F:/FPSGAMEData/Content/`，NAS 待备份，单独克隆仓库不能恢复二进制资产）**：
  - `/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58`（半埋碎石集群 01/03/05 全开 Nanite、苔石路缘石与丘陵校准 3-LOD 零 WPO 杂草）
  - `/Game/WorldGeneration/TemperateHills/VillageWallV32`（`M_VillageWall_V32Relief` 立面城墙/低墙/院墙锁相浮雕母材与 3 实例）
  - `/Game/WorldGeneration/TemperateHills/VillageDivisionV2`（12 件 3A Nanite 模块化道具含 `SM_VDV2_RoadLampPost`、`SM_VDV2_OutdoorSupplyCrateStack`、`SM_VDV2_OverheadPennant_8m`、`SM_VDV2_VillageNoticeBoard`、`M_VDV2_AAA_Surface` 2K PBR 库、`M_VDV2_GroundNarrativeDecal` / `M_VDV2_WallStainDecal`）
  - 原地 3A Nanite 翻新与优化资产：`/Game/Props/PracticeTarget20261002/SM_PracticeTarget`（同步主神空间 `AFPSPracticeTarget`）、`SM_CarpenterWashBarrel`、`SM_Stable_HayCrib`、`SM_MillHayA/B`、`SM_TradeWaypost`、`SM_Gunshop_{PowderKegs,ShippingCrate}_R3`、`SM_Gunshop_WaitingBench_R2`、`SM_HL_{FirewoodStack,ChoppingBlock,LogBench}`、`SM_SmithWheelAndCases`、4 件复用掩体（`SM_CAV_M16_SandbagPile/Stack/StackTall` + `SM_MillBarrow` 回退/Chaos 碰撞压降 `-88.7%`）、188 张贴图 `MaxTextureSize` 瘦身及 17 套驻村 NPC/PCG 树 4-LOD 骨骼网格。
- **F 盘保留的可编辑制作源与正式回执**：
  - 制作源：`F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/{RoadVerge-R58,VillageWallV32,VillageDivisionV2,VillageOptP012,VillageAB_R1}/`
  - 道路改前备份与一键回退：`F:/FPSGAMEData/ArtProduction/HillsForestPath/RoadVerge-R58/{Before,Before_Phase2_AB,rollback_road_verge_r58.py,rollback_road_verge_r58_phase2.py,published.json,import-receipt.json,road-verge-r58-audit.json}`
  - 村庄各批回执与全量 `-NullRHI` 实读报告：`F:/FPSGAMEData/ArtProduction/HillsForestPath/{VillageDivisionUpgrade-R1,VillageLayoutV2-R1,VillageOptP012,VillageAB_R1}/*receipt*.json`、`VillageAB_R1/closeout_audit_full.json`、`VillageAB_R1/closeout_p0_asset_fixes.json`。
- **编译与验证边界**：
  - 本机完整宿主编链 `FPSGAMEEditor Win64 Development`：`BUILD_EXIT=0`、`STALE=0`，落盘 `Binaries/Win64/UnrealEditor-FPSGAME.dll`（`2026-12-17 23:55:00`，`85,226,496 B`）。
  - 77 静态网格 + 17 骨骼网格（全 4-LOD）+ 100 贴图（`texture_issues=0`）+ `AVillageRoadLamp` CDO（2 组件）均已通过 UE 5.8 `-NullRHI` 真实落盘回读（`VERIFY_EXIT=0`）。
  - `runtime_tested=false`（按工程规则未启动交互式 UE/PIE，联机双端实机跑图与昼夜/魔晶断电由用户实机验证）。
- **宿主胶水边界（零并行污染）**：
  - `TemperateHillsWorld.h`、`TemperateHillsStreaming.cpp`、`ForestVillage.cpp`、`ForestVillageEntry.cpp` 与 `HillsTavernSite.cpp` 中的 `BindStreamedVillageBuildings` 分步流送段依赖尚未推送至 `origin/main` 的并行 `HillsLoadingOpt20261206` 宿主底座；本批将纯本轮 C++ 实现（`VillageDivisionDressing.{h,cpp}`、`VillageWallRootDressing.{h,cpp}`、`VillageRoadLamp.cpp`、`HillsTavernSite.{h,cpp}` 酒馆 R2 性能段）精确推送至 `origin/main`，宿主接入挂点与 SHA-256 记录在 [Integration/host-integration-manifest.json](Integration/host-integration-manifest.json)。

## 清退归档与技能沉淀

- **同盘归档（`sha256_mismatches=0`，零触碰正式 `Content/`）**：详见 [cleanup-summary.json](cleanup-summary.json)，逐文件恢复清单（含 158 条安全卸载的 Stage 目录联接与硬链接数/SHA-256）保存在隔离目录之外：`F:/FPSGAMEData/ArtProduction/StorageLayout/HillsRoadVillageCloseout_20261217/cleanup-manifest.json`。D 盘归档位于 `trash/HillsRoadVillageCloseout_20261217/`，F 盘归档位于 `F:/FPSGAMEData/trash/HillsRoadVillageCloseout_20261217/`（共 `3,835` 文件 / `1,949.87 MiB`，含 5 套实拍检验截图目录 `363.78 MiB`、已发布道路 `Stage` 与私有 DDC `1,561.26 MiB`、中间日志/探针、V1 废案与 `.blend1` 自动备份）。
- **沉淀的 3 项项目 SKILL**：
  - 户外地编与村庄接地：[hills-road-verge-and-village-division-standard.md](../../../skills/ue5-landscape-authoring/references/hills-road-verge-and-village-division-standard.md)（索引自 [ue5-landscape-authoring](../../../skills/ue5-landscape-authoring/SKILL.md)）
  - v3.2 立面围墙/院墙扩展：[vertical-wall-v32-application.md](../../../skills/ue5-hard-surface-relief-v32/references/vertical-wall-v32-application.md)（索引自 [ue5-hard-surface-relief-v32](../../../skills/ue5-hard-surface-relief-v32/SKILL.md)）
  - 收尾自检联机/物理/软路径门禁：[procedural-scene-readback.md](../../../skills/fpsgame-task-closeout-audit/references/procedural-scene-readback.md)（第 6–9 条）
