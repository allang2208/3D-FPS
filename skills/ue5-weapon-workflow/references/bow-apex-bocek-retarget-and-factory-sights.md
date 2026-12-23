# 三弓 Apex Bocek R6 重定向、93 骨 Manny 抓握精修、1× 动态原厂环瞄与联机专服契约

本参考沉淀自 2026-12-22 至 2026-12-23 三弓（边境复合弓 `bow_frontier_compound`、猎手长弓 `bow_dark`、高地长弓 `bow_woodsteel`）Apex Bocek R6 动作升级、原创 `V11d` 快速近战斜下挥砍及出厂 1× 机械环瞄全链路交付中可跨武器复用的硬性工程结论；制作工具链见 `Tools/FrontierBow_ApexBocek_20261222/`、`Tools/FrontierBow_Apex_Game_20261222/`、`Tools/BowApexRetarget_20261223/` 与 `Tools/BowFactorySights_20261223/`。

---

## 1. 93 骨 `M4` Manny 弓视模共享骨架与原生核准抓握（替代 V9 裸手 SDF）

- **单骨架服务三弓与全套服装**：构建 93 骨 4-LOD Non-Nanite 裸臂视模 `SK_FrontierBow_Apex_Manny`（91 根核准 `M4` Manny 手臂/躯干骨 + 2 根弓锚骨），在 `Content/ColdSteelData/modular_outfits.json` 中同时为 `jason` 与 `kaitlin` 登记 `rig_profile: "M4"`，三把弓 81 条 60 Hz 动画共用同一骨架并零偏移复用全套衣袖与手套。
- **严禁把 V9 裸手张掌 SDF 优化器硬套在握拳基姿 `M4_BareArmsV7` 上**：跨骨架强压会产生食指折叠压扁（`0.09×`）、拇指扭曲与 `hand_stretch` 飙升至 `4.33×` 的不可逆畸变。
- **核准抓握与腕肘精修标准（`convert_tracks.py::apply_approved_left_grasp_and_wrist`）**：
  1. 手掌 + 4 掌骨 + 15 指节直接沿用零误差原生核准握姿 `grasp_native.json`，按各弓真实握把截面微调贴合（同时锁死 `bow_grip` 位置 `0.0000 cm` 不漂移 ADS）：如猎手长弓握点下移至木箭台下沿下方（`-7 cm` 净空避让箭矢穿手）。
  2. 以 $C^2$ 平滑 1-DOF 肘部外展极轴解算拉直折腕（高地长弓同步肩部后收 `3.8 cm` 消除 `50°–63°` 折肘断腕），将三弓 `AdsHold` 腕角由 `37.1°–48.5°` 压至 `11.3°–13.9°`、`Draw` 腕角由 `52.1°–61.5°` 压至 `29.6°–33.5°`。
  3. 前臂扭骨按 `M4_BareArmsV7` 真实蒙皮权重分配为 `lowerarm_twist_02 = 0.48`、`lowerarm_twist_01 = 0.94`，做连续角度解卷绕并**移除 `172°` 钳位截断**，使腕部残余扭转 `≤ 6.6°`、腕部皮肤拉伸 `p99 ∈ [1.09, 1.30]`、手部拉伸峰值降至 `1.80–1.94×`、骨长误差 `≤ 0.00001 cm`。

---

## 2. 模块化厚长袖腰射防切镜与零跳变闪烁

- **根因**：腰射拉弓时若 `pelvis..spine_05` 保持静止，`SK_M4_FittedSleevesV1` 胸肩蒙皮会在腋下出现 `42–59×` 极端拉伸并使胸前三角面切入左视野，表现为左侧黑块或闪烁穿模；线性钳位肩高又会在临界点产生 `-13 cm` 阶跃闪动。
- **解决契约**：
  1. 烘焙期让 `pelvis..spine_05` 跟踪双肩中点与水平偏航（限幅 `±55°`），将腋下蒙皮拉伸 `p99` 收敛至 `≤ 2.85×`，视锥切入顶点数归 `0`。
  2. 全轨道视模刚性后移 `-8.5 cm` 贴近镜头、离线防露边阈值 `≥ 15 cm`，并保留运行时 `KeepSupportShoulderBelowView()` 改为 **$C^2$ 平滑斜坡**，覆盖 `+3.5 cm` 厚袖套、`112°` 冲刺 FOV 与蹲姿均 `0` 露边、`0` 闪烁。

