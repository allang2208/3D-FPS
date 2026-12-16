# HedgeMazeHiddenPassageAndRootseerCloseout20261216 发布与归档清单

- **批次标识**：`HedgeMazeHiddenPassageAndRootseerCloseout20261216`（日期：`2026-12-16`）
- **发布范围**：
  1. 树篱迷宫专属随机事件 #1「隐藏通道（`hiddenPassage` V1–V6.1）」全套架构/石拱/贴合树篱围墙/《伪全知之书》/T1~T10 概率模型/眼球道具与工具脚本 + 桌面事件 Excel 新增 `08 树篱迷宫`；
  2. LORD 首领级新怪「魔眼菌丝树精（`ARootseerLordMonster` V1–V10）」全 5 技能体系、主神空间 AI 寻路适配、腰部同频抖动与技能五 3 变体荆棘/贴地网/UV1 根笼；
  3. 矿洞全复用「方案 C V2 原生 Chaos 衰减式 SLERP 肌张力写实布娃娃（`MinerRagdollSchemeC_V2`）」；
  4. 世界交互卡片实时物理像素 DPI 宿主（`UColdSteelPhysicalScaleHost`）；
  5. 本轮 14 项 P0 联机/专服/性能收尾加固、1 套新建标准工作流 SKILL（`ue5-dungeon-random-event-workflow` 含 UI 与标准文案规格）+ 4 项既有 SKILL 沉淀，以及 291 个冗余/检测截图/旧草稿/日志文件的 SHA-256 零误差归档（`459.22 MiB`）。
- **编译与验证状态**：
  - `FPSGAMEEditor Win64 Development`：`BUILD_EXIT=0`（`74.62 s`），写入 `Binaries/Win64/UnrealEditor-FPSGAME.dll`（`2026-12-16 13:33:41`，`83,441,664 B`，本轮 18 份收尾修改源码 `STALE=0`）。
  - UE 5.8 `-NullRHI` 全量冷读资产审计（31 份网格 + 26 套材质 + 52 张贴图）：`issues = []`（7 套大/中型不透明壳体全部 `Nanite=ON` + `explicit_tangents=True` + 解析 KBox；3 套 v3.2 POM 地面合规 Non-Nanite；5 件可动/小道具与树精 16 份骨骼/WPO/残骸/VFX 全部合规多级 LOD；52 张贴图 `NeverStream=0 / VT=0 / TC_GRAYSCALE=0`）。
  - 历史无头 D3D12 实拍与回归：隐藏通道 V6.1 6 视角石拱 `UE_EXIT=0`、树精 V10 12 帧定量断言 `UE5_V10_2_EXIT=0`、矿洞布娃娃 23 项 `-NullRHI` 回归 `MineMonsterDeathAudit` `23/23 PASS`。
  - `runtime_tested=false`（未启动交互式 UE/PIE；NAS 版本待纳入备份）。

---

## 本次公开推送核心内容（`origin/main` 精确路径）

- **魔眼菌丝树精（`ARootseerLordMonster` V10 全 5 技能 + 联机/专服收尾加固）**：
  - `Source/FPSGAME/Monsters/RootseerLordMonster.{h,cpp}`
  - `Source/FPSGAME/Monsters/RootseerLordAnimInstance.{h,cpp}`
  - `Source/FPSGAME/Monsters/RootseerLordDeathFX.{h,cpp}`
  - `Source/FPSGAME/Monsters/RootseerLordLaserAttack.cpp`
  - `Source/FPSGAME/Monsters/RootseerSporeDomain.h` · `Source/FPSGAME/Monsters/RootseerLordSporeDomain.cpp`
  - `Source/FPSGAME/Monsters/RootseerSummonedEye.{h,cpp}`
  - `Source/FPSGAME/Monsters/RootseerRootEntangle.{h,cpp}`
  - 手术合入接入点：`DevelopmentSpawnComponent.cpp`（刷怪条目 + `ClearSpawned` 清理 + `ShouldUpdateNavAgentWithOwnersCollision` 寻路绑定）、`MonsterCoreStats.cpp`、`MonsterToughnessProfiles.cpp`、`MonsterTraits.cpp`、`ColdSteelNpcDialogueTheme.cpp`（「魔眼菌丝树精」红名高亮）
