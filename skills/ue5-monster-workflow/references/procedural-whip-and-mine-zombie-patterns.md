# 程序化长软鞭、矿工族三层防卡寻路与激励状态栏接入（2026-12-05）

本参考沉淀矿工僵尸（`AMinerZombie`）、提灯矿工（`ALanternMinerZombie`）与工头僵尸（`AForemanZombie`）在长软鞭物理、3 怪 AI 防卡寻路与群体激励表现上的稳定方案。

## 1. 程序化软体长鞭（`UForemanProceduralWhipComponent`）

线性蒙皮骨骼鞭（14 骨 `SK_ForemanWhip`）在大角度弯折或拖地盘绕时极易出现扭转拧结（candy-wrapper pinch）与长距离拉伸断层。超过 2 m 的长鞭／软索武器改用 `UDynamicMeshComponent` + XPBD 粒子链：

1. **几何与零扭转扫掠**：
   - 64 节点 XPBD 软绳（总长 `761 cm` 与 `WhipEffectiveReachCM=760 cm` 精确对齐），144 环 × 12 边 Catmull-Rom 细分管；采用 **Bishop 零扭转平行传输标架**（禁止 Frenet 标架在拐点翻转），沿程半径从根部 `2.15 cm` 均匀递减至鞭梢 `0.32 cm`；握柄用同网格旋转体车削成型，直接复用 `M_Foreman_WhipLeather` 与 `M_Foreman_Brass` 材质槽，避免额外资产挂载与接缝错位。
2. **McMillen-Goriely 连续滚环波（禁止子步 `Lerp` 瞬移）**：
   - **反模式**：每帧 6 子步 `P = Lerp(P, Goal, 0.56)` 会产生 `1 - 0.44^6 = 99.3%` 单帧吸附，导致长鞭凭空闪现到击中点、完全失去甩动传播规律。
   - **正确解**：按弧长守恒（$|dP/ds| = 1.000$）构造 $C^1$ 连续滚环 U 形波，节点以**临界阻尼 PD 弹簧加速度**追随波阵面而非硬覆写位置，并加 **55 ms 相位超前**（`WindupEnd = 0.46 * ContactTime`、`CrackEnd = ContactTime - 0.045s`）抵消惯性滞后，确保视觉鞭梢在 `t = ContactTime` 精准落点命中。
   - 挥鞭平面与攻击变体绑定（`Whip` 过顶纵劈 vs `Whip_B` 宽幅侧扫），避免动作与鞭轨正交割裂。
3. **行走拖地与死亡盘落**：
   - 移动时对贴地节点施加各向异性库仑摩擦（切向低阻滑拖、法向防穿地），实现自然拖地；角色死亡后解除握柄钉扎，整条软鞭以零拧结盘落地面（`BeginPlay()` 对晚加入客机同步检测死亡态直接落盘）。

## 2. 矿工族三层防卡寻路与移动动画防定格

怪物在看似无障碍平地锁敌停顿、走姿定格单帧，常见根因是单一路径请求在导航网格缝隙/微小台阶处返回失败且 AnimInstance 长期留在低速 Walk 状态：

1. **三层递进导航（`NavigateMinerTo`）**：优先完整 NavMesh 路径 → 次选允许部分路径或环形落点回退 → 末级在前方可行走地面做切向滑行直驱，辅以卡顿位移检测与短暂脱困微偏航，消除“平地空气墙卡死”。
2. **视线滞回与静止切换**：追击目标视线丢失引入短滞回窗口防边界来回切态；当实际水平移速持续 `0.18 s` 低于阈值时主动切回 Idle，杜绝原地卡顿定格单帧走姿。

## 3. 群体激励 Buff、顶部状态栏与脚下红白光环

1. **绝不直接 `FindComponentByClass<UCombatStatusFormula>()` 写 Buff**：部分怪物（含默认矿工）初始未预挂 `UCombatStatusFormula`，直接 `FindComponentByClass` 会静默返回空导致既无数值增益也无 HUD 状态图标。统一改为 `UCombatStatusFormula::GetOrAdd(Target)`；`AddInspire()` 内同步登记 HUD `"inspire"` 条目、挂载 `UForemanInspireAuraComponent` 并调用 `ForceNetUpdate()`。
2. **HUD 优先级与脚下贴地光环**：在 `ColdSteelHUDNavigation.cpp` 将 `"inspire"` 置顶（优先级 `1`）保证怪物头顶/屏上状态栏可见；`UForemanInspireAuraComponent` 与 `AForemanRallyWaveVFX` 的贴地射线需对 `ECC_Visibility` 做回退，避免仅扫 `ECC_WorldStatic` 在自定义地面通道上失灵，半透明扩散红白环以 `OpacityScale = 0.68` 兼顾辨识度与暗场景通透感。

## 4. 矿工家族子类扩展（爆破专家 / 搬运工 / 短锤矿工）与高位碎屑防悬空（2026-12-06）

1. **移除 `"MinerZombie"` 标签的新子类 10 处必查入口**：凡继承 `AMinerZombie` 且移除 `"MinerZombie"` 改加专属 Tag 的新怪（如 `AHammerMinerZombie`、`ADemolisherMinerZombie`、`ASupportBeamBrute`），必须全链路核对：① `HumanoidKnockdownComponent::IsMinerCorpseOwner()`（漏写会跳过矿工尸体贴地防浮空逻辑）；② `MonsterCombatComponent`（血条名 + `PrepareAttack` 派发）；③ `MonsterCoreStats` 与 `check_monster_core_stats.py`；④ `MonsterToughnessProfiles` + `monster-toughness.json`；⑤ `MonsterPreloadRegistry`（含未加载类路径字符串分支）；⑥ `HolyLightTargets` 亡灵判定；⑦ `NurseZombie::EnsureSharedHumanoidAudioLoaded` 攻击音白名单；⑧ `DevelopmentSpawnComponent` F6 刷怪；⑨ `AForemanZombie::GatherAssetPaths`（若可被工头召唤）；⑩ `Config/DefaultGame.ini` 常驻 Cook。
2. **高位撞击木屑/碎石防空中悬停**：碎屑落地探测严禁使用 `LineTraceSingleByChannel(..., ECC_WorldStatic)`（会命中胸口高度的玩家胶囊或盾牌，把 `FloorLocalZ` 钳在 `0` 导致木屑定格浮空）；必须改用 `LineTraceSingleByObjectType(ECollisionChannel::ECC_WorldStatic)` + `ImpactNormal.Z >= 0.55f` + 基于角色脚底的 `KnownFloorWorldZ` 钳制，高位碎屑默认做水平径向飞溅而非竖直冲天。参考实现：`Source/FPSGAME/Monsters/SupportBeamBrute.cpp`（`ASupportBeamDebrisBurst::LaunchBurst`）。
