# M4A1 传说改造枪身系统 · 能量加速系统（M4EnergyAccelerator_20261213）

## 1. 功能定位与 5 件改造资产（V11 三段 1.50s 专属蓄力音效 + 替换半自动开火音效 + V10 0.50s 重型电磁后坐力枪口上跳与回正自动换弹 + AAA 五层 2.0s 电磁弹道残留 + V9 均衡后握把弧线二次开发与 1.5s 蓄力齐射）
基于用户原生 Meshy 重拓扑高精度 GLB（`215,610` 面、`has_custom_normals=True`）直接重构：**零减面（0% Decimate）、零破坏性顶点平滑、零 DataTransfer 法线串扰**，并在 V9 中新增均衡后握把专属二次开发与半自动蓄力爆发玩法闭环：
- **均衡后握把专属二次开发匹配弧线（V9，`SM_M4Energy_BalancedRearGrip`）**：仅在能量加速系统上生效（原厂 M4 / 霜穹秘仪仍沿用原 `SM_BalancedRearGrip`）。保留原握把槽 0 全部防滑主体与 `MI_RG01_balanced` 同源材质（`56,113` tris、3 LOD、Non-Nanite、零碰撞），移除旧版原厂方盒槽 1 及突兀上翼，重构 40 阶平滑 Catmull-Rom 弧面颈部并内嵌 `3.2–4.2 mm` 咬合斜切机匣壁与尾端燕尾（`Z=42.2 mm / Y=+32.0 mm`），彻底消除阶梯凹槽、斜向银缝与方盒突出；同步内收扳机护圈延伸耳（`Y=-29.8 mm, Z=-4.5 mm`）消除左下白色尖刺。
- **整片左侧下机匣零颗粒 CNC 硬表面重构（V8.4）**：将左机匣整片区域（`Y ∈ [-87.2, -4.8] mm`、`Z ∈ [20.8, 57.2] mm`，严保后拆解销与核心环）通过最小二乘共面拟合 + 28 轮平面 `(Y,Z)` 拉普拉斯展开完全平整（`870` 内顶点展开零折缝），彻底清除原熔融鼓包、下销凹坑、糊化警示三角、半圆凹痕与旧糊化快慢机横条；将 `SILVER_TI_UV` 切至右侧纯净拉丝钛金区（零交叉重叠），在 4K `T_M4Energy_{BC,ORM,N}.png`（原生备份 `*_NativeOrig.png`）中 **100% 消除颗粒凹凸法线噪点**，以镜面级线性拉丝缎面钛金为底，雕刻平直上下分模线、45° 倒角 CNC 机加工凹框、3 道微刻定位线、2 枚 100% 平齐沉头轴销环、激光蚀刻几何警示三角、`0°/45°/90°` 模式刻度弧（含电青激活档位点）及 8 条克制发丝级实战金属划痕；
- **右侧 7 件双色精工 CNC 快慢机总成重构（V8.4）**：替换旧块状开关，在 `(-24.5, 34.5) mm` 精密构筑 7 件水密双色机械构造（拉丝钛金倒角基座环 + 哑光暗钛轴承阶梯环 + 双色 6 爪防滑转鼓 + 中央六角精密轴栓与内六角沉孔 + 阶梯收腰战术拨杆 + 钛金中脊嵌条 + 5 槽 CNC 防滑拇指推纹与尾部钛金限位块 + 双色钻石棱面指示箭头），全部圆柱/棱柱配备真实非退化平面 UV；
- **下护木 1913 导轨重构 + 全 5 款 M4 前握把零侵入**：单平面精确裁除下垂糊块导轨（`Z=43.2 mm`，零伤及前后铜环与银色护木壳），重铸 CNC MIL-STD-1913 下导轨（`Z=39.0..44.2 mm`）与钛金斜收尾；C++ 新增 `M4EnergyAccelerator::FitForegrip`（并接入 `FPSGAMECharacterProfile` 换身重算 `bM4MountsChanged`），使全部 5 款 M4 前握把（共振二代/垂直/战术垂直/斜握把/棱镜阻手器）在 1P、3P 联机、改枪台与图标场景下均精准咬合导轨零侵入；
- **全 6 款 M4 后握把无缝衔接（V8.2 扳机护圈延桥 + 改造件同源材质延伸匹配）**：机匣内置拉丝钛金扳机护圈后延桥（`Y=-32.2..-20.4 mm`、下后斜收 `-2.2 mm` 避让幻影指槽、宽 `±10.5 mm` 严格藏于银锋内部零穿出），彻底消除 `416 后握`/`均衡后握把` 7.5 mm 扳机间隙；4 款独立水密（`open_e=0`）平滑曲面延伸件（`SM_M4Energy_GripExt_{Stable,Phantom,416,Factory}`），经 C++ `M4EnergyAccelerator::ConfigureRearGripExtension` 动态继承当前装备后握把改造件自身材质（`MI_RG01_stable` / `MI_RG01_phantom` / `MI_M4_R01_furniture` 哑光 UV 岛 / `Grip_Default_001`），实现零色差、零阶梯悬空与 0.0 mm 穿出。

