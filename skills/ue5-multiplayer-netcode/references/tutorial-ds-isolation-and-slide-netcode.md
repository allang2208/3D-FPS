# 新手教程专用服/客机隔离与即时冲刺滑铲联机预测规范

本文沉淀 `NewPlayerTutorial20261204`（含联机/专服终审）与 `MovementDualWieldTuning_20261202`（2026-12-06 即时冲刺滑铲续调）中的可复用联机与移动网络契约。

## 1. 专用服（`NM_DedicatedServer`）空档案防误启新手教程铁律

- **根因**：`NM_DedicatedServer` 没有本机人类玩家，其 `UColdSteelStatusModel` 默认空白档案（`SavedStage == 0`）。若启动逻辑或视角/任务查询直接把“本地档 `Stage == 0`”当作“首次进图需要开启新手教程”，专用服会在开服时生成封锁空气墙、冻结 `AFPSWeatherManager` 世界时钟、刷出教程僵尸与光柱，并触发 `PreLogin` 拒绝所有玩家加入。
- **硬性守卫**：
  1. 教程自动启动（`AutoBeginIfNeeded` / `TemperateHillsWorld`）、活跃判定（`IsTutorialActive`）、本地存档落盘（`PersistStageToLocalProfile`）及视觉光柱生成（`SpawnBeacon`）必须显式屏蔽 `NM_DedicatedServer`（`World->GetNetMode() == NM_DedicatedServer`）与 `NM_Client` 的本地档回退。
  2. 单人/主机教程推进至终态 `Completed (255)` 后，`Tick()` 必须在首行零开销快返（完成一次性空气墙/光柱/残留怪清场后不再执行任何世界查询）。

## 2. 房主新手教程期联机客机三层禁入与双端对称强制对话

- **统一权威查询**：由单一入口 `UNewPlayerTutorialSubsystem::ShouldBlockMultiplayerGuestJoin(World, &OutReason)` 统一覆盖「活跃教程、房主待完成教程、F6 新玩家测试沙盒」三类场景，并串联三层防线：
  1. **握手前拦截**：在基类 `AFPSGAMEGameMode::PreLogin`（自动覆盖 `ATemperateHillsGameMode` / `AFPSNetGameMode`）直接拒绝远端客机并返回明确原因，杜绝生成 Pawn/PlayerState 与状态污染；
  2. **兜底退房**：在 `UColdSteelNetWorldSubsystem::OnPostLogin`（主机放行之后）兜底拦截无缝切图或异常晚连客机并退回主菜单，不创建影子档；
  3. **入口门禁**：在主菜单联机主机入口 `UTransitLoadingSubsystem::MenuHostRoom` 禁止未完成教程账号开启联机房。
- **强制脚本对话的双端对称放行**：当教程推进需要在远距离强制展开 NPC 对话（如城门击杀第二波增援后升级 Lv.2 强制打开铁匠加点引导）时，客户端弹窗入口与服务端/组件距离校验 `UChapelDialogueComponent::InReach()` **必须对称认可该教程阶段的距离豁免**，且客户端打开对话前须主动收起已打开的 HUD 抽屉或技能树，防止遮挡对话卡片或触发单端校验失败。

## 3. 即时冲刺滑铲（`FLAG_Custom_2`）零首帧拉回与闪避防误触

- **消除 `NM_Client` 首帧拉回**：`FPSGAMECharacter::StartSlide()` 与 `StopSlide()` 改变本地 `bIsSliding` / `bIsSprinting` 状态时，**必须立即在同一函数内同步写回 `UFPSCharacterMovementComponent::bWantsToSlide` 与 `bWantsToSprint`**，绝不可等待下一帧 `Tick()` 同步。否则滑铲触发当帧发出的首包 `FSavedMove_FPSCharacter` 会携带旧的 `FLAG_Custom_2 = 0`，服务端拒绝进入滑铲并在下一包把客机强行拉回 1 帧。
- **零时长门槛同帧响应**：取消持续奔跑时长门槛（`SlideRequiredSprintDuration = 0.0f`，进入地面 `bIsSprinting` 即允许 `CanStartSlide()`）时，必须在 `SprintPressed()` 内立刻调用 `RefreshMovementState()`，保证玩家同一帧同时按下 `Shift + C/Ctrl` 时 `bIsSprinting` 已置位不漏判。
- **清除 `SprintPressedAt` 防极速滑铲跳误触闪避**：冲刺与轻按 `Shift` 闪避共享按键时，`StartSlide()` 入口必须同步重置 `SprintPressedAt = -1.0`，避免玩家执行“瞬时冲刺 → 滑铲 → 跳跃 → 立即松开 `Shift`”连招时落入轻按时间窗而误触发一次额外闪避。

## 4. 动态主线/伏击 NPC 复制身份、客机任务道具版本提交与停电期光柱隔离（2026-12-13）

