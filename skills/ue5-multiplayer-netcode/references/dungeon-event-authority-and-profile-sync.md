# 地牢随机事件服务端权威结算与客机档案同步规范

> 适用范围：地牢随机事件节点（`ADungeonRandomEventNode`）、服务端授予限时 `FormulaBuffs`、客机消耗随身背包/装备槽物品、事件回蓝/掉落物与全队地图侦察广播（参考实践：`MineEventsMultiplayerAndNaniteHardening_20261205`）。

## 1. 服务端准入锁保 `FormulaBuffs`（防客机上行擦除）

- 定时事件增减益（如 `canaryAlert`、`mineSpiritFavor`、`eternalTorchGrace`、`hearthWarmth`、`mineGasPoison`、`steadyBreather`、`foremanDebtMark`）归属**服务端权威拥有**。
- 在 `Source/FPSGAME/Multiplayer/ColdSteelPlayerProfileAdmission.cpp` 中，必须锁定：
  ```cpp
  Adopted.FormulaBuffs = Prev.FormulaBuffs;
  ```
  防止客机定时上行档案包用旧的 `FormulaBuffs` 数组覆盖服务端刚刚授予或刷新的 10 分钟事件状态。

## 2. 客机部分合并路径与 HUD 即时刷新

- 客机收到服务端镜像（`Source/FPSGAME/Multiplayer/ColdSteelPlayerProfileSync.cpp` `OnRep_MirrorBlob`）时，常因本地血量/耐力/移动变化落入 `else` 部分合并分支：
  1. 在 `if (bCampfireInventoryChanged)` 块内同步采纳 `Merged.Mana = Save->Profile.Mana;`（避免事件回蓝被客机本地旧蓝量覆盖）；
  2. 无条件采纳 `Merged.FormulaBuffs = Save->Profile.FormulaBuffs;`；
  3. 在 `Model->AdoptNetMirror(...)` 之后立即调用 `Model->SyncDungeonBattleTiles();`，并将 `bFormulaBuffsChanged` 纳入 `Model->NotifyChanged()` 触发条件，确保客机 HUD 状态图标、倒计时与属性面板即时生效而无需等待下一次背包变更。

## 3. 远端客机事件结算原子提交与装备槽同步

- 在 `ADungeonRandomEventNode::ResolveChoiceOnAuthority`（`Source/FPSGAME/Dungeons/DungeonRandomEventNode.cpp`）中：
  1. **禁止在各分支零散调用 `NotifyWarehouseUpgradeCommitted()` 而不递增版本号**：统一在所有物品扣减/奖励发放/回蓝/状态附加/`Claimed` 写完后的函数末尾，对远端客机（`!PC->IsLocalController()`）原子递增一次 `++RevState.CampfireInventoryRevision`、`CommitState` 并调用单次 `PS->NotifyWarehouseUpgradeCommitted()`；确保客机 `bCampfireInventoryChanged == true` 且全量采纳本轮变更。
  2. **消耗已装备物品后立即刷新角色外观**：消耗 `Place == 1` 已装备火把等随身供品后，立即在权威/主机端调用 `Char->ApplyColdSteelProfile(Model)`，消除手部 1P/3P 残影火把（客机侧随 `bCampfireInventoryChanged` 同样自动触发 `ApplyColdSteelProfile`）。
  3. **全局共享节点侦察广播全队（触发者自动开图 / 队友静默揭雾）**：地牢随机事件节点为全队一次性共享节点，触发 `RevealMapDepth > 0` 时对触发玩家发 `ClientRevealDungeonMapNodes(Depth, bAutoOpenMap=true, ...)`（遇伏击/死亡时跳过开图），对其余队友遍历 `World->GetPlayerControllerIterator()` 发 `bAutoOpenMap=false`，既合作共享探图成果又不打断队友战斗。
  4. **专用服零表现预算**：`NM_DedicatedServer` 下严格跳过 3D 体积活火、Niagara 毒雾/火星、点光源、2D 提示音效以及 `SetBeaconActive` 内的 `CreateDynamicMaterialInstance`（如 `lanternCode` 槽 1 灯罩 MID）与换材操作，同时保持权威逻辑、碰撞、状态复制与 `ForceNetUpdate()` 完整。