| 槽位 | ID | 中文名 | 档位与解锁 | UE 资产路径 | V8.4 零减面规格与被动 |
|---|---|---|---|---|---|
| `body` | `m4a1_energy_accelerator_system` | 能量加速系统 | 传说（图纸 `mod_plan_ue_m4a1_body_m4a1_energy_accelerator_system`） | `/Game/Weapons/M4/EnergyAccelerator_20261213/SK_M4_EnergyAccelerator_HK416` | 12 槽（0..7 原厂同位 + 8..10 能量特效 + 11 `M_M4Energy_Hardware`），能量体 **零减面 `158,024` tris**（主体 `150,952` + 3D 特效 `7,072`），配套 4 款同源材质后握把延伸件 `Attachments/SM_M4Energy_GripExt_{Stable,Phantom,416,Factory}`、专属弧线二次开发均衡握把 `Attachments/SM_M4Energy_BalancedRearGrip`（`56,113` tris，3 LOD，Non-Nanite，零碰撞）、3D 爆发特效网体 `VFX/SM_M4Energy_DischargeBurst`（`498` tris，1 LOD，Non-Nanite，零碰撞）与 AAA 五层电磁弹道残留网体 `VFX/SM_M4Energy_RailTrail`（`1,960` tris，1 LOD，Non-Nanite，零碰撞），专属 `DA_M4Energy_LODSettings` 4 LOD（`ScreenSize 1.0/0.18/0.08/0.03`，`55%/28%/12%`，`lock_edges=True`、`recalc_normals=False`），16-bit 高精度切线，Non-Nanite；物理伤害+10%、暴击伤害+20%、子弹速度+100%、稳定度+15%、后坐力-15%；隐藏枪口位、禁用通用弹匣、同步解锁聚能弹匣 |
| `stock` | `m4a1_energy_accel_stock` | 银锋能量后托 | 特殊（图纸 `mod_plan_ue_m4a1_stock_m4a1_energy_accel_stock`） | `/Game/Weapons/M4/EnergyAccelerator_20261213/Attachments/SM_M4_EnergyAccel_Stock` | **零减面 `35,234` tris**（3 LOD `ScreenSize 1.0/0.08/0.03`，16-bit 切线，Non-Nanite，零碰撞，2 槽 `PBR+Hardware`，`open_e=0 / flip=0`）；后坐力-14%、稳定性+18%、开镜耗时-10% |
| `reargrip` | `m4a1_energy_accel_reargrip` | 银锋战术握把 | 特殊（图纸 `mod_plan_ue_m4a1_reargrip_m4a1_energy_accel_reargrip`） | `/Game/Weapons/M4/EnergyAccelerator_20261213/Attachments/SM_M4_EnergyAccel_RearGrip` | **零减面 `9,800` tris**（3 LOD `ScreenSize 1.0/0.08/0.03`，16-bit 切线，Non-Nanite，零碰撞，2 槽 `PBR+Hardware`，`open_e=0 / flip=0`）；后坐力-10%、稳定性+12%、开镜耗时-6% |
| `magazine` | `m4a1_energy_accel_magazine` | 聚能弹匣 | 专属（随能量加速系统同步解锁并替换原厂弹匣） | `/Game/Weapons/M4/EnergyAccelerator_20261213/Attachments/SM_M4_EnergyAccel_Magazine` | **零减面 `15,786` tris**（3 LOD `ScreenSize 1.0/0.08/0.03`，16-bit 切线，Non-Nanite，零碰撞，3 槽 `PBR+MagBar+Hardware`，双 UV，`open_e=0 / flip=0`），**直连左右双侧原生 8 颗灰色突起**；后坐力-10%、弹容量+5 |
| `magazine` | `m4a1_energy_accel_ext_magazine` | 聚能加长弹匣 | 特殊专属（图纸 `mod_plan_ue_m4a1_magazine_m4a1_energy_accel_ext_magazine`） | `/Game/Weapons/M4/EnergyAccelerator_20261213/Attachments/SM_M4_EnergyAccel_ExtMagazine` | **零减面 `24,652` tris**（3 LOD `ScreenSize 1.0/0.08/0.03`，16-bit 切线，Non-Nanite，零碰撞，3 槽，双 UV），**双环无缝 `bridge_loops` 桥接**（`open_e=0 / nonman_e=0 / flip=0`，5 格华夫 + 左右双侧原生 14 颗灰色突起发光）；后坐力-10%、弹容量+10、换弹时间+15% |

