# 地牢随机事件服务端权威结算与客机档案同步规范

> 适用范围：地牢随机事件、按次数消费的状态、客机档案及跨玩家/世界掉落。实现入口：[权威节点](../../../Source/FPSGAME/Dungeons/DungeonRandomEventNode.cpp)、[结算](../../../Source/FPSGAME/UI/ColdSteelDungeonRewards.cpp)、[客机检查点](../../../Source/FPSGAME/UI/ColdSteelProfileRuntime.cpp)。

## 1. 服务端准入锁保 `FormulaBuffs`（防客机上行擦除）

- 定时事件增减益（如 `canaryAlert`、`mineSpiritFavor`、`eternalTorchGrace`、`hearthWarmth`、`mineGasPoison`、`steadyBreather`、`foremanDebtMark`）归属**服务端权威拥有**。
- 在 `Source/FPSGAME/Multiplayer/ColdSteelPlayerProfileAdmission.cpp` 中，必须锁定：
  ```cpp
  Adopted.FormulaBuffs = Prev.FormulaBuffs;
  ```
  防止旧上传覆盖服务端刚刷新的状态或恢复已消耗的 `EventChecks`。若客机灵魂余额变化，以 `DungeonEventSouls` 记录本次目标库存版本。旧上传的 `CampfireInventoryRevision` 落后于该回执时保留服务端余额；加款、扣款还要维护各自累计账本。按玩家复用一个回执键，不按每次重试增加键。

## 2. 客机部分合并路径与 HUD 即时刷新

- `ColdSteelPlayerProfileSync.cpp::OnRep_MirrorBlob` 收齐分块后先核对所属 Pawn。普通库存请求仍在途时保留完整包和 `bMirrorReady`，交给 Tick 在应答后处理。不要连等待镜像本身的营火请求一起阻塞。
- `SyncRuntime()` 后取一次当前快照。镜像库存版本较旧时保留本地物品、领取记录和 `FormulaBuffs`；可采纳的物品按 `InstanceId` 建表对齐装填状态，避免嵌套扫描。只有可能整包采纳时才序列化比较。部分合并时：
  1. 在 `if (bCampfireInventoryChanged)` 块内同步采纳 `Merged.Mana = Save->Profile.Mana;`（避免事件回蓝被客机本地旧蓝量覆盖）；
  2. 采纳通过版本保护的 `FormulaBuffs`；比较状态变化时必须包含 `Battles` 与 `EventChecks`，不能只比较数组长度、ID 和时间；
  3. `AdoptNetMirror` 后执行 `SyncDungeonBattleTiles()`，将 `bFormulaBuffsChanged` 纳入 `NotifyChanged()` 条件。

## 3. 远端客机事件结算原子提交与装备槽同步

