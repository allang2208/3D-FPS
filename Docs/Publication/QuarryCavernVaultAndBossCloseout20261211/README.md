# 白崖深窟隐藏首领「共生心脏」、精英「刚被侵蚀的研究员」与「藏宝库」收尾发布归档（`QuarryCavernVaultAndBossCloseout20261211`）

本批公开 2026-12-10 至 2026-12-11 完成的三项白崖深窟核心内容、水平魔法阵优化、联机/Nanite 收尾审计、SKILL 沉淀与 SHA-256 退役清理（已按 `WORKFLOW.md §8` 严格隔离并行会话未发布改动，仅包含本轮范围）：

1. **隐藏首领「共生心脏（`ASymbioticHeartBoss` / `SK_SymbioticHeart`）」完整音画与水平魔法阵终版**
   - 8 分体全封口死亡碎裂（`SM_SymbioticHeart_Death_*`，2 LODs）、280 cm 追踪→前 0.25 s 锁点 3 波魔晶落石（`ASymbioticMeteorBarrage` + `ASymbioticCrystalMeteor`）、+30% 提速 2 步疾冲投技（`USymbioticHeartGrabComponent`）；
   - 专属母带战斗音效全接入：`S_SymbioticHeart_HeartResonance`（心脏共振附着播、打断/死亡淡出）、`S_SymbioticHeart_GrabAttack`（投技疾冲附着播），觉醒破石与死亡碎裂统一复用 `S_CrystalResearcher_ResonancePulse` 并补双端幂等守卫；
   - **水平魔法阵优化与联机平滑**：落石 280 cm 追踪/单体预警阵与共振 680 cm 范围阵/扩散冲击波全部开启 `SetUsingAbsoluteRotation(true)` + 严格世界水平 `FRotator::ZeroRotator`（`+12 / +14 / +16 cm`），客机落石追踪阵补 `VInterpTo(..., 18.f)` 平滑插值，在凹凸地牢地形上 1:1 准确呈现 2D 伤害边界。
2. **矿洞精英「刚被侵蚀的研究员（`AFreshlyCorruptedResearcher` / `SK_FreshlyCorruptedResearcher`）」与基类虚拟扩展钩子**
   - 复用天文台女研究员服装与蓝晶受控研究员晶石头部材质（`+0 MB` 额外贴图显存），73 骨 3 LOD 骨骼网格 + 25 体 19 约束混合物理资产 + 8 条 60fps 战斗动作重定向 + 游荡占位动作 `A_LostResearcher_WanderTwitch`；
   - `ABlueCrystalResearcher` 提供 11 个虚拟资源/刚体晶骨钩子，派生精英零代码复制完整继承三招战斗与平滑状态机，同步接入 F6 刷怪、`MonsterCoreStats`、`MonsterToughnessProfiles`、`MonsterCombatComponent`、`HolyLightTargets` 与 `monster-toughness.json`。
3. **白崖深窟秘密事件「藏宝库（`treasureVault` + `treasureVaultChest`）」V2 全封闭表皮裂隙与满地金币山作者工具链**
   - 严选 4 间纯喀斯特干区过渡房（`M9 / M10 / M11 / M19`，淘汰 `M1`），OpenVDB 深颈全封闭构造 + 后置换硬雕刻 `184×232 cm` 通行走廊（4 房 `63/63` 通行射线 0 阻挡 + `0/1,272` 漏空 BVH 硬门禁）；
   - 逐房原位切出同曲率同材质 `Vault_FissureSkin` 与体积化 `Vault_CollapsedSeal`，洞室内地形下沉 `-10 cm` 平盆防地板穿帮；
   - 2 Draw Calls 零浮空金币山（4,508 枚金币 RTX OptiX 烘焙 2K PBR + `M_CAV_GoldCoinPile_POM` 原生 BC5/线性灰度连线门禁 + 1,680 枚 12 边圆润 3D 立体金币 `SM_CAV_TreasureVault_HeroCoins` 开启 **无损 Nanite ON**），UE 5.8 GPU D3D12 实拍全通过，并清理 9.27 MB 废弃 `M1_Vault` 包；
   - 联机专项加固：修复锁定宝箱 `BeginPlay` 误判已开盖、光柱 `bShouldShowBeacon` 时序倒置、`lostResearcher` 客机游荡插值防覆写、`RoomCode` 复制回调与破壁 `Multicast/OnRep` 竞态（由于 `DungeonRandomEventNode / MineCavernDungeonGenerator` 在本地工作树中叠合了同周尚未推送的 `EerieMirror / SymbioticAltar / BoleteMushrooms` 等并行事件，本批公开其全部独立作者/导入/D3D12 质检工具脚本、SKILL 规范与资产索引，并保留本地已编译集成版与后续统一合入路径，严禁破坏远端 `origin/main` 编译完整性）。
