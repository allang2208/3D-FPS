# 全 11 平台 UGR-2/V6.3 零转接件后握把、写实 CNC 枪身（ESR-24M / AEGIS-74MC）与 RSh-12 前握把切枪工程契约

**第一条（FPSGAME）　文件位置与引用路径。** 先查[制作目录与功能索引](../../../Docs/Production/README.md)和[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式资产与批次目录；游戏内资产用 `/Game/...` 包名，制作脚本从工程根或已配置的制作源根解析相对路径。

> 本规范替代已退役的 `SRGI-1` 外挂转接座方案（2026-12-25 实证：薄片转接件与逐枪裁剪脚本在多枪异形机匣下必然产生阶梯突出或缝隙，正式全面切换为 **UGR-2 / V6.3 零转接件枪侧统一接口架构**）。

---

## 1. UGR-2 / V6.3 全 11 平台零转接件通用后握把标准

1. **架构铁律（枪侧一次统一接口，握把侧全平台唯一网格）**：
   - **适用范围（11 支独立手枪握把长枪，22 份骨骼枪身 + 2 份烈火长枪外壳 + 4 份 M24 先进枪机独立托底盘）**：`M4A1×3`、`HK416×3`、`M16A2×3`、`QBZ-191×3`、`AKM×3`、`A762×3`、`M249`、`PKM`、`LMG-201`、`Saiga 12K`、`M24`（**仅先进枪机系统配骨架托/玄脊碳纤托**）。
   - **不纳入范围**：`M870` / `M4 Super90`（方案 B 回归原厂一体握把，老档由 `UGunsmithSystem::Normalize()` 无损清理）；手枪/左轮走原厂握面防滑纹体系。
   - **枪侧接口标准（V6.3）**：每支枪原位统一底面平齐安装座 + **干净长方形倒角包边护圈** + **统一经典月牙扳机**（锚定真顶壁，严禁悬空横条与残茬），护圈与扳机复用 2K 哑光包边实例（`M_UGR2_Guard_Master`，内置 `WeaponWetness`）与 4 套共享 1K 缎面锻钢月牙扳机实例。
   - **握把侧标准（1 款 = 1 份 4-LOD Non-Nanite 零碰撞静态网格 `/Game/Weapons/RearGripUGR2/Meshes/SM_UGR2_*`）**：顶结合面在局部 `Z = 0` 严密齐平，内部带隐藏式防透光榫头（`Z ∈ [-2.12, -0.04] cm`）。新增或重制通用后握把优先**纯 CAD 原生建模（PHANTOM-SL V3.1 标准）**，严禁对旧网格强行扭曲变形以防防滑纹扭曲、内壁黑洞或侧缘突出。
2. **高频几何与动画校验红线**：
   - **切勿凭 RefPose 判定弹匣/握把干涉**：`LMG-201`、`Saiga 12K`、`AKM`、`A762` 的 `WPN_SOCKET_Magazine` 在 RefPose 偏后约 `6.13 cm`，仅在真实 `idle` 动画中前移归位；所有弹匣井净空、扳机护圈位置与手部接触审计必须在真实 `idle` 动画下完成。
   - **整岛清理与正有向体积门禁**：从既有枪身剥离旧护圈/残片（如 `SK_AKM_FireLance_Base`、`M16A2`、`QBZ-191`）必须按连通几何岛整体剔除并核验正有向体积（`svol > 0`），严禁局部删面留撕裂边或反面法线；`QBZ-191×3` 护圈后收避让弹匣卡榫，`M16A2×3` 采用锻造耳下沉护圈与真顶壁 `locZ` 锚定月牙扳机。
   - **M24 严格分层与零拉伸 2-Bone IK（`FM24ModStockRightHandNode`）**：严禁改动 `SK_M24_MotionV9` 与 `SM_M24_m24_advanced_action`；仅 `m24_advanced_action` 解锁后握把（`RequiresM24AdvancedAction`），原厂木托保留薄包覆件 `SM_M24_*_reargrip`，骨架托/碳纤托直插 UGR-2 并由 1P 动画图节点 `FM24ModStockRightHandNode`（`AnimationCore::SolveTwoBoneIK` + `lowerarm_twist_02/01` 线性分摊 + 15 指关节包裹）实现 `0.00%` 骨长拉伸，拉栓/换弹/检视/近战按距离自动 `SmoothStep(0.8..4.5 cm)` 淡出归零、零专服开销。

## 2. 写实军工 CNC 枪身建模与 4K Embree 4 烘焙（ESR-24M / AEGIS-74MC）

- **拒绝方块拼贴与生硬截断**：枪管—耳轴—机匣衔接必须做多站 $G^2$ 光顺弧面过渡（凹弧下巴 + 上圆弧耳轴导流罩），以真实分体结构件（阶梯 T 型燕尾锁扣、沉头梅花螺钉 `T20/T25`、耳轴防转定位键、扩口带齿 CNC 弹匣井、真 `0` 金属度哑光 G10 侧护片）建立写实凹凸层次。
- **双 4K 高利用率 UV 与零贴花铭文**：按 `Receiver / Forend` 分区展开 UV（目标利用率 `50%–80%`，纹素密度 `~5–6 px/mm`），20 采样跨组互遮挡 Embree 4 烘焙，世界空间直接将 4K 激光蚀刻铭文烘入 Albedo/Roughness（不额外堆透明贴花片）；漆面标定对齐现役军工双色哑光 Cerakote（`H-237 / H-146`）。
- **4-LOD Non-Nanite 零碰撞标准**：所有 1P/3P 挂骨模块化枪身与后握把（F 类资产）均保持 `Nanite=False`、`4 LOD`（`[1.0, 0.30..0.35, 0.12..0.14, 0.04..0.05]`）、`0` 简单/`0` 凸包碰撞、`FullPrecisionUVs=True`、`HighPrecisionTangentBasis=True`、`RecomputeNormals=False`。

## 3. RSh-12 前握把切枪 R2 倒放与首帧防瞬移

- **收枪倒放去死尾**：基于 MW19 `holster.npz` 倒放时须裁去首段屏外空窗（`~210 ms`），保持铁瞄/高倍镜首帧稳居屏下、约 `45 ms` 破屏，经重铁上举与轻阻尼回稳尾段平滑交接 `ActionAlpha` 窗；同时覆盖**首次装备**与**常规切枪**。
- **坐标无关 `ik_hand_l` 相对轨迹防拧腕**：将裸枪预期左手轨迹写入未蒙皮 `ik_hand_l`，运行时提取相对位移与柔化旋转增量（`0.42×`）加外绕避让弧，消除斜握把/穿孔握把 `-153°` 腕部反折。
- **切枪首帧卡顿守卫（Swap-Frame Hitch Guard）**：切枪或首次装备当帧加载/构建可能引发单帧超大 `DeltaSeconds`，必须在动作时钟推进处拦截切枪首帧大步长，防止切枪动画直接被跳过导致武器瞬间弹出。

## 4. 联机、3P、预载、雨湿与骨骼 LOD 收尾硬防线

1. **3P 传说外壳组件标签双保险**：3P 装配（`FPSPlayerBodyEquipment` / `FPSPlayerBodyWeaponAssembly`）挂装 `SM_AKM_BlackFalcon_Exterior` 时必须打上 `AKM.BlackFalcon` 标签，且 `AKMGunShieldComponent::FindBlackFalconExteriorChild` 同时按组件标签与静态网格路径匹配，杜绝 F6 第三人称与远端队友护盾弧和 `BF_Crystal` 红晶失效。
2. **非专服 3P 通用隐槽采集**：`FPSPlayerBodyEquipment::CaptureWeapon()` 不得将通用枪托/后握把/枪口（`Classic_Stock` / `Grip_Default` / `FactoryRearGrip` / `M_M16_PistolGrip` / `Flash_Hider` 等）的隐藏槽收集锁在 `if (bDSPrimary)` 内，须对非专服环境以 `((bDSPrimary && bDSCustom*) || !Source->IsMaterialSectionShown(I, 0))` 同步采集，消除 Listen Host / 晚进 3P 原厂握把与 UGR-2 重影。
3. **预载与图标分流防抢占**：`WeaponOwnershipPreloadSubsystem`（严格包在 `!IsRunningDedicatedServer()` 内）须覆盖全 11 平台 UGR-2 与 M24 先进枪机网格；`ColdSteelIconResources` 禁止 `QBZ191Obsidian/Argent` 或 `AR416Furniture` 在 `RearGripStandardSRGI1::IsStandardizedForDefinition` 之前截走 `reargrip`，且 M24 独立托默认握把图标须按 `m24_advanced_action` 守卫。
4. **复用组件渲染旗标幂等重锁**：`RearGripStandardSRGI1::Configure()` 复用既有 `ExistingGrip` 组件时必须幂等重设 `NoCollision`、`CastShadow=false`、`bReceivesDecals=false`、`VisibleInRayTracing=false`、`AffectDistanceFieldLighting=false`、`AffectDynamicIndirectLighting=false`、`CullDistance=4500 cm`。
5. **原生 `WeaponWetness` 双端闭环与骨骼 4-LOD 护栏**：新建不透明武器母材（`M_UGR2_Guard_Master`、`M_ESR24M_*`、`M_AKM_Aegis_*`）必须含 `WeaponWetness` 标量与 `used_with_static_lighting=True`，并同步登记于 `WeaponSurfaceStandard.h` `SelfWetSource()`；批量重导骨骼枪身脚本对 `< 4 LOD`（如 AKM 3 枪身）自动绑定 `/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD` 并执行 `regenerate_lod(4, True)`。
