# 冷钢主屏幕 HUD 通透统一、右侧竖碑卡、守备第 6 卡、状态/目标栏与 NPC 对话升级交付（`ColdSteelHUDCloseout-20261129`）

本批公开 2026-11-28 至 2026-11-29 完成的冷钢 UI / HUD 全链路升级与加固成果：主屏幕常驻 HUD P0 通透统一（无底 360° 罗盘与体力条、GPU 模糊分级 `fps.HUD.GlassBlur`、全栏位 `UInvalidationBox`/`SBackgroundBlur`/焦点/拖拽加固）、右侧 64×108 修长竖碑双语卡片与零冲突快捷键重组、工匠大师守备设施升级第 6 卡「城墙城门」、左下角玩家状态栏与灵魂栏方案 A 微雕升级、怪物生命/韧性/单行避让状态带与 P2 准星预瞄、NPC 对话框极简 3 层重构与世界观文档、已沉淀 SKILL 及清理归档摘要。

---

## 1. 公开交付范围

1. **主屏幕常驻 HUD P0 冷钢通透视觉统一与全栏位命中/焦点/拖拽加固（`HUDUnificationP0_20261129`）**
   - 新增与核心 Token：`Source/FPSGAME/UI/ColdSteelHUDGlass.h`（实时生效 `fps.HUD.GlassBlur` 0/1/2 分级，`BlurRadius=10` 启用 UE 5.8 `2×` 降采样 + 5-tap 核，5 张大卡模糊 / 8 处窄胶囊零回读改 `CompactGlassTint #12141AD6`，GPU 回读 `13→5` 次、采样降约 `80%`）、`ColdSteelUIStyle.h/.cpp`（`HUDGlassTint / HUDGlassBorder / HUDChipFill / HUDGoldRim`）。
   - 全常驻 HUD 升级与回归修复：`ColdSteelAmmoReadout.h/.cpp`（12px 齐平、精简模式胶囊、金线菱芯、28px 主弹匣 + `/容量`、4px 余量微槽、副手配枪警戒传递与弱表防泄漏）、`ColdSteelStaffReadout.cpp`（手术重放 3 行模式/进度联动）、`ColdSteelHUDReadouts.cpp`（12px 避让）、`ColdSteelWorldClock.cpp`（透玻/日晷金环/日期胶囊）、`ColdSteelEventTimeline.cpp`（独立模糊 `HitTestInvisible`、冷钢渐变、`58×22` 金翼拉耳、5 键 `IsFocusable=false`）、`ColdSteelGameMenuWidget.cpp`（`126×36` 金角胶囊 + `Esc` 键帽 + 内层 `SBackgroundBlur` `HitTestInvisible`）、`ColdSteelHotbarLayout.cpp`（透玻外框 `SelfHitTestInvisible`、凹槽与金线菱芯）、`ColdSteelQuickDrag.cpp`（拖拽结束恢复 P0 透玻底）、`ColdSteelFireballHUD.cpp`（G 槽 `RuneBladesSlotSurface` `SelfHitTestInvisible` 恢复悬停提示与金边）、`ColdSteelHUDNavigation.cpp`（无底 360° 左右 15% 渐隐罗盘、`TopShimmer`、`TopVitalsSurface->IsVisible()` 祖先守卫）、`ColdSteelStaminaHUD.cpp`（无底体力/坐骑条与 13px 深影矢量微标）、`ColdSteelAmmoWheel.cpp`（修复原 Alpha 溢出并升级金环刻度）、`ColdSteelAcquisitionFeed.cpp`（左实右消渐变托带）。
2. **右侧 64×108 修长竖碑双语金字卡片与零冲突快捷键重组（`RightNavCardsA1b20261128`）**
   - `Source/FPSGAME/UI/ColdSteelPanelNavigation.cpp`（取消 88×88 PNG 图标，纯 Slate 渲染 6 张 `64×108` 修长竖碑卡，移除顶/右金条，显式脏检测 + 15 Hz 脉冲提示、6 键 `IsFocusable=false`、列容器 `SelfHitTestInvisible`）、`ColdSteelCodexPage.cpp`、`ColdSteelInventoryPopup.cpp`、`ColdSteelSkillTreeScreen.cpp`、`DevelopmentPanelWidget.cpp`。
3. **左下角玩家状态栏 / 灵魂栏方案 A 与怪物目标栏 v2（`BottomLeftVitalsUpgrade20261128` / `MonsterTargetHUDUpgrade20261128`）**
   - 新增：`Source/FPSGAME/UI/ColdSteelVitalsSlate.h`、`ColdSteelHUDTargetBar.cpp`、`ColdSteelHUDTargetRibbon.cpp`、`Docs/UI/bottom-left-vitals-upgrade-plan-20261128.md`、`Docs/UI/monster-target-hud-upgrade-plan-20261128.md`。
   - 更新：`ColdSteelTopVitals.cpp`、`ColdSteelHUDMeters.cpp`、`ColdSteelResourceMeter.cpp`、`ColdSteelMeterPresentation.h`、`ColdSteelExpHUD.cpp`、`ColdSteelSoulCounter.h/.cpp`、`ColdSteelSoulHUD.cpp`、`Monsters/MonsterCombatComponent.h`、`Monsters/MonsterHitFeedback.h`、`FPSGAMECharacterCombatFeedback.cpp`。
