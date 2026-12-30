# 玩家↔怪物防穿模包络、镜头护盾与全攻击统一兜底击退规范

> **第一条（FPSGAME）　文件位置与引用路径。** 先从[制作目录与功能索引](../../../Docs/Production/README.md)和[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)定位对应入口；本规范对应运行时核心 `Source/FPSGAME/Movement/EntityBodyContact.{h,cpp}`、自动化审计 `Source/FPSGAME/Movement/EntityContactAuditCommandlet.{h,cpp}`、统一击退落点 `Source/FPSGAME/Monsters/FPSCombatHealthComponent.cpp` / `MonsterCombatComponent.cpp` / `MonsterMeleeKnockback.cpp` 与 1P 镜头回弹 `Source/FPSGAME/Characters/FPSPlayerBodyCamera.cpp`。

---

## 1. 四层防穿模体系（`UEntityContactSubsystem`）

传统仅放大怪物根 `CapsuleComponent` 会直接破坏窄门/地牢 NavMesh 寻路；且把玩家和怪物互设 `ECR_Block` 会导致高机动飞扑、翻滚、跳劈与冲刺卡死。FPSGAME 采用**零改根胶囊、四层解耦**架构（默认 `fps.Combat.BodyContactScope=2` 全 50+ 怪物开启）：

1. **L1 轻量多珠体包络（Multi-Bead Soft-Body Envelope）**：
   - 保持根胶囊紧凑不阻 NavMesh；每只活体注册 1–3 个局部骨骼/偏移球体包络（如四足狼/鹿/马按前胸/中躯/后臀 3 珠），带质量分层（`Light / Standard / Heavy / Immovable`）。
   - `AStableRidingHorse` 注册 3 珠 `Heavy` 包络，并对当前骑手双向自豁免（下马瞬间立即恢复接触防穿马肚）。
   - **数据结构性能门禁**：必须维护 `TMap<TWeakObjectPtr<AActor>, int32> EntityIndexMap` 实现 `O(1)` 查询/更新，并用帧号节流 `PruneDeadOrInvalidEntities()`（每帧至多扫一次，严禁每次查询线性扫描全列表）。
   - **动态蹲伏半高与死态零帧注销**：玩家包络实时读取当前 `Capsule->GetScaledCapsuleHalfHeight()` 以支持蹲伏下钻高体怪物拱腹；`UFPSCombatHealthComponent::ApplyPlayerDeath()` 死亡当帧立刻从 `UEntityContactSubsystem` 注销，防止活怪把玩家尸体顶出墙体或产生空气墙。
2. **L2 墙/悬崖守卫平滑推离 + 冲刺包络截断**：
   - 水平分离冲量采用 `Sweep` 推离并校验落点硬表面/悬崖地板，避免被怪挤入墙内或无预警推下悬崖。
   - **CMC 客户端回放确定性守卫**：`UFPSCharacterMovementComponent` 仅在 `!bClientUpdating` 时注入包络推离位移，严禁在网络预测重放阶段叠加非确定性邻居偏移造成客机橡皮筋抖动。
   - **冲刺/突进截断**：凡依赖 `AddActorWorldOffset` 或冲锋位移的怪物攻击（`BlueCrystalKnight`、`MimicSpriteBoss`、`HammerMinerZombie`、`ScorchedFireMage`、`SymbioticHeartGrabComponent` 等）必须走 `ClampMeleeLungeDelta()`；玩家主动突进/近战前冲（`FPSMeleeLungeMovement.cpp` `bMeleeDashMomentum` / `ApplyMeleeLungeStep`）必须走 `ClampPlayerLungeDistance()`，从根源阻断单帧大步长直穿躯体。
3. **L3 客户端独占相机护盾（`HeadCamShield`）+ 1P 镜头快收慢回**：
   - 大体型/低头撕咬怪（`ForestWolf`、`AshenHornbearer`、`ChestSerpentElite`、`SpiralPillarM14`、`BlueCrystalOreSpider`）在头/颈/胸骨挂载客户端独占 `HeadCamShield` 球体：`ECollisionEnabled::QueryOnly`、仅对 `ECC_Camera = ECR_Block`、对 `ECC_Visibility = ECR_Ignore`（防挡射线拾取/瞄准）。
   - **专用服与 PIE 专服严格跳过**：创建与更新前必须同时守卫 `NM_DedicatedServer || IsRunningDedicatedServer() || (GI && GI->IsDedicatedServerInstance())`。
   - **1P 镜头避穿插插值**：`FPSPlayerBodyCamera.cpp` 在检测到前方近距离相机压缩时采用「快收（立即防穿模入嘴）+ 慢回（指数 `VInterpTo ~18/s`）」防镜头高频闪烁。
