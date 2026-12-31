# 死亡布料多冲突根治、步态复用上下身拆分、四足闭环追镜与弱点坐标规范（2026-12-31）

本参考沉淀自 2026-12-28 至 2026-12-31 怪物与树篱迷宫专项实战（`ADrownedNunLord`、`ABriarHoodShotgunMonster`、`AForestWolfMonster`、`ASymbioticHeartBoss`）。

---

## 1. 穿袍人形怪死亡布料僵硬根治（`ADrownedNunLord` 六重冲突模型）

长袍/修女服在死亡布娃娃阶段表现如“铁板/刚体”，根因往往是**物理资产极限、未模拟服装骨朝向、Chaos Cloth 参数、离屏 Tick 剔除与冻结顺序**多重叠加冲突：

1. **保留原骨架物理极限与抗穿透速度**：不粗暴放开脊柱/骨盆角限，保持原生关节锥角与 `MaxDepenetrationVelocity = 10` 防躯干倒地回弹撑起布片。
2. **未模拟服装骨沿真实骨轴放松**：未接入 Chaos Cloth 的下摆/袖口辅助骨，须按真实骨架 `head → tail` 骨轴（**严禁使用绑态 `-Z` 硬投影**，否则尸体平躺时下摆会向后上方倒翘穿模）贴近地面并预留小腿净空。
3. **逐实例 `UChaosClothingInteractor` 释放驱动**：进入死亡时对每个布料实例将 `AnimDrive` 归零，并将 `MaxDistanceScale` 放宽至 `1.30×`，解除活体动画驱动对倒地落布的拉扯。
4. **离屏/首帧 `ClothTickFunction` 剔除兜底**：`SetAnimInstanceClass` 切换冻尸图后若首帧离屏导致 `ClothTickFunction` 被裁剪，须补跑有限步同步结算（如 48 步）待布料自然贴地，防止玩家转头时看见僵直半空衣摆。
5. **先锁 LOD0 再休眠冻结**：调用 `MonsterRagdollPhysics::RetireCorpseTicks(bLockClothLOD = true)` 先锁定布料 LOD0 再停 `Mesh` Tick，实测 `meshTick = 0`、`freezeJumpCm = 0.00`。
6. **专用服完全短路**：所有 `UChaosClothingInteractor`、贴地落布与布料冻结逻辑须守卫 `!IsDedicatedServer`。

---

## 2. 远程人形怪步态复用、骨盆扭转与移动换弹（`ABriarHoodShotgunMonster`）

为持枪/远程人形怪手写独立螃蟹步动画常显僵硬；更优架构为**复用高质量前向步态 + 运行时程序化上下身拆分**：

- **下肢复用 + 骨盆航向扭转**：直接复用同体格已认可的 `Walk` / `Run` 60 Hz 根锁动画（零新增步态显存，退役多余螃蟹步资产），在原生 `FAnimNode_Base`（如 `FBriarShotgunUpperOverlayNode`）中对 `pelvis` 施加 `±58°` 连续航向扭转，使横向左右平移与斜向追击步幅自然。
- **三节脊柱反向分配**：将骨盆扭转角按 **`spine_01 45% / spine_02 35% / spine_03 20%`** 反向归位，确保上半身、头部与枪口始终正对目标且腰部无拧麻花变形。
- **独立上半身覆盖与零漂移锁枪**：`AimIdle` 与 `ReloadEmpty` 作为独立上半身覆盖层驱动 `spine_01+` 与武器骨，并将挂在根骨下的 `WPN_root` 实时刚性锁定至组件空间 `spine_03`（`0.0000 mm` 手枪漂移），实现全程边走位/边平移边折管换弹。
- **近程散弹主动接敌节奏**：散弹型 AI 不应站桩当炮台，也不应在理想射程内过度后撤；围绕有效杀伤带（如 `3.0–7.4 m`）以左右平移为主、目标拉远或逃跑时主动冲刺追击压进，并配齐 12/24 弹丸近距增伤散布与复用胶囊弹丸曳光。

---

## 3. 四足怪全状态闭环镜头追瞄（`AForestWolfHeadAimNode`）

仅在静态动画中抬头会导致奔跑、恢复或玩家高差变化时视线脱靶。标准做法为**动画前倾抬头 + 原生 AnimNode 全状态闭环**：

- **多端统一瞄准目标**：服务端在锁定目标期间同步 `ReplicatedAimTarget`；本机 1P 客户端优先采样 `PlayerCameraManager->GetCameraLocation()`，远端代理与服务端回退 `GetPawnViewLocation()`，实现真第一人称镜头直视。
- **三级颈头权重分配**：在 `Evaluate_AnyThread` 中对目标方向单独做平滑滤波，将残差偏航/俯仰按 **`neck_01 30% / neck_02 32% / head 38%`** 分配并叠加温和夹角限位，覆盖 `Run / Attack / Recovery` 全态（死亡与受击硬直平滑归零），消除前庭颈反射相位滞后且保持四足 `0.00 cm` 零滑步。

---

## 4. Blender→UE 物理资产弱点朝向与联机弱点回溯（`ASymbioticHeartBoss`）

- **严禁沿用 Blender `-Y` 偏移符号**：Blender `-Y` 朝前模型经 `convert_scene = True` 导入 UE 5.8 后翻转为**组件空间 `+Y` 朝前**；编写 `Prepare*Physics` 时须由 `RefSkeleton` 反算心脏/背脊坐标，避免背脊大半径物理球反号伸向胸前完全遮挡正面心脏弱点。
- **全 Actor 综合射线验证**：弱点审计不能只对孤立弱点球做 `LineTraceComponent`，须按全 Actor 物理体做多角度射线验证（确认躯干/侧肋不截胡、背部 0% 误判）。
- **客机命中回溯与致死暴击保留**：远端客机上报命中会清空 `BoneName`/`Component`，权威端须把关键弱点与遮挡骨纳入 `FMonsterNetworkHitHistory`（30 Hz 回溯）防 `FindClosestBone` 误吸附抓取锚点；同时 `IsWeakpointHit()` 须移除 `IsDead()` 早退，确保致死最后一枪仍正确播放弱点暴击音与跳字（死后已关碰撞不会误击尸体）。