- **绝不用 `AActor::Tags` 承载客机可读的 NPC/剧情身份**：UE 5.8 中 `AActor::Tags` 不复制到客户端。凡复用既有 NPC 类临时生成剧情角色（如东门伏击态 `AVillageCarpenterResident`「工坊工匠·劳伦斯」），必须在基类添加显式 `UPROPERTY(Replicated)` 角色标志并按 `COND_InitialOnly` 复制（生成 `FinishSpawningActor` 前置位），确保客机及晚进端在首包即可拿到正确称呼、急救门禁与专属营救对话，避免客机落入普通商店菜单卡死主线。
- **客机服务端任务发奖/扣料必须递进 `CampfireInventoryRevision++` 并强推镜像**：在权威端直接对客机影子 `UColdSteelStatusModel` 调 `AddItem()` / `ConsumeItem()` 不会递增 `CampfireInventoryRevision`，客机下一次 2 s 周期 `TickUpload` 会携带同版本号旧背包覆盖服务端，导致任务道具（魔晶块/伐木斧）消失或已扣材料（10 木材）回滚复制。权威端发奖或扣料后，客机分支必须紧跟 `Model->CommitCampfireState(Model->Snapshot(), WorldKey, PS->CampfireGuestSlot())` 与 `PS->NotifyWarehouseUpgradeCommitted()`（其内部置 `bForceOwnerMirror = true` 立即下推镜像），单机主机与客机统一零丢件/零复制。
- **强制救起对话防 `OnRep` 竞态闪帧**：服务端 `ReviveFromFirstAid` 改写世界任务阶段后紧接发 `ClientOpenTutorialBlacksmith` 强制拉起对话时，客户端条件判断应绑定不可逆标志位（如 `!FlagCrystalBlockGranted && Stage <= TalkLawrenceAfterRescue`），防止 RPC 早于世界属性 `OnRep` 100 ms 到达时短暂错播后续台词或隐藏主选项；剧情 NPC 离场宜绑定关闭对话回调（配 12 s 兜底定时器），避免强行中断阅读。
- **停电期村内任务引导光柱须显式标 `Torch`**：`AChapelShrine::MaskLights()` 在城镇断电期间每 0.6 s 隐藏村内（`PadHalfX + 300`）所有未带 `TEXT("Torch")` 标签的 `ULocalLightComponent`。任何在断电阶段生成的引导光柱点光（如修女教堂入口提示光）须同时在 Actor 与 Light 组件添加 `TEXT("Torch")` 标签并设 `VolumetricScatteringIntensity = 0.f`。

## 5. 主线任务客机中途加入权威同步、防回退房主档案与骑马 NPC 定时器/性能卫生（2026-12-13）

- **联机主线进度严格以主机复制状态为唯一真相**：`NM_Client` 端对话开场判定（如 `UChapelDialogueComponent::ShouldPlayFirstMeetIntro`）严禁读取客机本地 `UColdSteelStatusModel::HasHeardNunWorldIntro()`，而须直接查询主机复制的 `ATemperateHillsWorld::VillageRebuildQuest` 与 `NewPlayerTutorialState`；客机完成开场交互时绝不写入 `SetHeardNunWorldIntro(true)` 以防污染客机单机档；服务端 `ServerOpen` 仅允许 `PC->IsLocalController()`（房主本人）用个人档案标志自动跳过开场，杜绝老玩家客机越权推进新手房主进度。
- **服务端解析玩家档案严禁把未就绪客机回退到房主 `GameInstance`**：辅助函数（如 `ResolveModelForQuestPC` / `ResolveStableModelForPC`）在 `ColdSteelAuthority::ForPawn(PC->GetPawn())` 为空时，仅当 `(!PC || PC->IsLocalController()) && NetMode != NM_DedicatedServer` 才允许回退 `GI->GetSubsystem<UColdSteelStatusModel>()`；对非本地客机 `PC` 必须返回 `nullptr`，防止在听服环境下误把客机的领物/扣料/赠马写入房主个人档案。
- **首包/晚进（`bGenChanged`）与实时阶段跃迁严格分流**：任务子系统 `NotifyWorldStateChanged` 收到 `bGenChanged == true`（读档或客机中途加入首包）时，不得借 `PrevStage = Locked` 落入实时跃迁分支误弹第一章任务一横幅；应仅执行 `SelectTask(MainTaskId)`，在 `NM_Client` 弹出单条「已同步主机主线进度 · 当前任务」提示后早退。客户端若收到复制时尚未完成确定性村庄落位（`!VillageSite.bPlaced`），置 `bGuidanceBeaconDirty = true` 并在 `Tick` 中落位即补刷光柱；遇到客机晚进时缺失前置坐骑（如 `HorseTutorial` 阶段 `MountRoster.Horses.IsEmpty()`），顶部横幅显示主机进度等待提示并阻断无马客机误发完成 RPC。
- **全队幂等发奖与骑马战斗 NPC 瞬态表现防泄漏**：主线关键工具（伐木斧/十字镐）与答谢坐骑（按 `MakePerkinsGiftHorseId(ProfileId)` 确定性 GUID）向全图在线队友幂等发放并紧跟 `PS->NotifyWarehouseUpgradeCommitted()`；客户端瞬态飞行箭矢/抛射体循环定时器严禁使用栈局部 `FTimerHandle` 无限空转，必须持有 `TSharedRef<FTimerHandle>` 在销毁/到达时 `ClearTimer`，复现网格复用已缓存 `UStaticMesh*` 杜绝逐发 `LoadObject`，服务端延时命中回调严禁裸 `[this]` 捕获（改 `TWeakObjectPtr`）；远距 NPC 骨架组件同步开启 `bEnableUpdateRateOptimizations`、`OnlyTickPoseWhenRendered`、`bReceivesDecals = false` 与 `CullDistance`，专用服 `BeginPlay` 关闭骨架组件 Tick。