---

## 3. 1× 原厂机械环瞄全动态 ADS 与跨弓多弓架共形适配

- **禁止用 `Mount.GetRotation().Inverse()` 锁死 ADS 旋转**：旋转锁死会把 Bocek 原生 ADS 的倾弓、呼吸、放箭回震与搭箭动态全部抹平，退化为僵硬的旧式平移 ADS。
- **常量平移全动态 ADS 契约（`BowPresentation.cpp`）**：
  - 补齐完整 9 条原生 ADS 轨道（`AdsIdle / AdsIdleEmpty / AdsDraw / AdsHold / AdsLetDown / AdsRelease / AdsNock / AdsQuickNock / AdsChainNock`）及 `AdsDraw / AdsRelease` 30 Hz 相机轨；
  - 1× 原厂铁瞄模式改用常量相机空间平移 `TargetAnchor - AdsHoldSightBaseCM()`，既 100% 保留原生倾弓与动作节奏，又使满拉中心针零误差归中（D3D12 实测 `0.00 px`）、`BowRelease.cpp` 维持 0 散布中心射线落点；`bow_ads_sight_distance_cm = 56`、`bow_ads_fov_scale = 0.82` 兼顾右腕零裁切与视野清晰；
  - 装 2×/4× 倍镜时在 `BowArmsMeshComponent.cpp` / `BowPresentation.cpp` 禁用旧骨架扭腕与旧搭箭导向并设开镜变焦起点 `0.20`，实现与倍镜平滑互换。
- **多弓架共形适配与目录闭环**：
  - 原厂机械瞄具支架通过 `BVHTree` 覆盖同一把弓的全部改装弓体（6–10 款弓架）共形贴合、零浮空穿模，无碰撞，3 级 Non-Nanite LOD（`[1.0, 0.25, 0.08]`）；
  - 同步登记三处入口：`ColdSteelBows.cpp::IsShippedDarkBowPartMesh()` 白名单、`bow-gunsmith.json` 的 `part_overrides.sight.false` 与 `factory_icon_sources.sight`、以及 `ColdSteelWeaponIconCatalogCommandlet.cpp` 默认图标导出清单（图标贴图 `TC_EDITOR_ICON`）。

---

## 4. 单调 PCHIP 拉弓进度校准、全改造联动与专服安全余量

- **裁尾重定标**：GMod/Apex 拉弓动画末尾常有约 `20%` 静止拖尾；须用单调 PCHIP 同步重定标骨骼轨与 30 Hz 相机轨，裁去静止死区使前 `88%` 连续拉弓、末段 `88%→100%` 过拉锁轮并在 `t = 1.00` 以 `≤ 0.0031 cm` 接缝精准落点 `Hold[0]` / `AdsHold[0]`。
- **权威余量与全改造联动**：
  - 为 `bows.json` 生成匹配的 `draw_curve`，并校验对 `ColdSteelBowAuthority`（`DrawAge >= BowDrawSeconds * Charge - 0.2`）始终保持正安全余量（如 `+0.049`），避免客户端满拉视觉早于服务端放箭判定；
  - `UBowFlexMeshComponent::ApplyStringLoad(..., &DrawAnchorCM)` 传入实际满拉锚点 `DrawAnchorCM`，确保 1P/3P 全部复合弓体偏心轮与弦程吃满 `39.5 cm` 完整行程；
  - 拉弓音效严禁写死 `1.0×` 音高，按 `BaseDraw / ModdedDrawSeconds` 限幅 `[0.82×, 1.45×]` 随改造加速同步伸缩；左键连射搭箭 `BeginDrawEntry()` 必须接入 `Mods.Nock`。