- **V5.1 材质保真修复（`M_M4Energy_PBR` + `M_M4Energy_MagBar` + `M_M4Energy_Hardware`）**：
  - 彻底断开误接入 `MP_AMBIENT_OCCLUSION` 的 `ORM.r`（实测为二值 UV 缝隙掩码而非 AO）；
  - 聚合物与碳纤维保持原生深哑光炭黑（`Roughness 0.54–0.92`、`Metallic 0`），铜环保持暖金属光泽（`Metallic 0.92`），航天银钛以去暗斑曲线校准为拉丝钛金（`Roughness 0.26–0.44`、`Metallic 0.86`），在改枪台/背包目录/日间/暗室下均还原原生明亮钛银质感、彻底根治纯镜面黑斑；
  - `M_M4Energy_MagBar` 同时采样 `UV0` 原生法线/底色与 `UV1` 逐颗突起坐标（标准 8 格 / 加长 14 格），凹槽区与聚合物无痕融合，突起边缘形成暗钛微边框、中央平切面发出受 `ChargeAlpha`/`SemiAutoReady`/`EnergySurge` 驱动的电青光效。
- **同步调整 M4A1 基础后坐力**：`gunsmith.json` `ue_m4a1.base` 下调 `recoil: 100→76`、`camera_shake: 100→82`，并新增 `horizontal_recoil_mult: 0.55`（经 `FWeaponHandling::HorizontalRecoilScale` 同步作用于 ADS/腰射实射水平后坐力、水平镜头抖动及改枪台/浮窗 `ADS水平上限/发`，综合水平后坐力降低约 58%）。

