# Powered Ragdoll V3 防沉地体系、60 Hz `DNW2` 流体招式与四象限 3D 体积雾规范

**第一条（FPSGAME）　文件位置与引用路径。** 从当前工程的[制作目录与功能索引](../../../Docs/Production/README.md)和[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

> 适用范围：人形/四足怪物 Powered Ragdoll V3 死亡交接、地牢防沉地碰撞兜底、中轴裂颅 60 Hz 动作、怪物 60 Hz 恒定拓扑 `DNW2` 液柱招式、非 `APawn` 可攻击场地构筑物与四象限无缝 3D 贴地体积雾联动。案例真源：`ASteleCantorLord`、`AHedgeWhisperStele`、`UMonsterCorpseRagdollComponent`、`MonsterRagdollPhysics`、`ADrownedNunLord`、`AForestWolfMonster`、`AChainWatcherMonster`。

---

## 1. Powered Ragdoll V3 与五层防沉地体系

取代“泄气气球”式无力死亡与复杂地牢地形下的尸体沉地/抽搐问题，所有标准人形/四足怪物死亡交接统一遵循以下五层门禁：

1. **有肌张力的 Powered Ragdoll V3（`UMonsterCorpseRagdollComponent`）**：
   - 保留活体死亡动画前段（约 `44%`）并按受击区创伤调制衰减式 SLERP 肌力驱动，触地后以 `2.4×` 加速松弛，避免瞬间软塌或刚体僵尸僵直；
   - 按体型校准 `OverrideMassKg`（高大领主如千唇聆渊者 `165 kg`），倒地态或高空飞扑击杀（如 `Z=280 cm`）走即刻物理移交并钳制向下死亡冲量，避免高速穿地。
2. **阻断客机 220 ms `OnRep_Motion` 剥离布娃娃地面碰撞**：
   - 客户端在死亡后若仍收到延迟的周期性 `OnRep_Motion` / 姿态快照，严禁无条件把 `Mesh` 碰撞重置回活体 `QueryOnly` 或覆写动画姿势（否则布娃娃会立刻失去地面碰撞并掉穿地板）；须在 `OnRep_Motion` 与 `Present()` 首部对已移交/已冻结尸态短路（`DrownedNunLord` / `SteleCantorLord` 均已验证）。
3. **`MonsterRagdollPhysics::TraceBlockingFloor()` 抗 `QueryOnly` 全局体积拦截**：
   - 地牢生成器常放置覆盖整房的 `QueryOnly + ECR_Ignore + ECC_WorldDynamic` 后处理/调色盒（如 `HedgeMazeDungeonGenerator` `GardenGrade::Add`），单发 `LineTraceSingleByObjectType` 会被该盒拦截并算错地面高度。
   - 接地、支承与布娃娃反穿地统一调用 `TraceBlockingFloor()`：改用 `LineTraceMultiByObjectType`，显式跳过 `bStartPenetrating`、`QueryOnly` 与 `GetCollisionResponseToChannel(ECC_Pawn) != ECR_Block` 的非实体命中。
4. **薄型复杂碰撞花坛补隐形实体底板 + `EnforceFloorAntiTunnelGuard`**：
   - 对仅带薄壳复杂碰撞的围边花坛（如 `SM_HM_A24_Nursery_*`）在其下方铺设隐形 `BlockAll` 40 cm 实体底板（如 `HISM_GardenSoilSubSlab`，`HiddenInGame=true`，`0` 渲染绘制）；
   - 物理模拟与冻结交接期开启 `EnforceFloorAntiTunnelGuard` 兜底，保证骨盆/脊柱零穿透、冻结当帧跳变 `≤ 0.01 cm`。
5. **三重专用服零物理短路与晚进尸态收敛**：
   - 专服判定必须覆盖 `IsRunningDedicatedServer() || NM_DedicatedServer || GI->IsDedicatedServerInstance()`（兼容 PIE 专用服），专服零加载布娃娃物理与视觉水体；
   - 晚加入客机看到已死亡且 `Age >= Length` 的尸体时，直接定格死亡动画终帧，禁止从 `44%` 起播再落尸。

---

## 2. 中轴裂颅绑定、零跳变 60 Hz 动作与 `DNW2` 液柱规范

1. **闭合人脸→中轴纵裂绑定（`SK_SteleCantor` V4）**：
   - 默认待机/巡逻/受击/平砍全部保持 `0%` 闭合完整蒙纱人脸；仅在投技压制与广域喷射窗口沿中轴对称劈开 `head_split_l / head_split_r / chasm_core` 露出深渊裂口。
   - 取消 `w_plant > 0.02` 硬切 IK→FK 开关，统一改用连续并行传输 IK 与 `C1` 起跳弧线（消除关节 `89°` 阶跃，实测全帧跳变收敛至 `≤ 18°`）；飞扑实际弧长通过 `FSteleCantorMotion::FlightSeconds` 复制同步远端客机。
2. **60 Hz 恒定拓扑 `DNW2` 液柱特效（消除“卡顿老式动画”与“固体瀑布感”）**：
   - `UDNWaterSurface` 显式设置 `CustomSampleRateHz = 60.f` 与 `CustomLocalBounds`，`DNW2` 缓存从 20 Hz 升级至原生 **60 Hz 恒定拓扑**；
   - 烘焙端强制断言 **`frozen_A_eq_B == 0`**（每帧写入真实 `(P.A → P.B, N.A → N.B)` 亚帧插值对与真实 `Velocity` 拉丝通道），避免旧式离散换帧闪烁；
   - 结合真实拉格朗日雾化液滴/细丝飞溅 + 比尔-朗伯（Beer-Lambert）光学厚度红黑吸收着色器（`M_SC_AbyssFluid`）+ 1P 投技压制期 `C1` 平滑 `36 cm` 镜头安全球（零贴脸固体穿镜），并与服务端伤害扇区 / `MagicOcclusion` 柱体遮挡保持 1:1 时序对齐。
3. **犬科 60 fps 精修与站桩激光接地**：
   - 四足撕咬/连击禁止无步态滑行，需绑定真实前后爪迈步锚点与大张颌骨开合；攻击节奏按实战压迫感拉长间隔（如 `-40%` 频次）并配合 `+25%` 追击移速与预判提前量张嘴飞扑。
   - 站桩射线类攻击（如 `ChainWatcher` 激光）须逐帧核验双足 `foot/ball` Z 轴零悬空，严禁因根位移或骨盆前倾拉起单脚。

---

## 3. 非 `APawn` 可攻击场地构筑物与四象限无缝 3D 体积雾

1. **可攻击石柱类怪物化接入（`AHedgeWhisperStele`）**：
   - 视觉本体（`SM_WG_Oracle` 已启 Nanite + `fallback_pct=1.0`）设 `NoCollision` 交由 `ShaftCollision`（`ECC_Pawn`，`Visibility/Pawn=Block`，`Camera=Ignore`）承载全部寻路与受击；
   - 非 `APawn` 构筑物须同步打通近战与技能查询白名单（`MeleeSmallTargetQuery`、`RuneSwordHitQuery`、`WarhammerShockwave`、`ShadowStepHitQuery`、`OffhandShieldSlam`、`MagicOcclusion`）及顶部血条/伤害数字接口（`GetMonsterVitals`），并挂 `NoSkillTraining / NoKillRewards / ControlImmune / KnockbackImmune / ParryImmune` 标签。
   - 击空血后走权威状态机 `Active → Sinking → UndergroundRegen (5% 量化血量复制) → Emerging (C1 加速衔接 + 随机雾色) → Active`，Boss 击破后仍保持全效互动。
2. **方案 A 纯 3D 贴地体积雾（`M_WhisperQuadrantVolumeFog`，零 2D 纸片，`+0 MB VRAM`）**：
   - 材质域 `MD_Volume` + `BLEND_ADDITIVE`，直接复用丘陵既有 3D 体积噪声贴图（`VT_PerlinWorley_Balanced_Copy` + `VT_CurlNoise_Copy`）；
   - **局部坐标防远距拉伸**：在归一化局部空间采样 `1.55 / 3.25` 房间尺度 Perlin-Worley 与加法 `CurlNoise`，彻底免疫 `X ≈ 30,000 cm` 世界坐标乘性畸变；
   - **视觉互侵 × 判定正交（Partition-of-Unity 单位分解）**：视觉体积盒仅向内侧两条象限衔接边外延 `+220 cm`（两区接缝权重 `0.5 + 0.5 = 1.0`、四区中心 `4 × 0.25 = 1.0`，零空隙且无交界亮脊，外沿收在花坛内侧不溢门），而服务端 1 Hz 效果判定（绿区回血 / 红区扣血 / 紫区减速降 SAN）严格锁死原始等分 `1280×1280 cm` 象限互不重叠；
   - **去硬盒与去平顶**：起伏云顶 Z 剖面（`-20..+170 cm`）+ 密度锁定自发光（空气与边界严格 `0.0`）。
3. **专服与渲染线程性能门禁**：
   - 专服通过 `UpdateServerTickPolicy()` 在稳态 `Active` 自动关闭 Actor Tick（**0.00 ms** 空转），仅在受击下沉/回血/破土期按需唤醒；
   - 客户端对 MID 标量、Niagara `SpawnRate/Scale/Color` 与 `MistBeaconLight` 强度加 `> 1e-3f` 脏缓存，消除稳态百赫兹级渲染线程刷脏；辅助点光强制 `CastShadows=false`、`VolumetricScatteringIntensity=0`、`MaxDrawDistance=5200`；晚加入 `OnRep_SteleState` 守卫 `PhaseStartTime/SpinOriginTime > 0.0` 并静默抑制已结束阶段研磨音。
