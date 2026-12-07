---
name: ue5-multiplayer-netcode
description: FPSGAME 联机源码入口、服务器权威、档案传输、动作复制与生命周期约束；按当前实现维护，不以历史测试笔记代替运行合同。
---

# 联机开发规则

**第一条（FPSGAME）　文件位置与引用路径。** 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

1. 遵守工程 `AGENTS.md` 与 `WORKFLOW.md` 的后台开发、用户授权测试和禁止跨对话协调规则。为什么：联机历史取证命令不是每次开发都要执行的操作。
2. 联机入口使用 `Plugins/ColdSteelNet/Source/ColdSteelNet/Public/FPSNetGameMode.h` 的 `AFPSNetGameMode`，继承 `AFPSGAMEGameMode`；World 层接入见 `Source/FPSGAME/Multiplayer/ColdSteelNetWorldSubsystem.*`。为什么：当前插件没有旧笔记所写的 `AOnlineGameMode`、`AMultiplayerStart` 或占位玩家类。
3. `UColdSteelNetConnectSubsystem` 是 `-MPConnect`/`-MPConnectDelay` 的延迟连接辅助，按 `Initialize`/`TryConnect` 实现使用；不把它当常驻 GPU 预热服务。为什么：当前代码通过 GameInstance 定时器发一次 `open`，没有旧文的 `OnMapLoad` 预热协议。
4. 冲刺、ADS、滑铲、架枪意图沿用 `FSavedMove_FPSCharacter` 的 `FLAG_Custom_0..3`；打包、恢复及 `CanCombineWith` 同步维护。为什么：移动预测需要按同一份意图重放，拆成无关 RPC 会破坏时序。
5. 闪避位移沿用 `FPSDodgeMovement.cpp` 与 `FPSDodgeRootMotionSource.*`，保留 `PrepareRootMotion` 的区间积分。为什么：当前实现按时间段累计位移，不能凭旧笔记补入不存在的派生类重载或改成逐帧常量位移。
6. 玩家本地档案由 `UColdSteelStatusModel` 维护，服务器远端玩家使用 `AColdSteelPlayerState` 的影子档；数值按 `ColdSteelAuthority::ForPawn` 或 `GetNetShadowProfile` 的实际归属读取。为什么：直接使用本机 GameInstance 会把主机装备数值套给客机或目标。
7. 档案传输沿用 `ServerSubmitProfileChunk` / `ClientReceiveProfileChunk` 与 `ColdSteelProfileTransfer.*`；保留 `MirrorBlob` 的拥有者传输语义及当前块大小、序号、长度限制。为什么：当前实现是有界字节块传输，不存在旧 `UColdSteelSkillModel` 的 4 KB shard 协议。
8. 客机档案先经 `SanitizeGuestProfile` 消毒再合并；目录数值、服务器账本与投影剥离见 [服务端回执与准入](references/server-authority-receipts.md)。为什么：实例快照及客户端上传不能覆盖服务器已经确认的资源与权威数值。
9. 命中走 `ServerReportHit`、服务器校验和 `ClientConfirmHit`；伤害、弹药、攻击语义、骨骼与 LOS 由服务器重建。为什么：本地表现命中和客户端声明不能替代权威结算。
10. 重击、弓拉弦、冲刺、连段、格挡及副手攻击分别使用已有授权轮次与回执，按 [服务端回执与准入](references/server-authority-receipts.md) 和 [副手近战](references/offhand-melee-retiming-and-item-snapshots.md) 维护。为什么：重复包、错实例和跨 Actor 乱序不能产生重复扣费、无蓄力伤害或无限弹反。
11. 施法入口按 `ServerCastSpell` / `ClientCastResult` / `ExecuteCastRequest` 的当前声明接入，并阅读 [持续魔法的联机状态与收尾](../ue5-skill-magic-workflow/references/persistent-magic-network.md)。为什么：旧 `ClientRequestCast → ServerCastBegin → ServerCastRelease` 不是当前 RPC 接口，资源支付与离场收尾必须跟随现有状态机。
12. 本机表现按 `IsLocallyControlled()`，结算按 Authority，专服跳过纯音画；符文剑保留当前客户端初始化与权威请求链。为什么：旧“符文剑在 NM_Client 整体不 Tick、只有主机可用”已不符合 `RuneSwordComponent::BeginPlay`。
13. 身体上行沿用 `ServerBodyTransition` / `ServerBodySnapshot` 和 `AcceptBodyPresentation` 消毒，下行由 `SampleRemoteAuthorityState` 汇合；复制服务器起点与阶段时长。为什么：远端表现要能恢复晚加入状态，不能让客户端表现字段改写玩法事实。
14. 旧 `ServerReportBodyAction` / `ServerRecordAction` 仅列为待清理兼容入口；未完成反射与资产引用确认前保留。为什么：当前定向源码搜索未见发起调用，但文本零调用不足以证明 UE RPC 可以删除。
15. 玩家死亡、相机归还与重生沿用 `FPSCombatHealthComponent` 和 `FPSPlayerBodyReactionCamera`；死亡不重新灌入陈旧档案快照。为什么：相机管理器跨 Pawn 存活，旧实例收尾不能黑屏新实例或撤销已确认死亡。
16. 门族上行使用玩家拥有的 `UFPSDoorPushComponent`，门状态沿用 `FColdSteelDoorNetState`；保留权限、LOS、序号、动作占用和同门重试边界。为什么：客机不拥有门 Actor，直接对门发 Server RPC 无法替代已有权威交互入口。
17. 怪物离散表现沿用当前 State、序号和服务器时钟，循环音频由各端复制态驱动；奖励由权威档案结算。为什么：重放和晚加入需要可恢复状态，客户端音画不能触发重复奖励。
18. 私有钥匙等拥有者数据保留其复制条件；装备、身体与接触事件读取 [全身表现](../ue5-cpp-gameplay/references/player-world-body.md) 和 [复制终态事件](../ue5-save-load-replication/references/replicated-terminal-events.md)。为什么：拥有者可见的数据不能被其他玩家当作公共事实，短事件也不能只依赖一个易被覆盖的瞬时字段。
19. `ColdSteelNet` 的描述符和源码已在 `.gitignore` 设例外；发布仍精确列路径，不默认 `git add -f` 整个插件。为什么：当前忽略规则允许源码发布，而二进制、资源及构建产物仍应按许可和用途单独处理。
20. 构建、档案保存、源码审阅与主客机运行结果分别交付；历史命令只在用户要求相应检查时使用。为什么：已链接或旧取证成功不能证明当前版本的完整联机行为。