## 4. Listen Server 客机解谜主机表现同步与多人女神像复活避让（`2026-12-09`）

- **Listen Server 客机完成共享事件必须同步主机视觉**：
  - UE 的 `OnRep_ConsumedState()` 仅在客户端触发，**不会在 Listen Server 主机本地触发**；若 `MarkCompletedLocally(PC)` 用 `if (!PC || PC->IsLocalController())` 门控 `SetBeaconActive(false)`，远端客机解完 `lanternCode` / `karstMineralSpring` / `mysteryChest` 后主机端的光柱、摩斯脉冲灯罩与宝箱盖会永久残亮。
  - 正确写法：在 `GetNetMode() != NM_DedicatedServer` 下，只要 `bConsumedOnServer == true` 或 `PC->IsLocalController()`，即立即关闭本地信标/灯罩并播放开盖动画，同时清除本地主机控制器的准星高亮。
- **地牢多人复活防叠人与地面射线通道**：
  - `AMineCavernDungeonGenerator::GetCavernCampGoddessRespawnTransform` 探测地面必须使用 `ECC_WorldStatic`（严禁用 `ECC_Visibility`，否则会打中站在复活点的队友胶囊把新复活玩家抬到半空），并围绕雕像正前方探测 `5` 处扇面槽位（`0°, ±26°, ±50°`）避开 `115 cm` 内所有活体玩家。

## 5. 联机事件光柱时序、锁定子宝箱、游荡 NPC 平滑插值与破壁竞态（`2026-12-11`）

- **光柱判定必须晚于所有专项刷新，且严禁用 `bBeaconSuppressed` 当“已消费”判据**：
  - `ADungeonRandomEventNode::RefreshVisualAssets()` 中必须在全部 `Refresh*Visuals()` 之后再计算 `bShouldShowBeacon`，避免专项刷新关闭的光柱（如藏宝库外裂壁、未解锁内宝箱、已安抚/死亡研究员）在函数末尾被重新点亮；
  - `BeginPlay()` 对子宝箱预置开盖态时，必须严格检查真实消费状态（`bConsumedOnServer || IsCompletedFor(LocalPC)`），绝不能用 `bBeaconSuppressed` 替代——否则锁定阶段隐藏光柱的未开宝箱在客机生成瞬间就会被误判为已开盖并永久跳过开盖动画。
- **游荡事件 NPC 客机平滑插值禁止每帧硬覆写**：
  - 类似 `lostResearcher` 服务端权威寻路、通过 `FVector_NetQuantize` 复制局部偏移的游荡事件，客机 `Tick` 用 `VInterpTo / RInterpTo` 平滑跟随时，`Refresh*Visuals()` 仅在首次初始化、权威端或非游荡态才直接写死坐标，且 `Tick` 仅在步态动画切换时刷新外观（杜绝每帧硬写离散复制值抵消插值导致客机卡顿瞬移）；`OnRep_EventConfig` 与 `OnRep_LostResearcherState` 均需在游荡态补开 `SetActorTickEnabled(true)`。
- **逐房网格选择字段回调与破壁 Multicast/OnRep 竞态保护**：
  - 当事件节点需依据 `RoomCode` 加载逐房贴合网格（如 `SM_CAV_T_M{9,10,11,19}_Vault_FissureSkin`）时，`RoomCode` 必须标 `ReplicatedUsing = OnRep_EventConfig` 防分包错序错载回退皮；
  - 破壁演出若先在客机收到 `OnRep_TreasureVaultState(1)` 隐藏裂壁再收到 `MulticastPlayTreasureVaultWallFX(true)`，需在 `Multicast` 置 `bAnimatingVaultBreach = true` 后立即补调一次 `RefreshTreasureVaultVisuals()` 确保震裂动画期间壁面可见，迟到加入客机则直接由 `OnRep` 走稳态无碰撞通行。
