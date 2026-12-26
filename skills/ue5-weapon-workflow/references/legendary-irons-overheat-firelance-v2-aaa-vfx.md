# 传说枪身机械瞄具精造、QBZ-191 过热 V2、AKM 火长矛 V2 骑枪冲锋与 UE 5.8 3A 武器特效工程契约

> **前置入口**：文件落盘与引用路径遵循 [制作目录与功能索引](../../../Docs/Production/README.md) 与 [工程存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)；联机/专服排查配合 [收尾自检清单](../../_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md)；动态补光遵循 [ue5-lighting-workflow](../../ue5-lighting-workflow/SKILL.md)。

---

## 1. 传说枪身 CNC 机械瞄具精造与 UGR-2 共享骨架双保合并

1. **共轴零阻塞实测基线（`LegendaryIronSightAssets.h`）**：
   - 新增或改造传说枪身机械瞄具前，先用 UE 实测顶轨 `X/Y/Z` 真实厘米坐标（`measure` / 实测瞄线高度），保证后照门底座与皮轨齿 `0.0 mm` 零悬空后伸、前准星针尖与后照门孔中心严格共轴，且在游戏真实 1P ADS 相机（`VFOV=55°`）与 `2.5×` 宏距下零机匣/护木/旧照门残片遮挡。
   - 独立机械瞄具一律为 **Non-Nanite 显式 4 级 LOD**（`[1.0, 0.48, 0.22, 0.09]`）、零碰撞、2K 丝滑阳极氧化 Cycles PBR（`NeverStream=False`、`_BC` `TC_DEFAULT`、`_N` `TC_NORMALMAP`、`_ORM` `TC_MASKS`）。
2. **与 UGR-2 锻造扳机护圈的共享资产双保合并**：
   - 涉及与其他并行改造共享的枪身（如 `SK_AKM_BlackFalcon_FactoryIrons`、`SK_M16_DawnVerdict_Manny`、`SM_AKM_RedRidge_{Exterior,OpticClear}`），改模时必须从最新 UGR-2 合体版本出发，完整保留 **72–76 个原有 MorphTarget**、`modular_outfits.json` 活体手臂材质槽序号（`[4,5]` / `[8,9]`）以及 UGR-2 护圈材质槽（追加新槽置后），并在裁除旧苏式顶轨/准星时清除全部 `1 mm` 残片（如 `10.5 ≤ Y ≤ 26.0, Z > 7.20 cm`）。

---

## 2. 过热主动泄热与全躯干暴击覆盖双路径一致

1. **四态热力视觉与主动泄热（`UQBZ191HeatComponent`）**：
   - 过热类传说改造以四段视觉明确区分（常规升温猩红 → 过限熔融 → 主动 `G` 螺旋热涡泄热 → 泄热后淬火蓝冷与残渣灼烧爆燃），所有附着枪体动态网格关闭 HWRT / MeshDF / Decals / 碰撞并设 `WeaponTransientFX` 标签。
2. **全躯干暴击覆写双路径同步红线（Hitscan + Ballistic）**：
   - 凡传说改造件对受控目标放行「非弱点全躯干暴击」（豁免 `bWeakpointCritOnly`），**必须同时在直击路径（`FPSGAMECharacterFiring` / `FPSGAMECharacter.cpp`）与实体弹道路径（`FPSBallisticsComponent.cpp`，含 `bEmpoweredCritHit` 及 `ABoundCongregate` 触手分支）同步判定**，避免实体弹道或特殊怪物肢体漏播暴击音频、跳字与反馈。

---

## 3. AKM 火长矛 V2 动能骑枪冲锋与 MW19 1P 刺刀突刺

1. **MW19 1P 刺刀突刺命中（D）× 空挥（A）无缝分支**：
   - 重定向 `melee_hit_01_bayonet`（`D`，`A_AKM_MW19_firelance_hit`）与 `melee_miss_01_bayonet`（`A`，`A_AKM_MW19_firelance_miss`）时，保持 Blender 1:1 `upperarm` / `lowerarm` 与连续解卷绕前臂扭转（`≤ 2.2°/f`），**严禁套用 UE 端 `enforce_ue_arm_twist`**（会把 `upperarm_l` 翻转 `101°` 拉爆肩袖）。
   - 强制对齐 Hit 与 Miss 的 **`f0..f14` 全 101 骨逐帧位置与旋转（误差 `≤ 0.00008° / 0.000 cm`）**，并同步导出原生 60 Hz 镜头四元数轨道至 `AKMMW19Camera.inl`（Roles 13/14），使冲锋中段命中由 Miss 切换至 Hit 零跳变。
2. **骑马 vs 步行表现动态隔离**：
   - 冲锋/突刺类主动技在骑乘态必须与 1P 刺刀突刺动画及步战镜头轨道隔离（`!bMounted`），并在 Buff 持续期每帧动态读取实时 `IsSeatedOnMount()`，防止冲锋中途下马时残留旧 `bMounted` 缓存导致姿态或特效错乱。