21. 可站立移动载具（马车/平台）与随车 NPC 的双端零抖动同步（定名 `UBoxComponent`、`TG_PrePhysics` + `AddTickPrerequisiteActor`、180° 掉头保护、客机前馈 PD、随车 NPC 覆写 `OnRep_ReplicatedMovement` 防快照互抢及动态降频），参见 [可站立载具与随车 NPC 同步](references/ridable-moving-platform-and-npc-sync.md)。为什么：缺少 Tick 顺序与前馈/快照隔离会导致乘车抖动、掉头弹飞和客机车夫瞬移。

22. 玩家把背包物品挂进世界设施（机枪塔等）时：高频数值不写复制物品结构体、`OnRep` 按外观指纹防重建、倒计时只复制服务器结束时刻；记录挂载者并在打爆／拆除／坍塌 `BeginFall`／`EndPlay` 四处退回原主；客机本地射线补曳光，服务端缓存与闲置降频。参见 [挂载物品的城防设施联机同步](references/mounted-item-defense-facility-sync.md)。为什么：逐发改复制结构体会整包重发并使客机重建枪模，按主机控制器退回会把客机物品寄给主机。

23. 距离流送外围据点（采石场/伐木场等）的营地门须生成在 `PersistentLevel` 防 NetGUID 失配，子关卡卸载重入须清 `bAppliedCompoundState`；停泊马车禁每帧无条件 `ForceNetUpdate()` 与刷脏 `ServerWorldTime`（空闲降 `0.5 Hz`、工人降 `1 Hz`）；随车 NPC 需在 `OnRep_WorkState()` 兜底同包下车坐标，客机需异步预载据点资产。参见 [外围据点流送、马车与门同步](references/outpost-streaming-wagon-and-door-sync.md)。为什么：流送边界与停泊网络风暴会造成客机丢门、下车闪回与空载带宽浪费。

24. 施法防御 NPC 与独立投射物须在 `NM_DedicatedServer` 零视觉/音频预载并同时兼容 `IsRunningDedicatedServer()` 与 `NM_DedicatedServer`（覆盖 PIE DS）；客机投射物须按 `StepDelta.SizeSquared() > 1e-4f` 守卫帧间零位移防旋转/尾焰归零抖动，关键跃迁立即 `ForceNetUpdate()`；网络剔除半径大于警戒扫描半径、双态标志必用 `OnRep`、多播音效/粒子 RPC 需做 JIP `LoadObject` 兜底。参见 [施法防御 NPC、投射物平滑与专用服零视觉预载](references/caster-npc-balcony-and-ds-zero-vfx.md)。为什么：缺少专用服视觉隔离与帧间位移守卫会导致服务端浪费内存、PIE DS 停摆和客机投射物周期抖动。

