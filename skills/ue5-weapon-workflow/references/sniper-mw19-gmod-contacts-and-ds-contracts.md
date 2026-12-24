# MW19 狙击枪 GMod 移植、Blender↔UE 1:1 蒙皮红线、多后托 BVH 落位与专服 3P 契约（2026-12-24）

**第一条（FPSGAME）　文件位置与引用路径。** 先查[制作目录与功能索引](../../../Docs/Production/README.md)与[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)。游戏内资产使用 `/Game/...` 包名，制作源与回执归 `F:/FPSGAMEData/ArtProduction/`，审片图归 `F:/FPSGAMEData/ArtReviews/`。

本契约沉淀自 **SVD（`ue_svd`）/ SVCh（`ue_svch`）/ M24（`ue_m24`）MW19 GMod 全套动作与音频库**、**SVCh 原厂消焰器非破坏拆分**、**RSh-12 前握把低位 COD 切枪**与**全 14 枪传说战术枪托升级**的实战排雷经验。

---

## 1. Blender ↔ UE 5.8 真正 1:1 零篡改导出红线

- **严禁在 1:1 坐标/轴系转换之后再叠 UE 端二次扭臂后处理**：此前 `convert_tracks.py` 在精确转换后叠加 `relax_wrist_swivel_ue` / `enforce_ue_arm_twist`，导致拉栓右肘偏离 Blender 审批源 `8.2–9.35 cm`、近战大臂被额外扭转 `99.5°–104.2°`，出现“Blender 审片完全正常、进 UE 立即扭腕错位”的反复返工。
- **正确管线**：
  1. 全部肘极向、腕折上限（手背朝上俯握优先）、大臂/前臂三段平滑扭转分配（`upperarm → upperarm_twist_01/02 → lowerarm` 单段扭转 `≤ 25°`）必须在 **Blender 源端**求解落盘；
  2. 转换到 UE 5.8 仅做精确坐标系映射（蒙皮矩阵偏差 `0.000° / 0.000 cm`），严禁在导出端二次覆写肘/肩旋转；
  3. 严禁对 `*_03_*` 末节叶骨套用未经轴系验证的原始旋转提取，优先采用原项目已验收姿态的精确代数逆变换并施以人体单自由度铰链上限。

---

## 2. 未缩指尖 V9 手模 × 实时 UE LOD0 3D `BVHTree` 多后托落位法

- **消除三大几何错位根源**：
  1. 严禁用缩指版 `motion.ref` 求解后套入未缩指尖的 UE 实机 `SK_*_V9`（会导致指尖实机穿入/偏离 `0.8–1.2 cm`）；
  2. 严禁用过时旧版网格或稀疏顶点 2D SDF 求解接触（易漏检贴腮板/新版碳脊托高度差与开放壳法线反转）；
  3. 必须直读 **UE 5.8 实时 LOD0 几何体**配合未缩指尖 V9 蒙皮网格，使用全量外向射线 3D `BVHTree` 精算接触。
- **多改装后托逐款纯位移落位法（SVD 6 后托范式）**：
  - 保持已获用户认可的原厂握姿与全部 **19 根指骨局部旋转 `0.00°` 零改动**；
  - 仅求解每款改装后托（`skel / core / qr / tele / modstock / sniperskel`）独立的 **3-DOF 纯平移落位**，叠加 $C^2$ 五次进出过渡、自然肩随动与枪身/瞄具净空门禁（如 `body/PSO-1 ≥ +0.30 cm`），由 C++（如 `ResolveSVDMeleeStockClip`）按已装 `StaticMesh` 名称精确路由，彻底根除单套通用近战在多后托上的 `0.6–3.0 cm` 悬空或错位。

---

## 3. MW19 狙击枪快速近战空挥↔命中定格防闪回与两档冲刺

- **空挥↔命中定格零闪回四项门禁**：
  1. 空挥与对应招式命中定格在切换窗口前（如 `f0..f14`）的全部 **101 骨**必须保持 `0.000000 cm / 0.000000°` 逐位一致，保证命中瞬间零跳变、零插队；
  2. `QuickCombatPresentation.cpp`（`ConfigureForRifle` / `GetCameraMotion`）与 `QuickCombatContact.cpp` 必须显式加入 `!UsesMW19*Motion()` 守卫，防止旧时钟把接触帧推迟 `~120 ms` 导致挥毕反向闪回与旧镜头覆盖；
  3. `#1` 横扫空挥须保证挥穿扫出视野下沿（`ndcY_top ≤ -1.7` 杜绝小臂挡镜），`#2` 反手斜斩须对齐手背零扭转平面并使左手避让 6×/PSO 瞄具物镜；
  4. 客户端 `NM_Client` 启用命中定格本地预测，同时在 `ColdSteelQuickCombatAuthority.cpp` 的 `ClientQuickCombatRejected` 中：若 `Pawn->GetWeaponState() == EAKMWeaponState::QuickCombat`，必须同步调用 `Pawn->InterruptActionsForPriority(false)`（并在 `ResetActionsForPriority` 清零 `bMW19MeleeHitSwitched`），防止服务端拒单后 1P 播完 1.3s 假挥击并锁死开火。