3. **联机边缘复制层级托底与客户端预测冲锋 `OnRep` 竞态防线**：
   - **SimulatedProxy 视觉层级托底**：采用边缘复制阶位（Tier）的武器组件（如 `UAKMFireLanceRotorComponent`），在 `SimulatedProxy` 上更新转速/发光时，**必须以权威 `LocalState.Tier` 作为下限托底**，禁止因过期 `PeakHoldUntil` 衰减回落到低于权威阶位的视觉表现。
   - **客户端预测冲锋 `OnRep` 防回滚**：自有客户端触发 0 ms 预测冲锋（写 `LocalState.ChargeUntil`）后，在服务端 `PulseSerial` 尚未递增前到达的旧 `OnRep_KineticState` 必须保留本地预测窗口不被旧包清零；若服务端拒单，立即执行 `LocalState = KineticState` 完整回滚。

---

## 4. UE 5.8 无头 3A 武器 VFX 制作、着色器与联机硬红线

1. **HWRT/SM6 静态网格 VFX 材质严禁 Custom 内采样贴图**：
   - 凡用于 `StaticMeshComponent` 的半透明/叠加/折射武器 VFX 材质（如马赫锥、折射气鞘、尾焰、突破环），**严禁在 `MaterialExpressionCustom` HLSL 内手写 `Texture2DSample()`**（SM6 开启硬件光追时触发 ClosestHit 编译失败）。必须改用原生 `MaterialExpressionTextureSampleParameter2D`（配合 `Panner` / `Add` 做 UV 流动扭曲）采样后将结果作为标量/向量引脚输入纯 ALU `Custom` 节点。
2. **`TemporalResponsivenessOutput` 重建前必须先删资产**：
   - UE 5.8 中对含 `MaterialExpressionTemporalResponsivenessOutput` 的材质调用 `delete_all_material_expressions(mat)` 不会清除隐藏自定义输出槽，再次添加会报 `The material can contain only one Temporal Responsiveness node` 并退化为棋盘格。重建脚本必须先清理依赖该材质的 Niagara / StaticMesh、执行 `unreal.SystemLibrary.collect_garbage()`、再 `EditorAssetLibrary.delete_asset(mat_path)` 后从零新建。
3. **Niagara CPU VM 与多系统批量构建卫生**：
   - Niagara CPU VM HLSL 不提供内置 `smoothstep()`，须显式写三次多项式 `smooth(edge0, edge1, x)`。
   - 在同一 Python 无头进程内连续删建多个 `UNiagaraSystem` 之间，必须穿插 `unreal.SystemLibrary.collect_garbage()`，防止 `TNiagaraViewModelManager` 触发 ViewModel 断言崩溃。
   - 完成后在独立冷启或 `NiagaraSimCache` 中实测各发射器实时粒子数（单武器冲锋特效总预算 `≤ 120` 粒子）。
4. **ACES 蓝白驻波马赫钻与深炭黑尾烟对比度**：
   - ACES Filmic 会把高红通道核心过曝压成桃白；纯净蓝白超音速马赫钻（Mach Diamond）需采用低红（`R = 0.24–0.32`）、超高蓝（`B ≥ 14.5`）自发光比。
   - 加力黑烟与亮焰共存时采用 `BLEND_ALPHA_COMPOSITE`，火焰内散射严格约束在中心核（`pow(saturate(1 - r * 1.28), 2.8)`）保留外圈 `40%` 浓炭黑，并配 `EyeAdaptationInverse` 钳位 `[0.42, 1.85]` 避免夜间自动曝光漂白。
5. **武器动态补光与 `WeaponTransientFX` 1P→3P 隔离铁律**：
   - 武器冲锋/撞击动态点光严格对齐 `ue5-lighting-workflow`：`ELightUnits::Unitless`（`SetIntensityUnits`）、`bUseInverseSquaredFalloff = false`、`LightFalloffExponent = 7.0`、`AttenuationRadius = 175–340 cm`、`InverseExposureBlend = 0.72–0.74`、`CastShadows = false`，1P 枪身轮廓补光仅 `SetOnlyOwnerSee(true)`。
   - **所有挂接在 1P 武器外观上的动态 VFX `StaticMeshComponent` / `NiagaraComponent` 必须写入 `ComponentTags.AddUnique(TEXT("WeaponTransientFX"))`**（否则 Listen Server 下 `FPSPlayerBodyEquipment::CaptureWeapon` 会把冻结锥体拷贝到 3P 队友身上），并同步关闭 `bUseAttachParentBound = false`、`SetVisibleInRayTracing(false)`、`bAffectDistanceFieldLighting = false`、`bReceivesDecals = false`、`SetCollisionEnabled(ECollisionEnabled::NoCollision)`。