25. 怪物死亡交接、变体同步与阶段 `OnRep` 去重：权威专属组件（如 `UHumanoidKnockdownComponent::StartDeath`）仅在 `HasAuthority() && Knockdown` 时接管，远端客机不得在 `HoldClipAtTime` 后静默早退僵死，应走解绑本地装饰性布娃娃（`QueryAndPhysics` 重建刚体 + `UpdateKinematicBonesToAnim` + `AlignContainerRoot` + `RelaxJointDrives`）并在约 4 s 后定时休眠调用 `MonsterRagdollPhysics::RetireCorpseTicks`；仅生成时随机一次的变体字段（如 `DeathClipVariant`）使用 `COND_InitialOnly`；`State` 与动作阶段结构体同包到达时按 `(Phase, StartedAt)` 去重防止二次 `TransitionTo` 覆盖混合快照；纯视觉脚底高度偏移回调在 `NM_DedicatedServer` 跳过绑定。参见 [人形击飞与受限布娃娃](../ue5-monster-workflow/references/humanoid-knockdown.md) 与 [狂奔人形与飞扑](../ue5-monster-workflow/references/feral-humanoid-pounce.md)。为什么：权威专属组件在客机静默早退会让远端尸体永远停在半倒定格并被服务端骨盆拖滑，重复 `TransitionTo` 会打断动作过渡。

26. 怪物子类 `OnRep` 乱序、破土晚加入时钟与死后道具同步：当父类 `OnRep_State()` 先于子类 `OnRep_ActionCue()` 触发时，子类 `OnRep_ActionCue()` 必须重新同步当前 `AttackClip` 与 `ActiveAttackTime`（并跳过 `Serial == 0` 环绕）；远程软鞭等方向性攻击在起手锁定刻（如 `t = 0.25 s`）将 `StrikeTarget` 写入复制结构体，替代空壳 Multicast RPC；破土召唤动作通过复制 `EmergeStartServerTime` 并在 `ApplyEmergePresentation` 启用 `bCombatClock = true` 逐帧 `SetCombatTime(EmergeElapsed)` 让晚加入客机精准定位中段帧；`BeginPlay()` 需检查已死亡态以立即执行断绳/掉武器落盘，且 `NM_DedicatedServer` 跳过纯表现的尸体掉落武器 Chaos 物理生成。参见 [程序化长软鞭与矿工族模式](../ue5-monster-workflow/references/procedural-whip-and-mine-zombie-patterns.md)。为什么：UE 属性复制不保证父类与子类 `OnRep` 回调顺序，缺少服务端起点时钟与晚加入死态检查会让客机播错变体、漏播破土或看见尸体悬持武器。

27. 模块化武器联机激光与 3P 附件 `MotionSchema` 一致性铁律：凡允许在改枪台动态增删战术件/握把/瞄具/枪口/弹匣/枪托的枪族（如 AKM 现代战术枪身、Saiga12K、M24、SVCH、M249），必须同时满足两条：① `FPSPlayerBodyEquipment` 的 `Children.StableSort` 必须覆盖该枪族（按 `AssetPath|Socket|RelativeTransform` 确定性排序，消除本机改枪历史顺序与服务端最终配装顺序的差异）；② 所有卸载路径（`TacticalDeviceComponent::Configure`、`AKMAttachment::Configure`、镜桥/LPVO 环/弹鼓/后托/后握把）在禁用时必须同步 `SetStaticMesh(nullptr)`（仅换弹期暂时隐藏的已装弹鼓除外），并由 `SetGunsmithTactical::MountReady` 与 `UGunsmithSystem::Normalize()` 双重校验前置枪身。参见 [传说枪身导轨门控、贴轨握把拆分与非破坏整臂适配](../ue5-weapon-workflow/references/akm-modern-chassis-rail-and-grips.md)。为什么：`CaptureEquipment` 按非空 `StaticMesh` 收集 `Weapon.Parts` 并以 CRC32 生成 `MotionSchema`，缺排序或卸载残留旧 Mesh 会导致主客机 `PartIndex` / `MotionSchema` 错位，远端激光样本被静默丢弃并引发 3P 部件残影。