- **ADS 零漂移与两档冲刺**：
  - `aim_idle` 严禁混入 `blend_walk[1]` 行走晃动层（实测 `WPN_root / RearSight / FrontSight` 漂移 `0.000000 cm / 0.000000°`）；`FPSGAMECharacterActionPose.cpp` 须把所有轻质/特殊枪机开火 clip（如 `M24FireLightAnimation` / `M24AimFireLightAnimation`）纳入 `bFireAction` 防 ADS 过渡叠加。
  - 一档常规奔跑（横胸压低）与二档战术冲刺（高抬开放中心视野）须保持全部状态接缝 `0.0000 cm`、与 `M4TacticalSprintComponent` `SuperRaise` 对齐，并通过后置肩 + 连续 2-Bone IK 根除二档右臂倒置折腕与 `super_sprint_out` 左肘入镜。

---

## 4. 非破坏性骨骼原厂消焰器拆分（SVCh 范式）

- 从在役 `SkeletalMesh`（如 `SK_SVCH_RealFoldingSights`）拆分原厂消焰器时：
  1. 仅按焊接几何岛拆出为**末尾新材质槽**（如槽 `9: SVCH_FactoryMuzzle`），**严禁改动原有槽位 `0..N-1` 的顺序与槽名**（保护 `modular_outfits.json` 的 `MI_Manny_01/02` 索引）；
  2. 完整保留预补偿顶点色与全部 **18 组 BareSkinV9 裸臂矫正 MorphTarget**（残差 `≤ 1.5e-5 cm`）；
  3. 拆离后确保裸枪管端面水密闭合零破洞；分离 **`MuzzleMount`**（裸管端面，供全部改装枪口/消音器无缝套接）与 **`MuzzlePoint`**（原厂消焰器前端，供裸枪枪口火光与弹道出射）；
  4. 同步在 `FPSPlayerBodyEquipment::CaptureWeapon` 登记 `bDSCustomMuzzle` 专用服逻辑隐槽兜底。

---

## 5. 专用服 `-NullRHI` 3P 枪声、路径后缀与非替换后托防误隐

- **`FittedGunReports::Find()` 强制全覆盖**：凡由 `LongGunAudio::Resolve` 驱动开火/消音音频的长枪（含 `ue_svd` / `ue_svch` / `ue_m24`），均须登记于 `FPSPlayerBodyGunEffects.cpp` `FittedGunReports::Find()`；否则 `-NullRHI` 专服因未加载 `SoundWave` 导致远端 3P 枪声静默。
- **3P `W.GunSounds` 白名单路径后缀陷阱**：`TSoftObjectPtr<USoundBase>(FSoftObjectPath(Path))` 与运行时加载的 `USoundBase` 比对时要求含 `.AssetName` 后缀；向 `W.GunSounds` 添加无后缀机械音路径（如 `RSH12WeaponAssets::ForegripDrawSoundPath`）时，必须通过 `LongGunAudio::Asset(...)` 规范化，同时在 `WeaponOwnershipPreloadSubsystem` 包入 `if (!IsRunningDedicatedServer())`。
- **专服 `-NullRHI` 区分“替换型后托”与“附加型贴腮板”**：M24 装备贴腮板 `m24_cheekrest` 时 `HasSkeletonStock()` 仍为 `true`，但原厂枪托未被替换！在 `FPSPlayerBodyEquipment::CaptureWeapon` 的 `bDSPrimary` 分支中：
  - `M24_FactoryStock` / `M24_FactoryChassis` 仅在 `SniperSkeletonStock::UsesM24DirectStock(Character->StockAttachment)` 时隐藏，`M24_FactoryRearSeat` 在直换托或先进枪机时隐藏，通用 `SlotStr.Contains("FactoryStock")` 必须显式排除 `M24_FactoryStock`；
  - 凡原厂槽名不含 `"FactoryStock"` 的武器（如 SVCh `KVInhibitor_stock` / `SVCH_New_FactorySights` / `KVInhibitor_mag` / `bullet_338lp`、SVD `Magazine` / `SVD_InterfaceSteel`、Saiga-12K `Saiga12K_Stock*` / `Saiga12K_RearGrip` / `Saiga12K_Magazine`）必须全部补齐显式 `bDSPrimary` 逻辑隐藏兜底；
  - 1P/3P 骨挂模块化后托（含全 14 枪传说战术枪托）维持 **Non-Nanite + 4-LOD（`100%/35%/12%/4%`，显式屏占比 `[1.0, 0.30, 0.12, 0.04]`）+ 0 碰撞 + 原生 `WeaponWetness`**，并全系关闭 `CastShadow / VisibleInRayTracing / AffectDistanceFieldLighting / AffectDynamicIndirectLighting`。