4. **L4 统一引用计数穿透租约（`FPawnPassthroughLease`）**：
   - 所有合法穿身技能（森林狼高弧飞扑、玩家闪避翻滚、突刺穿透、冲锋技能等）禁止各自散乱开关 `SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore)`，必须统一向 `UEntityContactSubsystem` 申请/释放带 TTL 兜底的 `FPawnPassthroughLease`，在穿透期间仍保持对 `ECC_WorldStatic / ECC_WorldDynamic` 的硬表面阻塞防穿墙，落点统一经 `FindSafeNonOverlappingSpot()` 校验。

---

## 2. 包络感知近战攻距（防加防穿模后宽体怪空挥）

引入实体包络后，若怪物仍沿用旧版「中心到中心」写死停步/命中距离，宽体怪物（如 `AAshenHornbearerLord`、四足野兽）会被包络挡在旧命中半径之外导致频繁空挥：

- 用 `ComputeMinCombatStopRange` 定互斥下限。`UEntityContactSubsystem::ComputeEnvelopeAwareHitReach(Attacker, Target, BaseCenterReachCm, MinSurfaceSwingCm)` 取基础中心触及距离与「当前方向包络前缘＋目标半径＋非负表面挥击余量」的较大值。已计入的包络和倍率不可再加一次。真实武器、牙齿或肢体接触仍按原几何与遮挡判定，详见[近战垫步与接触判定](monster-melee-footwork.md)。
- **实时可视化排障**：命令行 `fps.Combat.BodyContactDebug 1` 可现场渲染全部活跃实体包络珠、穿透租约与分离矢量。

---

## 3. 双端全攻击统一兜底击退（`fps.Combat.UnifiedFallbackKnockback`）

全游已有大量独立招式自带精细击退/击倒/抓举/弹反；为保证其余普通攻击也有扎实打击位移且**绝不重复叠加或破坏既有机制**，采用**权威次帧延迟兜底**架构（默认 `fps.Combat.UnifiedFallbackKnockback=1`）：

1. **怪→玩家（`UFPSCombatHealthComponent`）**
   - 仅在通用击退会把玩家提前推出连续攻击时，中间段使用 `UMonsterComboContact` 跳过通用兜底，保留近战防御与反馈。收尾和刻意设计的击退追打仍按各自招式处理。
   - 伤害结算记录当帧待兜底脉冲；下一 Tick 检查本帧是否已触发 `LaunchCharacter`、`UFleshHandPushComponent`、`RecordKnockback()`、`UPlayerKnockdownComponent`（如圣鹿 `SpinHindKick` 接入 `BeginBuckOff(PushDir, true)`）、抓举/压制、DoT/环境生存伤或免疫态。
   - 若均未触发，才施加经过悬崖硬表面检测的轻量水平兜底击退，并通过 `ClientApplyUnifiedKnockback` Reliable RPC 与客机锁步同步。
   - **关键约束**：凡自身已执行显式击退/击倒的怪物攻击（如 `AForestWolfMonster::OnAttackLanded`、`AAshenHornbearerLord` 旋踢），命中当帧务必调用 `RecordKnockback()` 或进入 `UPlayerKnockdownComponent`，明确通知兜底器跳过。
2. **玩家→怪物（`UMonsterCombatComponent`）**：
   - 同理次帧检查是否已触发 `ReceiveMeleeKnockback`、`ReceiveDirectedKnockback`、`ReceiveKnockdown`、`ReceiveParry`、聚怪拉扯（`MonsterFormationPull`）、抓举、处决、DoT 或免控态；未触发时施加 `< 75 cm` 的轻量受击位移（保留韧性/破防阈值与重甲霸体权重，不越权打断大招）。

---

## 4. 无头 Commandlet 自动化验收铁律（`EntityContactAudit`）

用 `UnrealEditor-Cmd.exe ... -run=EntityContactAudit -NullRHI -NoSound` 自动化验收战斗/接触/击退逻辑时，必须遵守两条 UE 5.8 无头世界铁律：
1. 在 `World->InitializeActorsForPlay(URL)` **之前**显式调用 `World->SetGameMode(URL)`，否则无 `GameState/Authority` 环境会让所有权威伤害与时钟检查失效。
2. 测试生成的未受控 Pawn 必须设 `MoveComp->bRunPhysicsWithNoController = true`，否则 `UCharacterMovementComponent` 不会步进速度/击退位移。