- **方案 C V2 写实布娃娃与专服/客机预算加固**：
  - `Source/FPSGAME/Monsters/MonsterRagdollPhysics.{h,cpp}`
  - `Source/FPSGAME/Monsters/HumanoidKnockdownComponent.{h,cpp}`
  - `Source/FPSGAME/Monsters/MonsterCorpseRagdollComponent.{h,cpp}`
  - `Source/FPSGAME/Monsters/MinerZombiePhysics.cpp`
  - `Source/FPSGAME/Monsters/BlueCrystalResearcher.h`
  - 手术合入方案 C V2 块（不含并行会话无关改动）：`MinerZombie.{h,cpp}`、`BlueCrystalResearcher.cpp`、`BlueCrystalKnight.{h,cpp}`、`GantryWinchJuggernautBoss.{h,cpp}`
- **隐藏通道 / 眼球道具 / 交互卡片 DPI 宿主**：
  - `Source/FPSGAME/Dungeons/DungeonEventPoolRouter.{h,cpp}`（手术合入 `EDungeonEventScope::HedgeMaze`、`hiddenPassage`、`pseudoOmniscienceBook`）
  - `Source/FPSGAME/UI/ColdSteelPickupConsumable.cpp`（手术合入 `horrific_eyeball` 掉落模型映射）
  - `Source/FPSGAME/UI/ColdSteelPhysicalScaleHost.{h,cpp}`（实时物理像素 DPI 抵消容器）
- **数据、配置与制作工具**：
  - `Config/DefaultGame.ini`（手术合入 `/Game/Monsters/RootseerLord` AlwaysCook）
  - `Content/ColdSteelData/items.json`（手术合入 `horrific_eyeball`）
  - `Content/ColdSteelData/hedgemaze_catalog.json`（手术合入 `hidden_passage_hedge_surround_wall`）
  - `Content/ColdSteelData/monster-toughness.json`（手术合入 `rootseer_lord`）
  - `Tools/WorldGeneration/HedgeMaze/HiddenPassage/`（12 个活跃建模/烘焙/导入/Excel 脚本）
  - `Tools/Monsters/RootseerLord/`（11 个活跃绑骨/残骸/VFX/V7.3 魔眼/V10 根系脚本 + `RootEntangleSigil.hlsl`）
  - `SourceAssets/RootseerLord/README.md` · `SourceAssets/HedgeMaze/README.md`（手术合入隐藏通道段落）
  - `Docs/Production/README.md`（仅精确更新本轮 3 个功能条目）
  - `Docs/Publication/HedgeMazeHiddenPassageAndRootseerCloseout20261216/{README.md,cleanup-summary.json}`
- **新建与沉淀 SKILL（5 项）**：
  - **新建**：`skills/ue5-dungeon-random-event-workflow/SKILL.md` + `skills/_shared/ue5-dungeon-random-event-workflow/{SKILL.md,references/event-dialogue-ui-copy-spec.md}` + `AGENTS.md` 路由登记
  - **沉淀**：`skills/ue5-monster-workflow/{SKILL.md,references/rootseer-phase2-rooted-boss-and-scheme-c-ragdoll.md}`
  - **沉淀**：`skills/ue5-pcg-building/{SKILL.md,references/gothic-vault-arches-and-contour-portals.md}`
  - **沉淀**：`skills/ue5-multiplayer-netcode/SKILL.md`（规则第 44 条，精确合入 `origin/main` 规则基线）
  - **沉淀**：`skills/ue5-ui-umg-slate/SKILL.md`（关联物理像素交互卡片与地牢随机事件 UI/文案规格）

---

## 本机已编译生效、待上游前置合入 `origin/main` 后同步的耦合改动

