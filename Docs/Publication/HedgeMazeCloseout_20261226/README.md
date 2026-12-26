# 树篱迷宫随机事件全 19 项补完、幽灵蔷薇 1×2 采摘花枝、深渊断桥、入口营地 V3.2、密室光照与午夜无人茶会收尾发布记录（2026-12-26）

本批为 2026-12-25 至 2026-12-26 **树篱迷宫随机事件全 19 项内容补完与通用事件池接入、「幽灵蔷薇（`ghost_rose`）」1×2 采摘花枝新模型与图标、专属红标事件 #18「诡异的深渊断桥（`hedgeCursedBridge`）」、入口营地 `HM_Camp00` V3.2 精修升级、「奇怪的落叶堆」封闭密室光照过曝修复、专属红标事件 #19「午夜无人茶会（`phantomTeaParty`）」V4.3/V5 与全 10 项红标过渡房预锁闭环、收尾 P0 资产/联机加固、5 处 SKILL 沉淀与双盘 SHA-256 可逆归档** 的正式发布记录。严格遵循 `FPSGAME/WORKFLOW.md §4.1 / §7 / §8`，基于最新 `origin/main`（`116958b4b`）通过独立隔离 `GIT_INDEX_FILE` 精准发布，不夹带任何并行会话未提交内容，也不提交任何 UE `.uasset`、Blender/FBX/GLB 模型、贴图、Excel 二进制或审片截图。

## 1. 本批核心交付与收尾加固

1. **树篱迷宫全 19 项随机事件补完与 30% 通用池 / 70% 专属池路由闭环**
   - 补齐 #1–#17 全部选项、扩写对话、二段抉择、淡出/飞鸽/倒计时特效与 6 项新状态效果（`thornboundPenitentBlessing`、`ghostRoseBlessing`、`ghostRoseCurse`、`clockworkNightmare`、`harpSerenity`、`hourglassCountdown`），验证 `PlanRoomEvents(EDungeonEventScope::HedgeMaze)` 30% 通用池（5 项）+ 70% 专属池（18 项，含 #18/#19）零重复抽选容量充足；
   - 修复全 4 处树篱伏击清怪轮询兼容 `UFPSCombatHealthComponent::IsDead()`（杜绝击杀非 `IMonsterAIContract` 怪物软锁铁闸）、离境清倒计时即时镜像及桌面事件表 `08 树篱迷宫` 同步。
2. **「幽灵蔷薇（`ghost_rose`）」1×2 背包物品、3-LOD 落地花枝与图标闭环**
   - 生产与导入脚本：`Tools/WorldGeneration/HedgeMaze/GhostRose/{build_ghost_rose_pickup_blender.py,import_ghost_rose_pickup_ue5.py}`；
   - 正式资产 `/Game/Dungeons/HedgeMaze/GhostRose/Meshes/SM_HM_GRS_GhostRose_Pickup`（Non-Nanite E 类动态掉落件，3-LOD `14,500 / 4,600 / 1,499` tris，屏占比 `[1.0, 0.35, 0.14]`，复用 `M_HM_GRS_GhostRoseTree` `+0 MB` 新增贴图显存）与 `512×1024` 1×2 图标 `Content/ColdSteelData/Icons/Forageables/ghost_rose.{png,uasset}`；
   - 更新 `Content/ColdSteelData/items.json`（`ghost_rose` `1×2` 格 / `7` 天保质期 / `weightedFreshnessMerge=true`）、`Config/DefaultGame.ini`（`/Game/ColdSteelData/Icons/Forageables` `AlwaysCook` & `AlwaysStageAsUFS`）及 `Source/FPSGAME/UI/ColdSteelPickupConsumable.cpp`（地面 3D 掉落绑定 + 专用服无网格物理盒早退）。
3. **专属红标事件 #18「诡异的深渊断桥（`hedgeCursedBridge`）」V2.2 哥特石板拱桥**
   - 生产/导入/同步脚本：`Tools/WorldGeneration/HedgeMaze/CursedBridge/{build_hedgemaze_cursed_bridge_blender.py,import_hedgemaze_cursed_bridge_ue5.py,sync_hedgemaze_cursed_bridge_excel.py}`；
   - 在无水池过渡房模板（`HedgeMazeTransitionTemplates.{h,cpp}` `FindExactVariant` 匹配 `5×4 / 6×4`）生成黑色无底深渊竖井、无缝贴合深渊雾幕与石板拱桥（铁艺栏杆法兰套筒接合），复用认可石材/铁材零新增贴图，T6/T6 检定，可重复伏击，三重专用服隔离。
