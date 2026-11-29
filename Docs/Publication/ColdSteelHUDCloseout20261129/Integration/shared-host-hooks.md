# 共享宿主最小化合入与并行分支对照（`ColdSteelHUDCloseout-20261129`）

为严格遵守 `WORKFLOW.md` 第 7 / 8 节（不夹带并行未收口会话代码、不污染共享工作树与本地 `.git/index`），本次基于 `origin/main` 独立临时索引构建纯净提交，将本会话纯独立文件直接合入，并对混合了并行会话未推改动的共享宿主文件按两类处理：

---

## 1. 已手术重放本会话独立差分的共享文件（仅合入本批 hunk，剥离并行改动）

1. **`Source/FPSGAME/UI/ColdSteelStaffReadout.cpp`**：仅合入 P0 武器读数接口同步（`SetCurrentLargeMode(false)`、`SetCapacityReadout(FString())`、`SetAmmoProgress`、`SetModeBadge(TEXT("法杖"), ...)`）；剥离并行 `FPSThunderJudgmentComponent` 与 `FImageUtils` PNG 回退。
2. **`Source/FPSGAME/WorldGeneration/VillageDefenseSection.h` & `.cpp`**：仅合入第 6 守备设施 `Fortification` 相关声明与实现（`EVillageFortificationKind`、`BaseMaximumHealth`、`GetFortificationKind()`、`GetRepairSoulCost()`、`RefreshFortificationDurability()`、`MaximumHealth` 实时复制与 `FortArmor` 承伤减免）；剥离并行 `WallPlinth / SetupWallPlinth`（`VillageWallRoots`）与 `SetDoorOpen / IsDoorOpen / WantsDoorOpen`（`VillageDoorsR1`）。
3. **`Source/FPSGAME/WorldGeneration/VillageMechanicalWorkshop.cpp`**：仅合入 `#include "VillageDefenseSection.h"`、`#include "EngineUtils.h"` 与升级 `Fortification` 后刷新全部城墙/城门耐久的循环；剥离并行 `VillageHouseDoors` 入口双开门与 `RefreshVillageWallRoots()`。
4. **`Docs/UI/ui-cold-steel-design-system.md`**：仅基于 `origin/main` 合入本会话 6 项正式规则更新（守备第 6 卡、右侧修长竖碑卡 A1-b、NPC 对话 3 层极简、怪物目标栏 v2、左下角状态栏 v2、P0 主 HUD 视觉统一 §11/§18）；剥离并行 `ArtisanRefitR1`、`InteractCardR1` 与装备固定详情段落。
5. **`Docs/Production/README.md`**：仅基于 `origin/main` 增补本会话 6 条功能登记（`HUDUnificationP0_20261129`、`FortificationUpgrade20261129`、`RightNavCardsA1b20261128`、`BottomLeftVitalsUpgrade20261128`、`MonsterTargetHUDUpgrade20261128`、`NpcDialogueUpgrade20261128`），不夹带并行村庄灯光/雷电/女巫音频/双持/据点条目。

---

## 2. 未整文件直推的共享宿主接点（本机完整生效，待对应并行宿主合入主线后衔接）

以下文件在本机同时引用了尚未合入 `origin/main` 的并行拆分模块或平行功能头文件（如 `ColdSteelHUDConstruction.cpp`、`ColdSteelHUDInteractHint.cpp`、`VillageWarehouseKeeper.h`、`VillageElfMage.h`、`VillageElfApprentice.h`、`WitchHutResearcher.h`、`SWarehouseUpgradeMarket.h`、`SOutpostUpgradePanel.h`、`ColdSteelShadowStepCue.h`、`LumberMillQuestSubsystem.h`、`QuarryQuestSubsystem.h`），因此保留在本机工作树而不整文件推送，精确接点记录如下：

