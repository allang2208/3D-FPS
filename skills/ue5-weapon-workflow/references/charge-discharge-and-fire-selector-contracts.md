# 传说枪械蓄力齐射、触发式抛体特效与步枪快慢机拨片联机契约

**第一条（FPSGAME）　文件位置与引用路径。** 先查[制作目录与功能索引](../../../Docs/Production/README.md)和[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式资产与批次目录；游戏内资产用 `/Game/...` 包名，脚本从工程根或已配置的制作源根解析相对路径。

沉淀自 `M4FrostArcane_20261213`、`M4EnergyAccelerator_20261213` 与 `RifleFireSelector_20261214` 及其收尾联机/性能审计。适用于带概率抛体、长按蓄力齐射、堆叠状态 Buff 与开火模式快慢机拨片的枪械系统。

---

## 1. 服务端权威蓄力校时与空枪容错契约
- **先验蓄力再扣发射令牌与破隐**：在 `ColdSteelGenericLaunch.cpp` 等服务端发射入口，`ValidateAndConsumeServerCharge(Now)` 必须位于 `GenericLaunchTokens -= 1.f`、`BreakHunterStealthAuthority()` 与 `GenericLaunches.Add(Sequence)` **之前**。若被拒或未蓄满，必须零副作用早退，严禁残留孤儿 `GenericLaunches` 记录或偷扣射速令牌。
- **零常驻 Tick 的空枪容错计时器**：半自动齐射清空/保底机制（如未命中保留 50% 聚能层数）使用单次 `0.45s` `FTimerHandle` 结算，不引入常驻服务器 Tick；命中目标即刻清空并防延迟命中重复扣回，切枪/死亡仍严格清零。
- **零瞄漂蓄力表现与远端切枪音效护栏**：`1.5s` 长按蓄力枪身微抖动仅作用于 1P 视模局部特效偏移，严禁污染镜头 Pitch/Yaw 与弹道射线；远端 3P 播放 3 段蓄力音频（`Charge_{Start,Mid,End}_3D`）前必须以 `bHaveMuzzle` 门控，防止切枪/收枪帧因复制滞后播发幽灵 3D 音效。
- **重型收尾后坐力与换弹门控**：齐射消耗全匣后的重型枪口上跳（如 `0.50s`）必须走独立倒计时完成门控后再自动衔接换弹动画，防止换弹瞬切吞掉上跳表现。

## 2. 触发式抛体（冰片）与瞬态特效联机/性能硬门禁
- **最大射程端非权威预测宽限 + 晚加入幽灵拦截**：如 `AM4FrostIceShardProjectile`，非权威客机在飞行达 `MaxRangeCM` 时**不可抢先置 `bFinished=true / bImpactFxStarted=true`**，须保留 `+0.35s` 宽限等待权威 `OnRep_Flight` 下发命中坐标以触发完整硬表面/敌方碎裂特效；同时 `OnRep_Flight` 校验 `ImpactAge <= 0.35f` 阻止晚加入或相关度重入客机回放过期爆裂。
- **瞬态点光与网格全量渲染隔离**：抛体与蓄力/爆发/电磁轨迹的全部瞬态 `PointLight` 必须关闭阴影、体积雾散射（`SetVolumetricScatteringIntensity(0.f)`）、`bAffectTranslucentLighting = false`、`SetAffectGlobalIllumination(false)`、`SetAffectReflection(false)`；瞬态 VFX 网格设明确 `SetCullDistance`（如冰片 `5500`、爆发 `6500`、电磁轨 `18000 cm`）。
- **枪身冷雾/寒气复用策略与预载同步**：枪身流泻寒气优先复用已验证的枪口烟雾粒子体系延长生命周期并向下飘散（源点置于护木下半部，避免上飘遮挡 ADS 瞄准），同步登记 `ColdSteelIconResources.cpp` 与 `WeaponOwnershipPreloadSubsystem.cpp`；热路径组件查询统一以 `TWeakObjectPtr` 缓存，角色 Tick 加 `IsLocallyControlled() && bUsingWeapon && InstalledOn` 门控。

## 3. 步枪快慢机轻幅拨片动作与真实音频同步
- **零扭腕拇指动画节点**：切换全自动/半自动时通过轻量 `RifleFireSelectorNode.h` 接入 `UFPSGunplayAnimInstance`，仅局部驱动 `thumb_01/02/03_r` 轻幅上抬回落（0° 手腕/手掌扭曲，实测机匣外壁外侧零穿模），并在 `FPSGAMECharacterViewmodel.cpp` 叠加 `0.28s` 轻幅侧倾与 `t=0.068s` 29 Hz 阻尼金属棘轮微抖动（ADS 自动压降至 `24–36%`，冲刺/开火/换弹自动平滑退让）。
- **2D/3D 音频双轨分离**：1P 使用 48 kHz 双声道无衰减 2D `SoundWave` 与 `t=68 ms` 棘轮落点对齐，远端通过既有复制事件播放单声道 3D 含 `SoundAttenuation` + `SoundConcurrency` 版本；专服零加载零播音。