28. 地牢随机事件服务端权威结算与客机档案同步铁律：`ColdSteelPlayerProfileAdmission` 必须锁定 `Adopted.FormulaBuffs = Prev.FormulaBuffs` 防客机上行擦除服务端定时增减益；`ColdSteelPlayerProfileSync` 部分合并路径须同步采纳 `Merged.Mana` 与 `Merged.FormulaBuffs` 并在 `AdoptNetMirror` 后立即调用 `SyncDungeonBattleTiles()` 与 `bFormulaBuffsChanged` 刷新 HUD；`ADungeonRandomEventNode::ResolveChoiceOnAuthority` 须在远端客机结算尾部统一原子递增 `CampfireInventoryRevision` 并推镜像，消耗已装备槽（`Place==1`）供品后立即 `ApplyColdSteelProfile` 消除残影，且共享节点触发 `RevealMapDepth > 0` 时遍历全队广播 `ClientRevealDungeonMapNodes`。参见 [地牢随机事件服务端权威结算与客机档案同步规范](references/dungeon-event-authority-and-profile-sync.md)。为什么：遗漏版本号递增或部分合并字段会让客机掉落物、回蓝与 10 分钟事件状态卡被本地快照静默回滚。

29. 村庄双态商铺工作台与巡店 NPC 客机复制防竞态铁律：① `ATemperateHillsWorld::OnRep_Village*Shop()` 在 `!HasAuthority()` 早退前必须遍历刷新已复制到客机的店内工作台 Actor（如 `AHillsTailorWorkshop::ApplyVillageState()`），且工作台 `OnRep_Owner()` 须重调 `BindVillage()`，防止跨通道复制乱序导致客机工作台永久隐藏；② 巡店 NPC（如 `AVillageTailorClerk`）客机追踪 `RoamLeg` 偏差超过 `240 cm`（晚加入或相关性重入）时必须直接瞬移对齐 `Sample` 并调用 `ForceClothNextUpdateTeleportAndReset()`，避免穿柜台/展架滑行；③ 布料/细节视距门控统一调用 `VillagePresentationView::Distance`（按 `IsLocalController()`），严禁 `GetFirstPlayerController()`。为什么：工作台与世界状态位于不同复制通道、无顺序保证；长距离插值会让客机 NPC 穿墙穿柜。

30. 新手教程专用服/客机隔离与即时冲刺滑铲联机预测铁律：① `NM_DedicatedServer` 无本地人类档案，教程自动启动、活跃判定、本地落盘与光柱生成必须显式屏蔽 `NM_DedicatedServer` 与 `NM_Client` 本地档回退，终态 `Completed (255)` 后 `Tick()` 首行零开销快返；② 房主教程期通过统一查询 `ShouldBlockMultiplayerGuestJoin` 在 `PreLogin` / `OnPostLogin` / `MenuHostRoom` 三层拒绝客机，且远程强制脚本对话须在客户端与服务端 `InReach()` 双端对称放行并主动收起遮挡抽屉；③ 即时冲刺滑铲须在 `StartSlide()`/`StopSlide()` 原子同步 `bWantsToSlide`/`bWantsToSprint`（消除 `NM_Client` 首包 `FLAG_Custom_2=0` 1 帧拉回），`SprintPressed()` 即时调用 `RefreshMovementState()` 覆盖同帧 `Shift+C/Ctrl`，并在 `StartSlide()` 清空 `SprintPressedAt` 防滑铲跳误触闪避。参见 [新手教程专用服/客机隔离与即时冲刺滑铲联机预测规范](references/tutorial-ds-isolation-and-slide-netcode.md)。为什么：专服空档案会误锁全服并冻结世界时钟，延迟 1 帧写移动意图会引发客机滑铲拉回与闪避误触发。

31. 移动载具交互乘座、客机防回拉与相关性分层铁律：① `UFPSFurnitureRestComponent` 移动座椅以稳定默认子对象 `MountComponent` 本地解算（途中 0 字节位置同步），`AFPSGAMECharacter::OnRep_ReplicatedMovement()` 乘车期早退免回拉，同时为 `Pawn->GetMesh()` 与 `BodyMesh` 绑定 `AddTickPrerequisiteComponent(RestComp)` 消除 1 帧拖影；② 行进载具 `[E]` 上车改走 `ServerInteractMovingSeat(TargetMount, PreferredSlot)` RPC（`420 cm` 2D RTT 容差 + 骑马/翻滚/滑铲互斥），客机下车先吸附 `State.Exit` 再恢复碰撞，装货碰撞跳过 `IsResting` 且 155 m 视觉卸载通过 `HasSeatedPlayerOnActor` 保护乘客；③ 货运马车保持 `bAlwaysRelevant=true` + 停靠 `0.5 Hz` + `155 m` 视觉卸载（保障客机 M 键追踪与远距乘车），营地工人维持 `180 m` 网络剔除；已学技能通过 `AColdSteelPlayerState::LearnedSkillMask`（8 字节）按需预载。参见 [移动载具交互乘座与联机流送规范](references/moving-seat-wagon-riding-and-residency-sync.md)。为什么：未隔离 `ReplicatedMovement` 与服务端重扫射线会导致客机乘车橡皮筋抖动与行进中上车频繁失灵。