4. **入口营地 `HM_Camp00`（`L_HedgeMaze_Subject.umap`）V3.2 模型/材质/灯光精修升级**
   - 生产与升级脚本：`Tools/WorldGeneration/HedgeMaze/EntryCampUpgrade/{build_entry_camp_v2_blender.py,generate_entry_camp_v3_textures.py,import_and_upgrade_entry_camp_ue5.py}`；
   - 生成 13 张 2K PBR 贴图（含手绘迷宫地图、手写探险日志、蓝图与罗盘表盘，消除空白纸张与白模）与 10 套新网格（7 件 Nanite + 3 件桌面精雕小件 `TableMapProps / OpenJournal / WorkshopBlueprint` 升级为 3-LOD `screen_sizes=[1.0, 0.38, 0.14]`），替换粗糙工具为项目认可工具模型，改前地图完整备份于 `F:/FPSGAMEData/ArtProduction/HedgeMaze/20261225-EntryCampUpgrade/Before/L_HedgeMaze_Subject.umap`。
5. **「奇怪的落叶堆」游离封闭密室（`HM_LeafVortex_Vault`）光照过曝修复**
   - 按 `ue5-lighting-workflow` 收敛密室补光强度与半径（`Intensity <= 3.65`、`k=5.8–7.2`、`InvExp=0.76–0.78`、`CastShadows=false`、`VolumetricScatteringIntensity=0`），同步更新 `Tools/WorldGeneration/HedgeMaze/LeafVortexVault/import_leaf_vortex_vault_ue5.py` 与运行时 `HedgeMazeDungeonGenerator.cpp`。
6. **专属红标事件 #19「午夜无人茶会（`phantomTeaParty`）」V4.3/V5 × 全 10 项红标过渡房预锁门闸闭环**
   - 生产/导入/同步脚本：`Tools/WorldGeneration/HedgeMaze/PhantomTeaParty/{build_phantom_tea_party_v3_blender.py,import_phantom_tea_party_v3_ue5.py,generate_ptp_pbr_textures_v4.py,build_phantom_tea_party_v4_blender.py,import_phantom_tea_party_v4_ue5.py,sync_phantom_tea_party_excel.py}`；
   - 美术与流体终稿（V4.3）：3 尊 Meshy 人偶头模升级 Nanite 并显式锁定 `fallback_target = PERCENT_TRIANGLES` / `1.0`（消除回退 LOD0 < LOD1 倒挂）、曲面茶具零拉伸等弧长 UV、2K 高度图写实糕点（`T_HM_PTP_Patisserie_*`）、28 射线 BVH 暗面哑光锡器三层塔盘、局部克隆项目认证 `ClearwaterV2Rain` `SingleLayerWater` 红茶水体（`M_HM_PTP_CrimsonTeaWater` / `MI_HM_PTP_CrimsonTeaWater`）；
   - 玩法与全红标预锁（V5）：3 轮递增抉择（`Stage 0→1→2→3/4`）、首轮禁免责离席（`PreventsFreeEscape()` + 选项 4「强行推椅离席」直接开战）、全 4 处开战出口统一刷出「千唇聆渊者（`ASteleCantorLord`）」、新增 3 项状态（`phantomTeaInsight`、`phantomTeaGrace`、`midnightTeaGuest`）；修复全部 10 项树篱迷宫过渡房红标事件预锁 Exit 铁闸（`MineCavernPortcullisGate.h` `IsEntryOnlyGate()` 放行入口/跨路门、`BindCrimsonEventRoomLock` / `HandleCrimsonEventResolved` / `RepCrimsonLockedRooms`）及共游多阶段卡面同步；
   - 收尾 P0 资产清退：已将 5 份零引用 V1 废案 `.uasset`（`208,738 B`）全量 SHA-256 备份至 `Y:/备份/FPSGAME_AssetClean_20261226/PhantomTeaParty_Orphans/` 后彻底移出 `AlwaysCook` 目录。

## 2. 验证状态

