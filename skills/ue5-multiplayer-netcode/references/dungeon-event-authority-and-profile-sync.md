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
  3. **全局共享节点侦察广播全队**：地牢随机事件节点为全队一次性共享节点，触发 `RevealMapDepth > 0` 时遍历 `World->GetPlayerControllerIterator()` 向所有玩家调用 `ClientRevealDungeonMapNodes(RevealMapDepth)`，避免仅触发者开图而队友失明。
  4. **专用服零表现预算**：`NM_DedicatedServer` 下严格跳过 3D 体积活火、Niagara 毒雾/火星、点光源与 2D 提示音效，同时保持权威逻辑、碰撞、状态复制与 `ForceNetUpdate()` 完整。
