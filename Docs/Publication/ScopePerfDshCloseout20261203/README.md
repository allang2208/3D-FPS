# ScopePerfDshCloseout20261203 收尾发布说明（2026-12-03）

## 1. 发布范围（仅源码、配置数据、工具与技能文档，零二进制资产）

- **DSH 桌面端协同工作流与自动化脚本（`Tools/DshDelegate/`、`skills/dsh-delegate-workflow/`）**：
  - 沉淀 8 份确定性出包/事实提取/校验/安全合入脚本（`extract_gunsmith_stat_facts.py`、`prepare_dsh_handoff.py`、`validate_pack.py`、`validate_artifact.py`、`validate_gunsmith_copy_v2.py`、`validate_gunsmith_stat_audit.py`、`validate_gunsmith_rebalance_r2.py`、`promote_staged.py`）及改枪文案 V2 规范（`Docs/UI/gunsmith-copy-standard-v2-20261202.md`）。
  - 新增 `skills/_shared/dsh-delegate-workflow/SKILL.md`（含 R2 数值调参与大范围数据审计实战四阶段流程、L2 精修四检查、C++ 硬编码耦合排查及合入后 `trash/` 清理规则）与工程镜像 `skills/dsh-delegate-workflow/SKILL.md`，在 `AGENTS.md` 注册分流入口，并在 `.gitignore` 忽略 `/Work/DshDelegate/`。
- **全武器文案 V2 与数值生态平衡第二轮（`GunsmithRebalanceR2_20261202`）**：
  - 发布全部 33 份 `Content/ColdSteelData/*.json` 文案 V2 与数值平衡调整（其中 29 份纯净全量，4 份共用 JSON 按 `origin/main` 精确三路重放，零并行会话串味）。
  - `RuneboundHammerTuning.h` / `ProductionRuneboundStarOath.cpp` / `ProductionRuneboundPassive.cpp` / `ProductionToolStats.cpp` / `WarhammerGunsmith.cpp` 及 UI 面板同步接入 JSON 驱动倍率与 `normal_attack_stamina_mult`，消除 C++ 硬编码漂移。
- **高倍镜 PiP 与 ADS 零画质损失性能优化 + 联机加固（`ScopeAndAdsPerfOpt20261203`）**：
  - **Pass 1**：物理镜 PiP 渲染目标降本（`fps.Scope.CaptureResolution=640`，Peakwatch 上限 `1024`，`PF_FloatRGB` 32-bit HDR，裁剪 25 项重 ShowFlags，倍率自适应 `LODDistanceFactor`），新增 `fps.Scope.Mode 0/1` 轻量单相机变焦模式；新增 `VillagePresentationView::BudgetDistance()` 隔离 VSM 阴影/居民 HWRT/室内光闪烁的开镜雪崩，收紧视锥角；热成像代理改为 `SetVisibleInSceneCaptureOnly(true)` + 15 秒复用池 + 每帧 ≤12 实例限流 + `NM_DedicatedServer` 守卫；1P 枪械/弓箭附件与弓身关闭 RT/GI/DF/贴花并缓存偏移量。
  - **Pass 2 & 联机审计**：Hills 预设 1/2 收敛 VSM 方向光偏移（`-0.5 / 0.0`）、SMRT 方向射线（`4`）与体积雾网格（`16×64`）；`fps.body.FirstPersonShadowOpt 1` 在 1P 隐藏 3P 身体（严格校验 `BodyMesh && BodyMesh->bOwnerNoSee`，避免影响 1P 骑马可见躯干）时以 LOD2 投射地面影子并跳过细小 `WorldSubAttachment` 隐藏阴影，补全 `GetBodyMesh()`/`WorldParts`/`WorldFloatingBook` 1P RT 剔除与 `FPSOutfitRobeCloth` `GetForcedLOD()==1` 保护；3 种怪物开启 URO + 非权威 `OnlyTickPoseWhenRendered`；热路径组件查询改为 O(1) 多槽弱缓存（`BodyOilSlots[16]`、`GetCachedPlayerBody` 16 槽与 `UpdateCamera`/`VoxelBuilder` 8 槽）。