4. **SKILL 沉淀与 SHA-256 退役清理**
   - 沉淀高价值工程经验至：
     - `skills/ue5-world-interaction/references/dungeon-random-event-pipeline.md`（§6 洞壁原生裂隙、深颈通行雕刻与 2 Draw Calls 金币山/UE 材质连线门禁）
     - `skills/ue5-multiplayer-netcode/references/dungeon-event-authority-and-profile-sync.md`（§5 光柱时序、锁定子宝箱、游荡 NPC 插值与破壁竞态）
     - `skills/_shared/ue5-monster-workflow/references/monster-ai.md`（凹凸地牢水平魔法阵、专属音频生命周期与零新增贴图精英派生工作流）
   - `cleanup-summary.json` 记录本轮同盘移入 `trash/QuarryCavernVaultAndBossCloseout20261211/`（D 盘 `16` 份 / `1.32 MB`）与 `F:/FPSGAMEData/trash/QuarryCavernVaultAndBossCloseout20261211/`（F 盘 `72` 份 / `167.94 MB`）共 **88 份 / 169.26 MB** 冗余日志、QA 截图、GIF、`.blend1` 备份与废弃 V1 产物（`sha256_mismatches=0`，已清 `5` 个空目录）。

> **构建与验证状态**：本机 `FPSGAMEEditor Win64 Development` 编链落盘 `UnrealEditor-FPSGAME.dll`（`2026-12-11 17:24:12`，`BUILD_EXIT=0`，`STALE=0/5`）；藏宝库 V2 经 4 房 `63/63` 通行 + `1,272` 射线零漏空 BVH 门禁、UE 5.8 导入（`29/29` 包，`0 errors`，`HeroCoins` Nanite ON，清理 `M1_Vault` 省 `9.27 MB`）及真机 GPU D3D12 实拍验证通过，且已由用户实机测试确认；共生心脏水平魔法阵与 5 项联机收尾加固已完成增量编译待最终实机复测（`runtime_tested=false`）。

---

## 本机资产与恢复边界（不随公开源码推送）

- 正式 UE 二进制资产遵循 `Docs/AssetSetup.md` 与 `WORKFLOW.md §5` 保留于本机 F 盘 `Content`：
  - `/Game/Monsters/MineZombies/SymbioticHeart/`（45 包：4 LOD `SK_SymbioticHeart`、12×60fps 动作、8 分体死亡碎块、落石/碎岩、材质、贴图、专属音效 `S_SymbioticHeart_{HeartResonance,GrabAttack}`）
  - `/Game/Monsters/MineZombies/FreshlyCorruptedResearcher/`（12 包：3 LOD `SK_FreshlyCorruptedResearcher`、25 体 PA、8 条战斗动作 + `A_LostResearcher_WanderTwitch`）
  - `/Game/ForestPathStudy/VillageRegion/QuarryCavern/TreasureVault/`（29 包：4×2K 流式金币贴图、2 套 SM6 材质、`GoldCoinMound` 3 LOD、`HeroCoins` 无损 Nanite、3 块崩岩、4 房 `M9/M10/M11/M19` `Shell / Terrain / FissureSkin / CollapsedSeal`）
- 可编辑源资产（Blender 母版、V2 FBX、2K 贴图、48kHz WAV 母带与导入回执）完整保留于 `F:/FPSGAMEData/ArtProduction/SourceAssets/`。
- 逐文件 SHA-256 退役清理清单与保留的 QA JSON 回执位于 `F:/FPSGAMEData/ArtProduction/StorageLayout/QuarryCavernVaultAndBossCloseout20261211/`；NAS 版本待备份。
