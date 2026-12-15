# HedgeMazeCloseout20261215 发布与归档清单

- **批次标识**：`HedgeMazeCloseout20261215`（日期：`2026-12-15`）
- **发布范围**：树篱迷宫地牢（`L_HedgeMaze_Subject`）V6–V18.1 全链路交付 + 收尾 P0 联机/Cook/性能加固 + 3 项 SKILL 沉淀 + 一次性/检测截图/旧稿归档。
- **编译与验证状态**：
  - `FPSGAMEEditor Win64 Development`：`BUILD_P0_EXIT=0`（`61.16 s`），写入 `Binaries/Win64/UnrealEditor-FPSGAME.dll`（`2026-12-15 09:44:25`，`STALE=0`）。
  - UE 5.8 `-NullRHI` 落盘复检（`APPLY_P0_UASSETS_EXIT=0` + `REAUDIT_P0_UASSETS_EXIT=0`）：`71` 活跃网格 `REMAINING_SINGLE_LOD_GT1K=0`、`POM_NANITE_VIOLATIONS=0`、`149/149` 贴图 `issues=0`、`L_HedgeMaze_Subject` `14` 灯 `0` 阴影且 `52` 小件 `small_rt=0 / small_df=0`。
  - V18.1 无头 D3D12 9 机位实拍：`D3D12_V181_EXIT=0`（`9/9 shots >240=0.000%`、`steel_brazier=0`、`shadow_casting_point_lights=0`、`ground_rising_gates=36`、`garden_soil_beds=376`）。
  - `runtime_tested=false`（未启动交互式 UE/PIE；NAS 版本待纳入备份）。

---

## 本次公开推送核心内容（`origin/main` 精确路径）

- **C++ 核心与联机加固**：
  - `Source/FPSGAME/Dungeons/HedgeMazeCampController.{h,cpp}`（入场营地控制器、随机女神像、瞬态工作台与篝火、DS 底座禁影）
  - `Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.{h,cpp}`（320 cm 三路互通矩形迷宫、强制走廊、V18 土壤苗圃/石钵活火、`RepLockedEncounterRooms` 战斗锁定复制、`IsLocalController()` 视点、无突闪 `MaxDrawDistance=4800 / FadeRange=800` 休眠灯与 Niagara VFX 渲染隔离）
  - `Source/FPSGAME/Dungeons/HedgeMazeProgressionSubsystem.{h,cpp}`（左上角任务追踪与 `IsLocalController()` 绑定）
  - `Source/FPSGAME/Dungeons/MineCavernPortcullisGate.{h,cpp}`（`bNetGroundRisingStyle` 地下升降哥特铁栅融合藤拱，默认 `false` 100% 兼容矿洞与地下室）
  - `Source/FPSGAME/UI/ColdSteelDungeonMap.{h,cpp}`（`bHedgeMazeMode` 物理轮廓地图与战争迷雾）
  - `Source/FPSGAME/FPSUDSHillsAtmosphere.cpp`（精确手术合入 `GHedgeMazeDarkAtmosphere` / `bHedgeMazeMap` 暗黑丘陵天空与低洼地雾，不含并行会话分支改动）
- **数据、配置与制作工具**：
  - `Content/ColdSteelData/hedgemaze_catalog.json`
  - `Config/DefaultGame.ini`（精确手术合入 `L_HedgeMaze_Subject`、`ShrineV2_20260927`、`Building/Workbench` 与 `/Game/Dungeons/HedgeMaze` Cook 白名单）
  - `Tools/WorldGeneration/HedgeMaze/`（全部活跃 V6–V18 + Theme01 + P0 收尾脚本，不含并行会话 `HiddenPassage/`）
  - `SourceAssets/HedgeMaze/README.md`
  - `Docs/Production/README.md`（仅精确更新树篱迷宫条目）
  - `Docs/Publication/HedgeMazeCloseout20261215/{README.md,cleanup-summary.json}`
- **沉淀 SKILL（3 项）**：
  - `skills/ue5-pcg-building/references/braided-orthogonal-dungeon-and-hedge-walls.md` + `skills/ue5-pcg-building/SKILL.md`
  - `skills/asset-model-workflow/references/meshy-multiview-prop-splitting-and-variants.md` + `skills/asset-model-workflow/SKILL.md`
  - `skills/ue5-multiplayer-netcode/SKILL.md`（规则第 41 条；精确手术合入 `origin/main` 对应规则基线）

---

## 本机资产依赖与归档恢复位置（不随公开源码提交）

- **正式 UE 5.8 包（F 盘 `Content/`）**：
  - `/Game/GameMaps/Design/L_HedgeMaze_Subject`
  - `/Game/Dungeons/HedgeMaze/{Materials,Textures,MeshesV6..MeshesV13,MeshesV18,MeshesTheme01}/*`
- **保留的可编辑源与回执（D/F 盘本机）**：
  - `F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/{Fab,FabV3,FabV7,PreparedTextures*,MeshesV6..MeshesV18,MeshyTheme01,V6_AIRelief,V8_GothicStone_V32,V9_Refinement,V10_DenseVineAndCampWood,V11_ConceptVineArch}/`
  - `D:/FPS3D/FPSGAME/Work/HedgeMazeCamp/{v18_ue_import_receipt,v18_d3d12_audit,closeout_p0_uasset_receipt,closeout_uasset_audit}.json` + 5 份 Theme #1 生产脚本 + 2 份验收脚本
- **已归档冗余/检测截图/旧稿（SHA-256 零误差校验）**：
  - 共 `459` 个文件（`444.54 MB`，`sha256_mismatches = 0`，移除 `36` 空目录），零触碰并行会话 `HiddenPassage` 文件。
  - D 盘归档目录：`D:/FPS3D/FPSGAME/trash/HedgeMazeCloseout-20261215/`（`153` 文件 / `37.42 MB`）
  - F 盘归档目录：`F:/FPSGAMEData/trash/HedgeMazeCloseout-20261215/`（`306` 文件 / `407.12 MB`）
  - 逐文件完整 SHA-256 恢复清单（存于隔离目录外）：`F:/FPSGAMEData/ArtProduction/StorageLayout/HedgeMazeCloseout-20261215/cleanup-manifest.json`
  - 随仓摘要：[cleanup-summary.json](cleanup-summary.json)