4. **工匠大师守备设施升级第 6 卡「城墙城门」（`FortificationUpgrade20261129`）**
   - `Source/FPSGAME/WorldGeneration/VillageSiegeUpgrades.h`（新增 `Fortification` 第 6 设施与 4 项城防强化：城墙加固、城门锻铁、厚石护甲、修缮工艺）、`UI/SSiegeWorkshopMarket.cpp`、`Development/SiegeDrawerReview.cpp`，以及对 `WorldGeneration/VillageDefenseSection.h/.cpp`、`WorldGeneration/VillageMechanicalWorkshop.cpp` 的纯城防手术重放补丁。
5. **NPC 对话框极简 3 层升级、主题/阅读器独立化与世界观文档（`NpcDialogueUpgrade20261128`）**
   - 新增独立纯 Slate 对话主题与文档：`Source/FPSGAME/UI/ColdSteelNpcDialogueTheme.h/.cpp`、`ColdSteelNpcDialogueSpeech.h/.cpp`、`Docs/UI/npc-dialogue-upgrade-plan-20261128.md`、`Docs/Gameplay/world-lore-transit-plane-20261128.md`。
   - 依赖并行未入主线 NPC 子系统（仓库管理员/魔法店/女巫小屋等）的对话宿主接点登记于 [shared-host-hooks.md](Integration/shared-host-hooks.md)。
6. **正式设计文档、沉淀 SKILL 与清理归档**
   - 手术同步 `Docs/UI/ui-cold-steel-design-system.md`（仅合入本会话 6 项正式条目）与 `Docs/Production/README.md`（仅合入本会话 6 项功能索引）。
   - 沉淀 SKILL：`skills/ue5-ui-umg-slate/SKILL.md`、`skills/ue5-ui-umg-slate/references/hud-invalidation-caching.md`（新增 UE 5.8 `SInvalidationPanel` 幽灵 `FHittestGrid` 根因与四层 `DisplayRoot` 隔离规范）、新增 [hud-glass-blur-and-hittest.md](../../../skills/ue5-ui-umg-slate/references/hud-glass-blur-and-hittest.md)（`SBackgroundBlur` `++PostFXLayerId` 命中层翻转防坑、`fps.HUD.GlassBlur` 分级、`LeftAlt` 无焦点/缝隙透传/拖拽恢复与 `-RenderOffScreen` 离屏命中核验），更新 `references/resident-dialogue-and-shop-previews.md`。
   - 清理归档：641 份一次性 HTML 预览/Edge 临时配置、过程构建日志与审查截图（`37.60 MB`，SHA-256 逐文件读回校验 `0` 错误）已移入 `trash/ColdSteelHUDCloseout-20261129/`，详见 [cleanup-summary.json](cleanup-summary.json)。

---

## 2. 本地二进制与外部依赖边界（不入 Git）

按 `.gitignore` 与 `WORKFLOW.md` 第 5 节，以下本机资产与制作源保留于本机与 `F:/FPSGAMEData/`（待 NAS 备份）：

- 守备第 6 卡运行时贴图与资产：
  - `Content/ColdSteelUI/SiegeWorkshop/Fortification.jpg`（55,139 B）
  - `Content/ColdSteelUI/SiegeWorkshop/Fortification.uasset`（69,941 B）
- 制作源、发布回执与逐文件 SHA-256 清理清单：
  - `F:/FPSGAMEData/ArtProduction/SourceAssets/ColdSteelUI/SiegeWorkshop/fortification_gatehouse_raw_20261129.jpg`
  - `F:/FPSGAMEData/ArtProduction/ColdSteelUI/FortificationCard20261129/publish-receipt.json`
  - `F:/FPSGAMEData/ArtProduction/ColdSteelUI/HUDCloseout20261129/cleanup-manifest.json`

---

## 3. 编译与验证状态

- **本地编译**：`FPSGAMEEditor Win64 Development` 最终干净版增量编译链接零错误通过（`BUILD_EXIT=0`，`Binaries/Win64/UnrealEditor-FPSGAME.dll` @ `2026-11-29 17:12:52`，`61,654,528 B`，改动单元 `STALE_COUNT=0`）。
- **离屏真实 Slate 命中/焦点/缓存核验**：`-RenderOffScreen -game -SkipStartupMenu` 全栏位专项实测 **`15/15 PASS`**（`CornerMenu` Blur1/Blur2 与点击展开、右侧 6 卡全中 `SButton` + 缝隙透传 + 拖离不抢焦点 + 关背包后技能树/背包正常开启、快捷栏槽位命中 `SObjectWidget` + 缝隙不被模糊拦截 + 拖拽恢复透玻底、事件轴关抽屉后顶/中边全中 `SButton` 且不抢焦点、`DisplayRoot` 缓存几何有效且全屏零命中阻挡；临时探针与日志已彻底清除）。
- **实机体验**：UE 编辑器已关闭，交互式 PIE 实机手感待用户启动体验。