- **旧存档多段饮用堆叠无损拆瓶迁移（单机 + 联机全四路）**：
  - 新增 `ColdSteelProfilePersistence::MigrateMultiUseConsumableStacks(...)`（`ColdSteelProfilePersistence.h` / `ColdSteelProfileLoading.cpp`），统一接入 `ReloadProfile()`、`CreateShadowModel()`、`AdoptNetMirror()`（`ColdSteelProfileRuntime.cpp`）及联机准入 `SanitizeGuestProfile()`（`ColdSteelPlayerProfileAdmission.cpp`，置于 `SanitizeNetworkItem` 钳制 `Count=1` 之前并加 `MaxExtraPerItem=12` 防伪上限）；补充 `ColdSteelInventoryRules.cpp` 堆叠超限明细报错。
- **传奇战术可调后托 V5 + `1.20×` 等比放大 + 4 级 LOD 工具链（`LegendaryStock20261006`）**：
  - 发布 8 份 Blender/UE 无头制作与 4 级 LOD 生成脚本（`Tools/Weapons/LegendaryStock20261006/*.py`、`run_asset_stage.ps1`）及设计文档更新（`Docs/Weapons/adjustable-tactical-stock-20261006.md`）。
- **技能文档沉淀**：
  - 更新 `skills/ue5-performance-packaging/references/fpsgame-performance-development.md`、`skills/ue5-save-load-replication/SKILL.md` + `references/multi-use-stack-migration.md`、`skills/ue5-weapon-workflow/SKILL.md` + `_shared/ue5-weapon-workflow/references/attachment-detail-presentation.md`、`Docs/Production/README.md`。

## 2. 清理归档与内容依赖（不入公开 Git）

- **已归档退役/冗余文件**：**130 个文件（`21.65 MB`）** 已迁入本地 `trash/SessionCleanup20261203/`，逐文件 SHA-256 读回校验零误差，隔离外清单保存于 `F:/FPSGAMEData/ArtProduction/StorageLayout/SessionCleanup20261203/manifest.json`（摘要见同目录 `cleanup-summary.json`）：
  - `SourceAssets/LegendaryStock20261006/`：V5 未入选 3 份概念图、V4/V5 离线预览 PNG 9 份、2026-12-02..03 一次性 commandlet 日志 11 份。
  - `Work/DshDelegate/`：已替代 R1 审计包全目录及已合入 `copy_v2_batch1/batch2`、`rebalance_r2` 的一次性 `outputs/`、`TASK_SPEC.md`、提示词与校验包装（保留 `backup_before_promote_*`、`before_base/`、`promote_receipt.json`、`report.json` 回滚凭证）。
  - `Saved/BuildEditor/`：9 份已替代中间编译日志（保留终版 `audit-mp-fixes-20261203.log`）。
- **本地二进制资产依赖（不入公开仓库）**：
  - 传奇后托 V5 + `1.20×` + 4 级 LOD 正式 `.uasset` 位于 `F:/FPSGAMEData/Content/Weapons/LegendaryStock20261006/`（10 份改前单 LOD 备份位于 `F:/FPSGAMEData/ArtProduction/LegendaryStock20261006/BeforeLODs_20261203/`）。
- **与并行未推送会话的隔离**：
  - 本次发布基于 `origin/main` 独立临时索引精确重放，未夹带工作区中其他未推送并行会话的代码/数据（如 `FPSGAMECharacter.cpp` 拆分重构、`AKMRedRidge`、`VillageWarehouseUpgrades`、`StableHorseGear`、`TavernDrinksMultiUse`、`HelmetVisor20261203`、`MovementDualWield`、`PistolShield` 等需依赖未推送重构的条目仍完整保留在本地工作区，待对应会话独立收尾推送）。

## 3. 构建与测试状态

- **本地工作区编译验证**：`FPSGAMEEditor Win64 Development` 编链零错（`UnrealEditor-FPSGAME.dll`，`2026-12-03 12:52:26`，`64,514,048 B`，`BUILD_EXIT=0`，`STALE=0/8`，`PDB 2/2`，日志 `Saved/BuildEditor/audit-mp-fixes-20261203.log`）。
- **运行验收**：`runtime_tested=false`（遵循后台开发规则未启动交互式 UE 编辑器/PIE；待用户在单机与双人联机 PIE 实机核验高倍镜帧率、头盔遮罩与旧存档酒饮拆瓶迁移）。