## 2. V 键半自动齐射、「聚能」80 层叠伤与动态光效递进（V12 平衡定型）
- **开火模式切换（V 键）**：复用 `FullAutoTrigger` + `AFPSGAMECharacter::ToggleWeaponFireMode(0)` 与可靠 RPC `UM4EnergyAcceleratorComponent::ServerSetSemiAutoMode`，支持「全自动 ↔ 半自动齐射」即时切换并在 HUD 弹药面板展示模式徽章与 `聚能 N/80 (+1.5N% 齐射)`。
- **「聚能」Buff（服务端权威复制 + 左上角状态栏标准接入）**：全自动模式下子弹有效命中目标（`Applied > 0`）获得 1 层「聚能」，持续无限、上限 **`80` 层**（精准匹配 2 轮 40 发聚能加长弹匣，每层 `+1.5%` 半自动齐射伤害，满层 `+120%`）；在 **半自动齐射命中敌方目标 / 切换武器 / 死亡** 时由权威端立即清空并同步客户端；**容错保护（V12）**：若半自动蓄力齐射未命中任何敌方目标（空枪，`0.45s` 单次计时器判定、零专服 Tick，含延迟命中防刷扣回），权威端保留 **`50%` 聚能层数**（向下取整）并同步刷新客户端 HUD 与枪身光效。
  - **左上角状态栏标准工作流接入**：登记 `Content/ColdSteelData/status_effects.json` 唯一目录条目 `m4EnergyCharge`（`#24d4ff`、`kind: "buff"`、`group: "triggered"`，图鉴同源）；`UStatusEffectsComponent::Snapshot()` 直读 `UM4EnergyAcceleratorComponent` 活状态并由状态变更事件触发 `Notify()`（零逐帧轮询、专服零开销）；`StatusEffectIconPainter` 新增专属冷钢矢量徽记 `EGlyph::EnergyCore`（双磁约束弧 + 侧线圈耳 + 电浆核心环 + 高压电弧栓）；`StatusEffectsHUD` 底部电青充能进度条（`Stacks/80`）、全自动 `持续` / 半自动 `待发` 状态切换与悬停卡片均经 `FormatChargeBonusPercent` 精确渲染整数/半小数增伤百分比（`+1.5%` / `+120%`）。
- **半自动 1.5s 长按蓄力齐射（V12 数值定型）**：半自动模式下需长按左键蓄力 **`1.5 秒`** 才自动爆发发射（提前松手/冲刺/换弹/切枪/切模式/死亡立即取消，不耗子弹与聚能层数；空匣直接触发原有换弹/空击），消耗弹匣全部剩余子弹（`Rounds = MagazineAmmo`），总伤害 = **`消耗子弹伤害之和 × 40% × (1 + 1.5% × 聚能层数)`**，并附加 **`暴击伤害 +50%`**；服务端权威校验蓄力时长（`≥ 1.32s` 容差）并在 `ServerRememberGenericLaunch` / `PrepareHitReport` / `ComputeServerDamage` 全量复算（`ColdSteelPlayerHitSettlement` 透传 `FireSequence`），同时向远端 3P 同步蓄力态与爆发特效；专用服零 VFX/光源/音频与零 Tick。
- **纯视觉蓄力微颤与 3 阶能量递进 + 发射爆发特效（V9）**：
  - **纯 1P 枪模微颤**：`UM4EnergyAcceleratorComponent::EvaluateChargeJitterOffset` 仅叠加于 1P 枪模相对变换（不触碰镜头/准星/弹道）；ADS 开镜严格归零横向/垂向/俯仰/偏航抖动，仅保留轴向脉动与 `±0.16°` 枪管滚转，零 ADS 瞄准偏移；
  - **蓄力 3 阶增强（`HoldCharge` `0..1`）**：`M_M4Energy_{PlasmaCore,ArcLightning,Accents,MagBar}` 在 `ChargeAlpha` 与 `SemiAutoReady` 基础上新增 `HoldCharge`，随 1.5s 蓄力推进核心涡流、炽白色温、三环电弧分叉、弹匣上涌光波与临界谐振脉冲；
  - **发射爆发特效（`SM_M4Energy_DischargeBurst` + `M_M4Energy_DischargeBurst`）**：498 三角面单 Draw Call Additive Unlit 3D 网体（双环扩散冲击波 + 4 翼轴向电浆枪焰/星芒 + 8 向 3D 放电弧）配合客户端池化无阴影枪口瞬态点光、蓄力爬升音效与准星下方电青蓄力条。
