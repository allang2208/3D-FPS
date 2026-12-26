# 冷钢 UI 全家桶（提示栏/工作台/仓库脉冲/拾取堆叠/改造导光与定价）× 六档裁缝面料升级收尾发布记录（2026-12-26）

本批为 2026-12-25 至 2026-12-26 **11 条冷钢 UI/工作台/拾取/高炉/面料/定价专项交付、收尾全景审计 5 项 P0 联机/渲染/掉落加固、5 处 SKILL 知识沉淀与双盘 SHA-256 可逆归档** 的正式发布记录。严格遵循 `FPSGAME/WORKFLOW.md §4.1 / §7 / §8` 基于最新 `origin/main` 通过独立隔离 `GIT_INDEX_FILE` 精准发布，不夹带任何并行会话未提交内容，也不提交任何 UE `.uasset`、Blender/FBX 模型、贴图、Excel 二进制或审片截图。

## 1. 本批核心交付与收尾加固

1. **全工作台冷钢统一主题与结构化排版（`ColdSteelWorkbenchTheme.{h,cpp}` × 11 大工作台）**：
   - 新增 `ColdSteelWorkbenchTheme.{h,cpp}` 统一提供 `BuildDivider/UpdateDividers` 分隔线、`BuildInsetFrame/UpdateInsetFrames` 嵌入式方框、自然纵横比图标槽（杜绝 2:1 布匹被压成正方形）、材料单行横栏 + `库存` 简洁表述、竖排侧边凸舌（`« 升/级` / `» 收/起`）与本地控制器优先的 `IsInTownSupply`（替换 `GetFirstPlayerController()`）；
   - 覆盖锻造台、木工台、高炉、普通工作台、枪械装配/弹药台、炼药台、强化台、篝火、烹饪台、磨粉风车、焚化炉、种植台、商店、坐骑详情、法典与技能/城防面板排版升级。
2. **高炉加燃料防卡顿与异步持久化闭环（`SmeltingSystem.{h,cpp}` / `VoxelBuildWorldSave.cpp` / `VoxelBuildWorld*.{h,cpp}` / `ColdSteelProfileRuntime.cpp`）**：
   - 将加木材/投料/取货/熔炼热路径全部从同步 `FlushPersistenceNow()` 切换为 `QueueUrgentAsyncSave()` 异步后台落盘 + 单调 `SaveMutationSerial` 确认机制 + `SmeltIntents` 延迟静默结算（`OnWorldPersistenceConfirmed` → `DropSettledSmeltIntents`），保留 3 处启动崩溃恢复同步点；同步支持批量投料（`AddFuelUnits` / `MaxAddableFuelUnits`）与 `LiveFuelAt()` 零标脏实时燃烧。
3. **六档裁缝面料 3D 高模/共享 PBR 材质/2:1 图标 × 产销边界闭环（`/Game/Items/TailoringFabrics20261225/`）**：
   - 新增可复用生产工具链 `Tools/TailoringFabrics20261225/{author_tailoring_fabrics.py,import_tailoring_fabrics_ue.py,install_fabric_icons_and_config.py}`；
   - 更新 `Content/ColdSteelData/items.json` 全 6 款 `tailor_fabric_*` 的 `world_mesh` 路径与 `Config/DefaultGame.ini`（`+DirectoriesToAlwaysCook=(Path="/Game/Items/TailoringFabrics20261225")`）；
   - 收尾审计 P0-1 修复 `Source/FPSGAME/UI/ColdSteelPickupConsumable.cpp` `BuildConsumable()` 补齐全 6 款面料地面 3D 静态网格加载 + 专用服无网格物理盒早退（根治地面掉落变白色方块）；
   - 通过 `CraftingSystem.cpp` / `EquipmentPlans.cpp` 禁绝普通工作台直接制作 6 档面料，通过 `ColdSteelShopModel.{h,cpp}` 将素妍高定服装店面料货架收束为仅售 Lv1 粗亚麻布 / Lv2 加密帆布（保留全 6 阶回收，Lv3–Lv6 经探索搜刮获取）。
4. **物品悬停浮窗改造精简段（方案 B × 副手盾牌 `0/6`）**：
   - 升级 `ColdSteelItemTooltip*.{h,cpp}` 与 `ColdSteelPinnedEquipmentRefresh.cpp`，缩略浮窗改造区取消冗长优劣势堆叠，统一展示 `已改造 X/6` 与按稀有度分色的已装改造名录，副手盾牌同步接入一行精简 `0/6`。
5. **仓库存入自动切页与 3 圈金色脉冲（`ColdSteelWarehouseDepositPulse.{h,cpp}` + `ColdSteelNetworkContainer.cpp`）**：
   - 存入装备自动切至对应页并触发顺时针 3 圈金色边框脉冲，短时连续存入仅保留最新装备特效并立即取消旧卡脉冲，影盘镜像严格隔离。
6. **宽容拾取与 8 行滚轮扎堆选项卡后端（`ColdSteelWorldInteraction.{h,cpp}` / `ColdSteelPickup.{h,cpp}` / `BowArrow.cpp`）**：
   - 新增宽容锥形筛选、65 cm 聚集采集（`FindPickupCandidates` / `ResolvePrimaryPickup`）与客户端/服务端共用 `CanInteractWithPickup`（`GetReachViewPoint`）权威边界校验。
7. **改造台全武器标点锚点、统一定价阶梯与枪械改造 Excel 导出器**：
   - 新增 `ArtisanRefitAnchors.{h,cpp}` 实测锚点映射与 `ArtisanRefitStage.h` / `M4GunsmithOverview.cpp` / `M4StandalonePreview.cpp` 联动；
   - 在 `GunsmithRefitMode.h` 落地全武器统一定价（普通解锁 `500` / 更换 `100`、特殊 `1000 / 200`、传说 `2000 / 500`）；
   - 新增可复用报表生成器 `Tools/UI/export_firearm_modifications_xlsx.py`。