1. **准入**：在服务端重新核对节点、选项、距离、存活、房间和转场令牌。`ColdSteelAuthority::ForPawn` 的 `RuntimePawn()` 必须等于当前受控角色；远端还要确认 `PlayerState`、影子档和非空 `CampfireGuestSlot()` 一致。换人、档案未就绪、库存占用或前次存档未确认时拒绝结算，禁止回退到主机档。
2. **准备**：用 `const UColdSteelStatusModel*` 重载掷骰，避免可写重载当场扣次。将供品、灵魂、`StageDungeonCheckCharge`、`StageDungeonBuff`、生存值、奖励与领取键放到同一份候选档。先扣旧次数再写新状态；无 RunId 时由节点保证一次性。
3. **只提交一次**：`CommitDungeonEvent` 再核对归属、版本和重复领取。普通客机由该函数增加一次版本并用 `CommitGuestCheckpoint` 保存到所属槽；多人满包统一交 `CommitProfileWithDrops` 写玩家和世界日志，由日志路径推进版本。单机满包将掉落写入候选档，`CommitState` 成功后才 `RefreshDrops()`。
4. **发布**：成功后同步状态卡、装备外观与客机镜像（`NotifyWarehouseUpgradeCommitted`），再消费节点、锁门、发布变身/开箱等状态。失败补偿见[事件重试与回滚](../../ue5-world-interaction/references/dungeon-random-event-pipeline.md#84-权威结算与可重试事件)。专服保留碰撞、状态与复制，跳过灯光、材质、音效和粒子。
5. **侦察**：触发者的 `ClientDungeonRandomEventResult` 携带深度和会话号；仅向其他在地牢且未转场的队友发 `ClientRevealDungeonMapNodes(..., false, ...)`。会话失效仍可同步地图，不得抢焦点或关闭新卡。

用户要求验证时，用独立 `-UserDir` 和测试档执行 `ColdSteelDungeonFogCheck -EventSettlement -NullRHI`，另跑 `-NetworkLifecycle`。前者直接调用收包处理器模拟乱序和旧版本；没有 NetDriver 时，两者都不能证明真实传输、丢包重连或双端输入。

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

## 6. 神像百分比最大生命值防截断、客机赐福反馈与传送门/动态神像原子同步（`2026-12-13`）

- **有效最大生命值钳位铁律（防单机存盘截断 & 客机每 2 秒掉血回弹）**：
  - 当神像赐福（如大母神 `shrineMagnaMater` `maxHpPercent +15%`）或定时 `FormulaBuffs` 提升玩家最大生命上限时，[ColdSteelProfileRuntime.cpp](../../../Source/FPSGAME/UI/ColdSteelProfileRuntime.cpp) 的 `PersistState` / `StageTraining` 与 [ColdSteelPlayerProfileAdmission.cpp](../../../Source/FPSGAME/Multiplayer/ColdSteelPlayerProfileAdmission.cpp) 的 `AdoptGuestUpload` **严禁**使用裸 `ResourceMaximum(State, false)` 钳位 `State.Health`；
  - 必须统一通过 `EffectiveMaxHp`（基础上限 × `(1 + ShrineEffectForProfile("maxHpPercent", P) + FormulaBuffs.maxHpPercent)`）执行上限钳位，且在 `ClaimShrine` 中不与 `PersistState` 重复叠加新增血量增量。
- **客机赐福 HUD 即时同步与专有 Toast**：
  - [ColdSteelNetworkInventory.cpp](../../../Source/FPSGAME/UI/ColdSteelNetworkInventory.cpp) 收到 `Reply->bWorldAction` 应用最新 `DungeonRun` 后必须调用 `UStatusEffectsComponent::Notify(RuntimePawn())`，让远端客机立刻点亮顶部神像赐福 Buff 图标；
  - [ColdSteelInventoryRequests.cpp](../../../Source/FPSGAME/Multiplayer/ColdSteelInventoryRequests.cpp) 在 `ClientInventoryReplyChunk_Implementation` 中对 `EColdSteelInventoryAction::Shrine` 成功回复专用显示 `<神像名> · <赐福名>` + 完整效果文案（`✦`），避免退化为通用 `"联机物品操作"` 提示。
- **传送门专用服隔离与同帧 RPC 去重**：
  - [SceneTestPortal.cpp](../../../Source/FPSGAME/SceneTestPortal.cpp) 的 `BeginPlay` 须用 `if (GetNetMode() != NM_DedicatedServer)` 守卫 `EnableInput`，并统一经 `UsePortalForController(APlayerController*)` 与 `LastInteractFrame == GFrameCounter` 同帧去重，防止新版交互器与旧版 `InputComponent` 绑定同帧双发 `ServerTeamTravel` RPC。
- **动态营地神像单原子 `USTRUCT` 复制**：
  - [MineCavernCampStation.h](../../../Source/FPSGAME/Dungeons/MineCavernCampStation.h) 的 `AMineCavernCampShrineActor` 将 `RunId`、`ShrineSeed`、`FaceTarget`、`StatueScale` 打包进单个 `FMineCampShrineIdentity`（单 `OnRep_ShrineIdentity` 且拒绝 `FreshSeed == 0`），确保 Late-Join 客机单包到位，零半更新错款/朝向偏移。

## 7. 流式共存地牢单人汇合、跨房间共享经验灵魂与多地图隔离（`2026-12-13`）

- **单人先入与后续队友汇入同一活动地牢**：
  - [ColdSteelTeamTravel.cpp](../../../Source/FPSGAME/Multiplayer/ColdSteelTeamTravel.cpp) 中 `const bool Individual = ReturnToHub || EnterDungeon;` 保证首位进地牢的玩家独立建立 `ADungeonRoomState::Instance`，留在主神空间或温带丘陵的队友不受强拉；后续队友再入同一入口时自动复用该活动 `Instance` 汇入同一局地牢；最后一名地牢成员返程或在 [ColdSteelNetWorldSubsystem.cpp](../../../Source/FPSGAME/Multiplayer/ColdSteelNetWorldSubsystem.cpp) `OnLogout` 清零 `bInDungeonRoom = false` 后，权威 `UDungeonRoomSubsystem::Tick` 自动回收卸载子关卡。
- **全地牢跨房间共享经验与灵魂（严格零跨图串奖）**：
  - 所有击杀（枪械/近战/弓/DoT/12 系法术）统一经 [ColdSteelSkillCombat.cpp](../../../Source/FPSGAME/Skills/ColdSteelSkillCombat.cpp) `AwardKillByOwner` 在权威端分发：
    - 流式共存房（`UDungeonRoomSubsystem::Supports(World)`）：要求 `Victim` 属于地牢且 `KillerPS->bInDungeonRoom == true`，仅遍历 `OtherPS->bInDungeonRoom == true` 的队友；留在丘陵或主神空间的队友严格获得 0 经验、0 灵魂，野外击杀亦不共享给地牢内玩家。
    - 独立地牢图（`L_Dungeon_Randomized` / `L_QuarryCavern_Subject` / `L_HedgeMaze_Subject`）：向同图其他在线 `PlayerController` 共享。
  - [ColdSteelProfileRewards.cpp](../../../Source/FPSGAME/UI/ColdSteelProfileRewards.cpp) `AwardSharedDungeonKill` 按角色 `RewardedVictims` + `DungeonLayout::RecordKill` 去重，发放角色经验、灵魂、升级与坐骑经验，不增加武器/法术熟练度、击杀计数或白玉/人参/野火等击杀者专属触发；远端客机通过 [ColdSteelPlayerProfileSync.cpp](../../../Source/FPSGAME/Multiplayer/ColdSteelPlayerProfileSync.cpp) `NotifySharedDungeonReward()` 以 0.25 s 合并防抖强制推送 `ShadowModel` 镜像（死亡复活期间亦先入账，重生挂接 Pawn 后立即同步）。
- **双宿主（主神空间 + 温带丘陵）流式共存隔离清单**：
  - [DungeonRoomSubsystem.cpp](../../../Source/FPSGAME/Dungeons/DungeonRoomSubsystem.cpp) 同时托管 `DayNight_Lighting ↔ L_Dungeon_Randomized` 与 `L_ForestPathVillage ↔ L_QuarryCavern_Subject`；未入洞客机 `ApplyInstance` 置空 `Desired` 零内存/渲染开销。
  - [MineCavernDungeonGenerator.cpp](../../../Source/FPSGAME/Dungeons/MineCavernDungeonGenerator.cpp) 在流式模式下将目录根口、预留盒、营地坐标与 R8 女神像复活点平移 `DungeonOffset(200000,0,50000)`，所有动态生成物/事件/怪物/VFX（含 `MineCavernProgressionSubsystem` / `MimicCallerEncounter` / `DungeonRandomEventNode`）必须设置 `SP.OverrideLevel = CavernLevel` 防止子关卡卸载后残留在 `PersistentLevel`；流式模式仍分帧物化但绝不对未入洞的听服房主调用 `Loading->BeginDungeonPreparation()`。
  - [ColdSteelWorldNetwork.cpp](../../../Source/FPSGAME/Multiplayer/ColdSteelWorldNetwork.cpp) 遍历 `AVoxelBuildWorld` 时必须跳过 `UDungeonRoomSubsystem::IsDungeonActor(*It)`，防止白崖深窟 R8 瞬态工作台/篝火世界劫持丘陵建筑同步快照；[TemperateHillsStreaming.cpp](../../../Source/FPSGAME/WorldGeneration/TemperateHillsStreaming.cpp)（含 `HeldPawns` 前沿定身）、[WildlifeSubsystem.cpp](../../../Source/FPSGAME/Monsters/WildlifeSubsystem.cpp)、[HillsNightRaidSubsystem.cpp](../../../Source/FPSGAME/WorldGeneration/HillsNightRaidSubsystem.cpp)、[DungeonSpawnAudio.cpp](../../../Source/FPSGAME/Dungeons/DungeonSpawnAudio.cpp) 与 [FPSCombatHealthComponent.cpp](../../../Source/FPSGAME/Monsters/FPSCombatHealthComponent.cpp) 均按 `IsDungeonPawn` 隔离；[TemperateHillsWorld.cpp](../../../Source/FPSGAME/WorldGeneration/TemperateHillsWorld.cpp) `RecordMineCavernClearAuthority` 在流式模式下直写活体 `ATemperateHillsWorld::SetVillageRebuildStateAuthority` 即时推进修女主线。