32. 怪物子类晚进基准属性保护、`OnRep` 时钟保真与专服资源隔离铁律：① 若子组件 `BeginPlay()` 会在晚加入时同步触发复制回调改写角色属性（如 `USecurityHatComponent::BeginPlay()` 触发 `OnRep_Dropped()` 叠加掉帽加速），子类必须在 `Super::BeginPlay()` **之前**捕获 `BaseWalkSpeed`/`BaseAttackDamage`，并在 `Super::BeginPlay()` 后补齐晚进掉帽与在途动作 Cue 同步；② 连击/重击临时覆写的 `AttackDamage` 在退出 `Attack`（含弹反/硬直/死亡）时无条件还原基准值；③ 父类 `OnRep_State(Attack)` 先于子类 `OnRep_SwingCue`/`OnRep_ArmedAttackSerial` 到达时，子类原地切 Clip 并保留当前 `ActiveAttackTime`（按攻速 `Rate` 缩放）与 `bSwingSoundPlayed`，禁止归零重播；`OnRep_ChargeState` 与 `TickCharge` 的循环倍率须严格一致；④ 子类 `EnsureAssetsLoaded()` 的纯视觉武器网格/材质/音效加载须统一守卫 `GetNetMode() != NM_DedicatedServer`。为什么：忽略组件与父子类 `BeginPlay`/`OnRep` 顺序会导致晚进客机基准移速被污染、高延迟双响音效与冲刺跳帧，并浪费专用服内存。

33. 法术触发类瞬态/持续地面 Actor、自 Buff 免疫边界与空间衰减铁律：① 服务端生成并复制到全端的瞬态爆震与持续地面特效（如 `AFPSStaffThunderBurstFX`、`AFPSStaffFlameGround`）必须复制 `NetSpawnServerTime`（取 `GameState->GetServerWorldTimeSeconds()`），客端据此换算真实 `EffectiveAge` 对齐晚进/相关性重入的剩余淡出时长并跳过过期重播；`NM_DedicatedServer` 关闭纯视觉瞬态 Actor 的 `Tick`；② 持续 Niagara 地面特效须用 `SpawnSystemAttached` 挂接根组件并在 `EndPlay()` 调用 `DeactivateImmediate()` + `DestroyComponent()`（避免超过实例上限被提前 `Destroy()` 时泄漏 `UNiagaraComponent` 与 `UThermalTargetSubsystem` 注册）；周期伤害判定改用局部 `OverlapMultiByObjectType`，禁止每跳全图 `TActorIterator<AActor>`；③ 复用音色前必须核验其资产是否自带 `AttenuationSettings`（如 `S_LightningCast1` 无衰减），无衰减音色在多人 `PlaySoundAtLocation` 必须显式传入复用或缓存的 3D `USoundAttenuation`，防止全图 2D 爆响；④ 玩家自身正面增益（如连咏、步频加速、护心减伤）严禁受 `IsImmune()` 负面免疫门控，须校验 `HasAuthority()` 并在新增/更新、叠层虚弱与 `CleanseDebuffs` 驱散后立即 `ForceNetUpdate()`；客端纯回血不回蓝路径（如 `RestoreMagicCrystalResources`）须同步 `MarkGuestProfileDirty()`。为什么：缺服务端时钟、组件显式销毁、3D 衰减或 `ForceNetUpdate` 会在多人下引发晚进闪消、组件泄漏、全图爆音、免疫期吃不到自 Buff 与客端移速拉扯。

当前源码入口：`Source/FPSGAME/Multiplayer/`、`Movement/FPSCharacterMovementComponent.*`、`Movement/FPSDodgeRootMotionSource.*`、`Characters/FPSPlayerBodyNetwork.cpp`、`Plugins/ColdSteelNet/Source/`。 为什么：把查阅范围限定在连接、移动和权威实现，避免从历史类名推断现有架构。