| 共享宿主文件 | 本会话接点摘要 |
|---|---|
| `Source/FPSGAME/UI/ColdSteelHUDWidget.h` | 末尾追加 `UColdSteelHUDPaintLayer`、`HUDInvalidationBox`、`DialogueReturnCallback` / `SetDialogueReturnHandler` / `AbortDialogueReturn`、怪物目标栏 v2 呈现态（`HUDTargetHealthGhost` / `HUDAimPreviewTarget` 等）及左下状态栏 v2 瞬态控件（`TopAttrPointsBadge`、`TopLevelExpStrip`、`BottomExpStrip`、`TopShieldBadge`、`TopManaCostBadge`、`SurvivalWarningSurface`）。 |
| `Source/FPSGAME/UI/ColdSteelHUDWidget.cpp` & `ColdSteelHUDConstruction.cpp` | ① `HUDInvalidationBox` 设为 `ESlateVisibility::HitTestInvisible` 且仅包裹纯展示型 `DisplayRoot`；全部可交互常驻 HUD（左上菜单、右侧 6 张竖卡、快捷栏、事件轴）与全屏模态遮罩/抽屉（`InventoryBackdrop` 等）直挂 `OuterRoot`，彻底根治 UE 5.8 `SInvalidationPanel` 慢路径 `FHittestGrid` 幽灵拦截；② 武器读数初始落位改为 `(-HUDGap, -HUDGap)`；③ 事件轴冷钢标线色与 `fps.HUD.InvalidationCache` 同步；④ `SetInventoryOpen(false)` 回调 `SnapDrawersClosedForDialogueReturn()`。 |
| `Source/FPSGAME/UI/ColdSteelCrosshair.cpp` | `FrontPaintOverlay` 接入冷钢目标血条/状态带绘制，移除旧重复绘制路径（本机同时包含并行 `ColdSteelShadowStepCue.h`）。 |
| `Source/FPSGAME/UI/ColdSteelStatusModel.h`、`ColdSteelInventoryTypes.h`、`ColdSteelProfileRuntime.cpp` | 修女世界观开场已听状态 `bHeardNunWorldIntro` / `SetHeardNunWorldIntro()`（本机同时混有并行 `ThunderJudgment`、`ActiveShield`、`PendingLumberWood/QuarryStone`）。 |
| `Source/FPSGAME/FPSGAMEPlayerController.cpp` | 零冲突右侧面板快捷键路由（`P/CapsLock` 状态、`I/Tab` 背包、`T` 技能、`N` 图鉴、`Q` 任务、`U` 马匹，移除旧 `K` 占用）。 |
| `Source/FPSGAME/UI/ColdSteelNpcDialogue.{h,cpp}`、`ColdSteelNpcDialogue{Actions,Catalog,Frame,Quests}.cpp`、`ColdSteelNpcDialogueCatalog.h`、`ColdSteelNpcDialogueArtisans.h`、`ColdSteelNpcDialogueTypes.h` | 11–13 位村庄 NPC 统一冷钢极简 3 层浮动玻璃对话框（`FNpcSpeakerProfile` 目录、外表观察→问候流程、手动/自动翻句、商店/仓库返回挂起与 `AbortDialogueReturn`）；因目录直接引用并行仓库/魔法店/女巫小屋 NPC 头文件，整套目录宿主留在本机待齐套合入。 |
| `Source/FPSGAME/NPC/ChapelDialogueComponent.{h,cpp}`、`NPC/VillageResidentStatus.cpp`、`UI/ColdSteelShopHUD.cpp`、`UI/ColdSteelWarehouseHUD.cpp`、`UI/ColdSteelVillageTree.cpp`、`UI/ColdSteelWorldInteraction.cpp`、`Development/{ArtisanVillageNetworkProbe,HerbalistConversationProbe}.cpp` | 对话统一挂接、开场世界观/情报分支、商店/仓库返回原 NPC 对话、`TradeWithMerchant` 与探针动作索引同步。 |
| `Source/FPSGAME/WorldGeneration/{TemperateHillsWorld,TemperateVillagePerimeter,TemperateVillagePlans,LumberMillQuestSubsystem,QuarryQuestSubsystem}.cpp` | 城墙/城门生成初始化按 `GetAllSiegeRanks()` 施加 `FortWallDurability` / `FortGateDurability` 初始耐久上限，以及据点任务状态与修女情报同步。 |

注：本机 `FPSGAMEEditor Win64 Development` 已基于完整合并后的本地工作树通过零错误全编链（`UnrealEditor-FPSGAME.dll` @ `2026-11-29 17:12:52`）及 `-RenderOffScreen -game` 15/15 实测。公开主线按分批发布机制，待并行共享宿主陆续合入后齐套收敛。