---

## 5. 原创 1P 弓快速近战（`V11d` 锁肩纯铰链肘鞭）与 `bBowAuthoredTiming`

- **解剖发力结构**：避免整臂前甩扭曲左腕与露肩。采用锁肩（肩位移 `≤ 8.2 cm`）+ 贴身收肘支点（`~83°` 蓄鞭）→ 沿肘轴纯 1-DOF 铰链爆甩（`0.000°` 离轴、弓梢高速划出左下屏幕）→ 9 帧 `100%` 离屏预对齐 → 零晃动直抬回正至 `LoadedIdle[0]`（首尾接缝 `0.000 cm`）。
- **单时钟与联机取消闭环**：
  - `FPSQuickCombatComponent` 启用 `bBowAuthoredTiming` 1:1 原速时钟（`Release / Cock / Contact` 按 `ClipLength` 比例映射 + 实命中 `45 ms` 卡肉），并在 `GetCameraMotion()` 中仅保留实命中冲击而不叠加旧程序挥弓镜头，彻底消除双镜头；
  - 检视/拔弓剪辑按需裁去无对应道具段（如无箭袋的箭袋检视、非拉栓武器的侧拉段）并以 $C^2$ 衔接过渡、同步裁齐音频前导静音使破风峰踩准过准星时刻；
  - `ColdSteelQuickCombatAuthority::ClientQuickCombatRejected` 触发时必须立即 `Bow->CancelAction(true)` 同步止停 `UBowWeaponComponent` 与本地挥砍音效 `S_FrontierApex_Melee`。

---

## 6. 3P、专用服（`-NullRHI`）与渲染性能硬门禁

1. **3P `LetDown` 原生相位与远端外推**：`FPSBodyBowMotion.h` 将 Apex 正向 `LetDown` 映射回原生 `Bow.Sparrow.Draw` 并反演相位 `1.f - T`；`FPSPlayerBodyBow.cpp` 对部分拉距缓收按 `* LetDownPhase` 缩放远端外推速率，避免松弦时队友画面抽搐。
2. **裁剪纯 1P `Ads*` 轨道**：`FPSPlayerBodyBow::CaptureBow()` 过滤 9 条纯 1P `Ads*` 剪辑（减小复制结构体体积并免除远端客机 9 次无用 `LoadSynchronous`）；`BowEquipment.cpp` 与 `WeaponOwnershipPreloadSubsystem.cpp` 在 `IsRunningDedicatedServer()` 下跳过 9 条 1P `Ads*` 动画及全部纯本地音频加载。
3. **3P 精细副件剔除与隐藏阴影跳过**：3P 弓体附加件设 `LDMaxDrawDistance = 5000 cm`，并在 `FirstPersonShadowOptEnabled()` 开启且本地隐藏 1P 代理时跳过 `SetCastHiddenShadow(true)` 渲染。
4. **Non-Nanite 3–4 级 LOD 门禁**：骨骼视模与 1P/3P 动态挂载机械瞄具保持 Non-Nanite，强制 3–4 级 LOD 且冷启回读屏占比 `[1.0, 0.25, 0.08]` 严禁全 `0`；8/8 机械音效全部 `FORCE_INLINE`。

---

## 7. UE 5.8 Python `MaterialExpressionVertexColor` 静默断线暗坑

- 在 UE 5.8 Python 材质构图脚本中，调用 `unreal.MaterialEditingLibrary.connect_material_property(vc, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)` 会**静默返回 `False`** 并留下断开的黑色 BaseColor（实际 RGB 输出引脚名是空字符串 `""`）。
- **硬性门禁**：所有材质连线必须使用空串 `""` 并显式 `assert` 返回值为 `True`，全部不透明武器/瞄具材质显式设置 `used_with_static_lighting = True`，落盘后必须在独立新进程 `-NullRHI` 冷启回读确认 `MP_BASE_COLOR` 节点类与材质标志全部生效，并同步修复 `Tools/` 重导入脚本防止二次重导回退。