- **0.50s 重型电磁后坐力枪口上跳 + 回正自动换弹衔接（V10）**：
  - 仅在半自动蓄力齐射后触发（不影响常规全自动 M4 手感）：1P 枪模三阶段厚重物理上跳（腰射 `+24.5°` / ADS `+15.2°` 枪口上扬 + `-7.8/-4.3 cm` 后坐抵肩 + `+3.6/+2.0 cm` 上抬 + `-6.2°/-3.2°` 扭矩滚转与高频余震，70 ms 爆发攀升 → 70–220 ms 高位滞空 → 220–500 ms C2 五次平滑回正并精确归 `0.000`），叠加同步 0.50s 1P 镜头冲击（`+6.8°/+4.3°` 仰跳 + 滚转 + 后推）、实视角上抬（`+3.6°/+2.3°`）、FOV 冲击与 `FireTrauma`；
  - `0.00..0.50s` 内全程拦截自动空匣换弹与手动按 `R`（改记为待执行队列），并锁闭开火/再蓄力；`t = 0.50s` 回正瞬间由 `ConsumePendingPostRecoilReload` 无缝触发空匣换弹（训练场与主世界/联机有备弹均自动衔接；切枪或死亡立即干净取消）。
- **AAA 五层 2.0s 电磁弹道能量残留（V10，`SM_M4Energy_RailTrail` + `M_M4Energy_RailTrail`）**：
  - 单 Draw Call 五层立体网体（`1,960` tris、零碰撞、无阴影、3 槽对象池 + 弹着点无阴影瞬态/残留电晕点光），配合 SM6 世界物理尺度零拉伸着色器（1m–220m 全射程不形变）：激光级中央电浆细丝 + 丝绸双螺旋磁通流 + 锐利镂空超音速马赫激波环 + 分段哈希折线发丝级高频静电弧 + 域扭曲电离气雾与速度拉伸微火花；
  - 时序编排：`0.00..0.16s` 炽白电青超音速爆发 → `0.16..2.00s` 持续电青/深蓝电离能量残留 → `2.00..2.50s` 多频噪波有机消融碎裂为星屑淡出；1P 首帧 `TransformWorldToFirstPerson` 精准锁齐三环膛口中心，3P 联机远端经已有 `RedRidgeBeam.Position` 零新增 RPC 自动同步，跳过旧薄条 `SpawnRedRidgeBeam` 防重影，专用服零组件与零 Tick。
- **三段 1.50s 专属蓄力音效 + 替换半自动开火音效（V11，48 kHz / 24-bit PCM WAV）**：
  - **三段式蓄力音效**（基于用户上传音效 1 `6.168s` 精裁并经 Mid/Side 相位锁相 STFT 相位声码器无失真压缩，完整保留 `2.28 → 3.54 kHz` 连续攀升）：`SW_M4Energy_Charge_Start`（`0.400s`，`t=0.000s` 启动接通与初起）→ `SW_M4Energy_Charge_Mid`（`0.960s`，`t=0.325s` 恒功率交叉淡入加速攀升）→ `SW_M4Energy_Charge_End`（`0.340s`，`t=1.180s` 峰值电弧饱和 + 机械锁扣咔哒直抵 `1.50s`）；1P 立体声 + 3P 空间单声道（`_3D` 配 `ATT_M4Energy_Charge_3D` 与 `CON_M4Energy_Charge`），松手打断 `60 ms` 平滑淡出、满蓄触发 `25 ms` 无缝接火，专用服零音频组件；
  - **替换半自动开火音效**（基于用户上传音效 2 `1.152s` 精裁 `75 ms` 头部静默，达成 `<2 ms` 首帧即响爆发）：`SW_M4Energy_DischargeFire`（`1.050s` 1P 立体声）与 `SW_M4Energy_DischargeFire_3D`（`1.050s` 3P 空间单声道，已登记 `FPSPlayerBodyGunEffects` `GunSounds` 白名单），在半自动齐射模式下完全替换原 M4 步枪枪声并移除旧激光叠加音。