- **静态与离线校验**：
  - `FPSGAMEEditor Win64 Development` 编链 **`BUILD_EXIT=0`、`STALE=0`**（`Binaries/Win64/UnrealEditor-FPSGAME.dll` `2026-12-26 21:51:17`，`96,945,664 B`）；
  - UE 5.8 `-NullRHI` 冷启回读与红标封门审计（`closeout_cold_reload_verify.json` / `crimson_lock_and_teaparty_audit.json`）：`OK=True`、`batch24=24/24`、`overlaps=0`、`seen_crimson=10/10`、`orphans_absent=True`、`errors=0`；
  - 本批独立发布索引全部 `.py` AST、`.json` 语法、`git diff --cached --check` 与零缺失 `#include` 校验全通。
- **未验证范围**：`runtime_tested=false`（未启动交互式 UE Editor、PIE、实机多人联机或打包游戏 EXE）。

## 3. SKILL 知识沉淀

- 新增 [红标事件预锁门闸、多阶段防逃逸联机同步与高精桌面道具工艺规范](../../../skills/_shared/ue5-dungeon-random-event-workflow/references/crimson-lock-multistage-and-tabletop-craft.md)
- 更新 `skills/_shared/ue5-dungeon-random-event-workflow/SKILL.md` 与 `skills/ue5-dungeon-random-event-workflow/SKILL.md`
- 更新 `skills/_shared/fpsgame-task-closeout-audit/references/nanite-decision-rules.md`（UE 5.8 `-NullRHI` Nanite 升级防双调死锁与 `NaniteFallbackTarget.PERCENT_TRIANGLES=1.0` 防手工 LOD 倒挂）
- 更新 `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`（地牢红标预锁、无信标多阶段共游同步与非契约怪清怪兜底）

## 4. 同盘可逆清退归档（`HedgeMazeCloseout_20261226`）

- 保留全部终稿 UE 正式资产、F 盘终稿可编辑 `.blend`/FBX/2K 贴图/`RawMeshy` GLB、`Before/L_HedgeMaze_Subject.umap`、Excel 改前备份、全部终稿导入/冷启回执及 14 份可复用终稿生产/导入/同步脚本。
- 其余 **274 份 / `538.34 MiB`（`564,489,798 B`）** 审片截图（9 批 `ArtReviews`）、被取代 V1/V3 过程资产、`.blend1` 自动备份、`RawExtracted` 中间解包图、一次性日志/QA/收尾诊断脚本与 `__pycache__` 已逐文件校验移动前后 SHA-256 100% 一致后同盘移入 `trash/`（**同盘归档不释放磁盘空间，`space_released_bytes=0`**；另前期 Y 盘备份后实删 5 份 AlwaysCook 废案 `.uasset` 释放 `208,738 B`）：
  - **D 盘** `D:/FPS3D/FPSGAME/trash/HedgeMazeCloseout_20261226/`：`16` 文件（`387,476 B` / `0.37 MiB`）
  - **F 盘** `F:/FPSGAMEData/trash/HedgeMazeCloseout_20261226/`：`258` 文件（`564,102,322 B` / `537.97 MiB`）
  - 仓库摘要：[retired-summary.json](retired-summary.json)；完整逐文件 SHA-256 恢复清单（`trash/` 外）：`F:/FPSGAMEData/ArtProduction/HedgeMaze/20261226-CloseoutAudit/cleanup-manifest.json`。

## 5. 本机留存二进制与并行会话隔离边界

- UE 正式资产包（`/Game/Dungeons/HedgeMaze/{GhostRose,CursedBridge,EntryCampV2,PhantomTeaParty}`、`/Game/GameMaps/Design/L_HedgeMaze_Subject.umap`、`Content/ColdSteelData/Icons/Forageables/ghost_rose.{png,uasset}`）、桌面事件 Excel 与 F 盘终稿制作源/备份均仅留存本机 D/F 盘（NAS 待备份），不提交公开 Git 仓库。
- 对本机工作站中叠加在前序未入主干地牢事件/宿主层之上的共享宿主文件（如 `DungeonRandomEventNode.{h,cpp}`、`HedgeMazeDungeonGenerator.{h,cpp}`、`HedgeMazeProgressionSubsystem.{h,cpp}`、`DungeonEventPoolRouter.cpp`、`ColdSteelDungeonEventDialogue.{h,cpp}` 等），严格沿用 `HedgeMazeStoryCloseout_20261222` 规范在本地工作区完整保留并登记于 [Integration/order.json](Integration/order.json)，不向 `origin/main` 夹带任何未发布前置或外部符号。