8. **右下角统一冷钢提示栏（方案 A）数据结构与事件源接入**：
   - 发布 `ColdSteelToastTypes.h` 与 `ColdSteelStatusModel.h` / `ColdSteelAreaPickup.cpp` 提示队列接口，联动 `FishingComponent.cpp`、`AlchemyPlans.{h,cpp}`、`EquipmentPlans.{h,cpp}`、`CookingSystem.{h,cpp}`（含 P0-4 客机连点解锁 `TMap<uint32, FName> PendingUnlockRecipes` 竞态修复）；
   - 依赖尚未入主干的 `VillageOutpostUpgrades` 扩展与 `ColdSteelHUDConstruction` 拆分层的 `ColdSteelToastRailWidget.{h,cpp}` 及 6 份命令列审计 `.inl` 均按隔离规范留存本机并完整登记于 `Integration/order.json`。

## 2. 验证状态

- **静态规则与资产校验**：
  - `python Tools/UI/validate_modification_copy_standard.py`：**`0 violations`**；
  - UE 5.8 `-NullRHI` 冷启实测 `/Game/Items/TailoringFabrics20261225/` 全 6 件 Non-Nanite E 类 3-LOD 面料模型（`5,832–8,980` tris、屏占比 `1.00/0.22/0.08`、单凸包 `CTF_USE_DEFAULT`、18 张 1K `NeverStream=False` 贴图，`problems=0`）；
  - 本批独立发布索引自动通过：零缺失项目 `#include`、零并行会话符号泄漏、全部 `.py` AST 与 `.json` 语法校验、以及 `git diff --cached --check` 零错误。
- **C++ 编链与无头 D3D12 审计**：
  - `FPSGAMEEditor Win64 Development` 编链 **`BUILD_RC=0`**（`UnrealEditor-FPSGAME.dll` `2026-12-26 14:44:58`，`96,561,664 B`，`STALE_COUNT=0`）；
  - `-run=ArtisanStageReview -ToastRailAudit -AllowCommandletRendering -RenderOffScreen -d3d12`：**`42/42 PASS`**（`AUDIT_RC=0`，含 4 张 1920×1080 提示栏实拍高精目检与全 6 款面料地面 3D 掉落实测）。
- **未验证范围**：`runtime_tested=false`（未启动交互式 UE Editor、PIE、实机多人联机或打包 EXE）。

## 3. SKILL 知识沉淀

- 新增 [右下角统一冷钢提示栏、工作台主题、仓库脉冲、改造导光与拾取堆叠规范](../../../skills/ue5-ui-umg-slate/references/notification-rail-workbench-and-pickup-pile.md)
- 更新 `skills/ue5-ui-umg-slate/SKILL.md`
- 更新 `skills/ue5-world-interaction/SKILL.md`
- 更新 `skills/ue5-item-asset-workflow/SKILL.md`
- 更新 `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`

## 4. 同盘可逆清退归档（`ColdSteelUIAndFabricsCloseout_20261226`）

- 保留全部终稿 UE 正式资产、F 盘终稿可编辑 `.blend`/3-LOD FBX/1K PBR 贴图/768×384 源图标与 `Backup_BeforeUpgrade/` SHA-256 备份、导入回执 `ue_import_receipt.json`、最终交付 Excel 报表及 4 份可复现生产/导入/导出脚本。
- 其余 **216 份 / `44.69 MiB`（`46,857,772 B`）** 概念设计图、各阶段面板审计截图、D3D12 原图、命令列测试 `.sav`/`.sha1` 临时存档、一次性 QA 拍图脚本（`render_fabrics_d3d12_qa.py`）与审计日志已逐文件校验移动前后 SHA-256 100% 一致后同盘移入 `trash/`（**同盘归档不释放磁盘空间，`space_released_bytes=0`**，`sha256_mismatches=0`，`skipped_count=0`）：
  - **D 盘** `D:/FPS3D/FPSGAME/trash/ColdSteelUIAndFabricsCloseout_20261226/`：`3` 文件（`0.53 MiB`）
  - **F 盘** `F:/FPSGAMEData/trash/ColdSteelUIAndFabricsCloseout_20261226/`：`213` 文件（`44.16 MiB`）
  - 仓库摘要：[retired-summary.json](retired-summary.json)；完整逐文件 SHA-256 恢复清单（`trash/` 外）：`F:/FPSGAMEData/ArtProduction/StorageLayout/ColdSteelUIAndFabricsCloseout_20261226/retired.json`。

## 5. 本机留存二进制与并行会话隔离边界

- UE 正式资产包（`/Game/Items/TailoringFabrics20261225/` 共 31 份资产）、6 张 `768×384` 面料背包图标 PNG（`Content/ColdSteelData/Icons/tailor_fabric_*.png`）、导出 Excel 表格（`Docs/Weapons/枪械改造件总表_20261225.xlsx`）及 F 盘生产源/备份均仅留存本机 D/F 盘（NAS 待备份），不提交公开 Git 仓库。
- 依赖本机前置未入主干宿主层（`ColdSteelHUDConstruction` / `ColdSteelHUDInteractHint` / `ColdSteelTutorialBanner` / `VillageWarehouseUpgrades` / `VillageOutpostUpgrades` 扩展 / `TailoringSystem` / `ModificationPlans` / `ArtisanRefitBench` / `ColdSteelSaveSlots`）的文件按 `WORKFLOW.md §7/§8` 严格隔离留存本机已编链工作区，并逐项登记于 [Integration/order.json](Integration/order.json)。