## 3. 双盘存储索引（`WORKFLOW.md §4.1`）
- **外置原始源资产（F 盘）**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M4EnergyAccelerator_20261213/`
- **制作主工程与导出产物（F 盘）**：`F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/`（V6 零减面双 UV `.bin`、母版 `.blend`、`stage2_ue_import_receipt.json`）
- **D3D12 视觉验收图板（F 盘）**：`F:/FPSGAMEData/ArtReviews/M4EnergyAccelerator_20261213/`
  - `Sheet1_Blender_Split_And_VFX_Check.png` / `Sheet1B_M4Energy_Gunsmith_Icons.png`（5 枚 1254×1254 圆章）
  - `Sheet2_UE58_D3D12_M4Energy_Hero_And_VFX.png` / `Sheet3_UE58_D3D12_M4Energy_CrossCompat_Seams.png`
  - `Sheet4_UE58_D3D12_M4Energy_ChargeEscalation_And_ExtMag.png`（聚能 0→50→100 层 + 半自动齐射待发 + 原生 14 格加长弹匣）
  - `Sheet5_UE58_D3D12_V5_NativePBR_And_Seams_Macro.png`（V6 机匣拉丝钛金/握把后托切缝/原生 8 格与 14 格灰色突起发光/右侧对称性微距验收）
  - `Sheet6_UE58_D3D12_V6_BeforeAfter_ZeroHoles.png`（V5.1 vs V6 零减面 + 16-bit 切线 + 无锁 Auto-LOD + 背面红显 0 破洞对比验收）
  - `Sheet7A_UE58_D3D12_V7_Details_And_5Foregrips.png`（V8.4 整片零颗粒 CNC 硬表面下机匣 + 7 件精密快慢机 + 下护木 1913 导轨 + 全部 5 款 M4 前握把零侵入实拍）
  - `Sheet7B_UE58_D3D12_V7_All6_RearGrips_Seam.png`（V9 均衡后握把专属二次开发平滑弧线 + 扳机护圈收口 + 4 款改造件同源材质延伸件 × 全部 6 款 M4 后握把零缝隙全景验收）
  - `Sheet8_UE58_D3D12_V9_HoldCharge_And_DischargeBurst.png`（V9 半自动 1.5s `HoldCharge 0.00→0.55→1.00` 逐阶增亮 + `SM_M4Energy_DischargeBurst` 爆发发射特效 UE 5.8 D3D12 实拍）
  - `Sheet9_UE58_D3D12_V10_RailTrail_2s_Lifecycle.png`（V10 AAA 五层电磁弹道残留 `0.04s / 0.45s / 1.25s / 2.05s` 全生命周期 + 近距微距 + 1P 顺枪管视角 UE 5.8 D3D12 实拍）
  - `Sheet10_M4Energy_V11_Audio_Waveform_Spectrogram_QA.png`（V11 48kHz/24-bit 三段 1.50s 蓄力 + 替换开火音效波形与 0–8kHz STFT 频谱连续性验收板）
- **制作脚本（D 盘）**：`D:/FPS3D/FPSGAME/Tools/M4EnergyAccelerator_20261213/`（含 `step4_master_m4_energy_audio.py`）
- **UE 正式资产包**：`/Game/Weapons/M4/EnergyAccelerator_20261213/`（含 `Audio/{SW_M4Energy_Charge_{Start,Mid,End}[_3D],SW_M4Energy_DischargeFire[_3D],ATT_M4Energy_Charge_3D,CON_M4Energy_Charge}`、`VFX/SM_M4Energy_{DischargeBurst,RailTrail}`、`DA_M4Energy_LODSettings`、`Materials/M_M4Energy_*` 与全部 V6 零减面网格）
- **改枪台与背包图标（D 盘）**：5 枚 `FramedFirearms`（`1254×1254`）+ 5 枚 `512×512` 透明件图 + `Content/ColdSteelData/Icons/ue_m4a1_m4a1_energy_accelerator_system.png`（`800×320`，V5.1 航天拉丝钛金 + 原生 8 格聚能弹匣）。
