# 共享宿主与并行未入库模块挂接说明（`MagicShopWitchHutCloseout20261130`）

遵循 `WORKFLOW.md` §7–§8 与 `parallel-repo-publish.md`，本批向 `origin/main` 仅推送零缺头、零未合入依赖的独立 C++ 模块与精确摘块后的共享文件，并在此精确登记本机已编译通过、依赖并行未合入宿主文件的挂接点：

## 1. 营救法师任务与女巫小屋据点子系统（本机完整源码待并行宿主合入后一并入库）
- `Source/FPSGAME/WorldGeneration/MageRescueQuestSubsystem.{h,cpp}`（本机依赖并行未入库的 `Source/FPSGAME/Monsters/WitchAudioAssets.h` 及 `ATemperateHillsWorld::GetMageRescueQuestState / IsWitchHutOccupied / NotifyOutpostLightingChanged`）：
  - 负责山顶女巫小屋封印光罩、女巫 Boss + 护卫猎犬刷新、俘虏大法师与学徒生成及 1.85 s 营救溶解淡出流程；
  - `bSealBroken` 同步纳入 `Hills->IsWitchHutOccupied()` 防止占领态残留锁定光罩；
  - 随 `WitchRebuilt` 音频资产目录一并在 `DefaultGame.ini` 登记常驻 Cook。
- `Source/FPSGAME/WorldGeneration/WitchHutOutpostSubsystem.{h,cpp}`（本机依赖并行未入库的 `LumberMillOperationsSubsystem.h`、`VillageOutpostUpgrades.h` 及 `ATemperateHillsWorld::IsWitchHutOccupied / NotifyOutpostLightingChanged`）：
  - 负责占领态女巫小屋双态切换、研究员 4 工位巡检与 153 m 泥路往返伐木场共乘运木车/夜宿酒馆日程、客机占领态资产异步同步、室内/门廊/法阵高台 `Z` 平滑插值与 `NM_DedicatedServer` 保留碰撞但禁粒子/灯光激活；
  - R6 布局对齐：`bOnDais` 圆心更新为 `(-315.0, +365.0)` 半径 `225.0 cm`，`ScanCompoundAnchors()` 与 `EnsureFallbackHutAnchors()` 坐标对齐 R6 实际锚点（釜 `(+214.7,+345.8)`、标本台 `(-270.3,+379.5,Z+24)`、室内书桌 `(+161.0,-417.0,Z+44)`、晾草架 `(-216.3,+651.6)`、高台入口 `(-46.8,+452.1)` / `(-185.7,+407.0,Z+24)`）。

## 2. 居民对话与商店交互共享宿主挂点
- `Source/FPSGAME/NPC/ResidentConversation.cpp`（本机混含并行未入库的 `VillageWarehouseKeeper.h`）：
  - 俘虏态大法师与学徒仅在 `S.bWitchDefeated && !S.bCaptivesRescued` 时允许解救交互；
  - 魔法师处于阳台防卫态（`IsDefending()`）时暂停对话；学徒柜台态校验 `GetCounterTalkPoint()`。
- `Source/FPSGAME/WorldGeneration/{TemperateHillsWorld.{h,cpp}, TemperateVillagePlans.cpp, ForestVillage.cpp, VillageDistantGlow.cpp}` 及 `Source/FPSGAME/UI/{ChapelDialogueComponent.cpp, ColdSteelNpcDialogueCatalog.cpp, ColdSteelShopModel.cpp, ColdSteelShopHUD.cpp, ColdSteelWorldInteraction.cpp}`：
  - 承载 `FMageRescueQuestState` 存档/联机复制、`IsMagicShopRepaired` / `IsWitchHutOccupied` 切换、礼拜堂修女接取/交付营救任务及魔法用品商店 UI 交易入口；均已在本机工作区完成联调并通过 `FPSGAMEEditor` 编链，待对应并行总干合入时按本清单衔接。