为避免向公开 `origin/main` 引入尚未推送的并行会话前置依赖（导致远端断 `#include` 或夹带他人未发布工作），以下本机已完成编译落盘（`UnrealEditor-FPSGAME.dll` `2026-12-16 13:33:41`）的增量改动保留在本机工作区，待对应前置模块推送后随主线合入：
- `HedgeMazeDungeonGenerator.{h,cpp}` / `HedgeMazeProgressionSubsystem.{h,cpp}` / `MineCavernRewardChest.{h,cpp}`（依赖尚未入 `origin/main` 的 `MineCavernRewardChest`、`EquipmentPlans.h`、`CommitChestGroundDrops` 及并行 `PlanA` 庭院模块）
- `DungeonRandomEventNode.{h,cpp}`（`hiddenPassage` / `pseudoOmniscienceBook` / T6~T10 与约 4,500 行未推送矿洞事件 #8–#15 交织）
- `ColdSteelStatusModel.h` / `ColdSteelProfilePawn.cpp` / `DungeonRoomSubsystem.cpp`（离牢眼球落地调用未入 `origin/main` 的 `PostBannerNotice` 与 `ClientCloseKeepsakeDialogue`）
- `MonsterPreloadRegistry.cpp`（引用未入 `origin/main` 的 `MimicSpriteBoss.h` / `ChestSerpentElite.h`）
- `ColdSteelHUDInteractHint.cpp` / `ColdSteelInteractCardAuditCommandlet.{h,cpp}`（依赖未入 `origin/main` 的 `ColdSteelHUDInteractHint` 拆分与 `VillageWarehouseKeeper.h` / `EquipmentPlans.h`）

---

## 本机资产依赖与归档恢复位置（不随公开源码提交）

- **正式 UE 5.8 包（F 盘 `Content/`）**：
  - `/Game/Dungeons/HedgeMaze/HiddenPassage/{Meshes/*(15),Materials/*(11),Textures/*(39)}`
  - `/Game/Monsters/RootseerLord/{SK_RootseerLord,Animations/*(7),Meshes/*(6),DeathDebris/*(7),VFX/*(2),Materials/*(15),Textures/*(13)}`
  - 背包图标：`Content/ColdSteelData/Icons/horrific_eyeball.png`
  - 桌面/工作区事件总表：`C:/Users/allan/Desktop/矿洞随机事件_判定与奖励模型_20261211.xlsx`（含新增 `08 树篱迷宫`）与镜像 `D:/FPS3D/Work/MineEventTuning20261211/矿洞随机事件_判定与奖励模型_20261211.xlsx`
- **保留的可编辑源与回执（D/F 盘本机）**：
  - 隐藏通道源：`F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/HiddenPassage/`（原 GLB、全部活跃 `.blend`、15 份 FBX、全套 PBR 源）+ `F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-HiddenPassage/{ue5_hidden_passage_import_receipt.json,ExcelBackups/,Before_EventModel_20261215.xlsx}`
  - 魔眼菌丝树精源：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord/`（原 GLB、3 份活跃 Master/V7/V10 `.blend`、全套动画/骨架/残骸/V10 FBX、13 张 PBR 源）+ `F:/FPSGAMEData/ArtProduction/RootseerLord/{V1..V10}/*_receipt.json`
- **已归档冗余/检测截图/旧草稿/日志（SHA-256 零误差校验）**：
  - 共 **`291`** 个文件（**`459.22 MiB`**，`sha256_mismatches = 0`，移除 `36` 个空目录），零触碰其他并行会话文件。
  - D 盘归档目录：`D:/FPS3D/FPSGAME/trash/HedgeMazeHiddenPassageAndRootseerCloseout20261216/`（`47` 文件 / `10.73 MiB`）
  - F 盘归档目录：`F:/FPSGAMEData/trash/HedgeMazeHiddenPassageAndRootseerCloseout20261216/`（`244` 文件 / `448.48 MiB`）
  - 逐文件完整 SHA-256 恢复清单（存于隔离目录外）：`F:/FPSGAMEData/ArtProduction/StorageLayout/HedgeMazeHiddenPassageAndRootseerCloseout20261216/cleanup-manifest.json`
  - 随仓摘要：[cleanup-summary.json](cleanup-summary.json)
