# 森林狼 (`ForestWolf` / `AForestWolfMonster`) 四足犬科模板跨盘源与终版交付索引

本条目遵循 `FPSGAME/WORKFLOW.md §4.1` D/F 双盘存储规范，作为 D 盘工程侧入口登记最终定稿资产、可编辑源、核心生产脚本与可逆清退归档。

## 1. 最终留存正式资产与可编辑源（只保留认可终版）

- **UE 5.8 正式资产包**（`Content/` → `F:/FPSGAMEData/Content/`，由 `Config/DefaultGame.ini` `DirectoriesToAlwaysCook` 覆盖 `/Game/Monsters/ForestWolf`）：
  - `/Game/Monsters/ForestWolf/` 共 **46 个 `.uasset`**（`73.06 MiB`）：
    - 骨骼网格与骨架：`SK_ForestWolf`（3 档 Non-Nanite 显式 LOD：`25,784 / 13,983 / 7,199` UE verts，`2` 纯净材质槽 `Body` + `OralTeeth`，无尾部白片）、`SK_ForestWolf_Skeleton`（Rigify `animals.wolf` / `SKEL_CanineMaster` 完整犬科解剖链）、软体尸体网格与笼体资产（`M14SoftBodyDeath` 连续 XPBD 软体交接）。
    - 材质与贴图：`M_ForestWolf_{Body,OralTeeth}` + `T_ForestWolf_{Body,OralTeeth}_{BC,N,ORM}`（`NeverStream=False`）。
    - 动画（24 条 60fps `AnimSequence`，全量确认 `AnimInterpolationType::LINEAR`）：基础步态与转向（`Idle`、`IdleAlert`、`Walk`、`WalkTurnLeft/Right`、`Trot`、`Run`〔ApexWolfV9.1 `30f/0.500s` `565 cm/s` `2.825 m` 步幅〕、`RunTurnLeft/Right`、`TurnInPlaceLeft/Right`）、交互与受控（`Howl`、`HitFront/Left/Right`、`StunLoop`）、**Combat V2.3 / Pounce V4.1 丝滑精修 4+1 套件**（`AttackQuickBite`→`A_ForestWolf_AttackBite` `0.817s`/`68°`、`AttackClaw`→`A_ForestWolf_AttackClaw` `0.917s`/`62°`、`AttackBite`→`A_ForestWolf_ER_DoubleSnapBite` `1.050s`/`68°·70°`、`AttackRunBite`→`A_ForestWolf_ER_DashCarveBite` `0.850s`/`68°`/`+116 cm`、`AttackPounce`→`A_ForestWolf_AttackPounce` V4.1 `1.050s`/`70°`），方案 X 节奏重力倒地起手（`Death`），并按用户要求保留原资产（`A_ForestWolf_ER_RearSlamStrike`、`A_ForestWolf_AttackRunBite`）作兼容/回滚资产。
- **F 盘最终可编辑源根目录**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/`（41 文件，`206.24 MiB`）
  - `Source/Meshy_ForestWolf_Raw.glb` — 原始 Meshy GLB（SHA-256: `F9CDB7686CD2F6BC60A17D9769C540DBF70E0E59BAFFAE472F7B9ABA6306CAA0`）
  - `References/` — 四视角母版参考图（`01_front_oblique.png` ~ `04_front_straight.png`、`manifest.json`、`prompts.md`）
  - `Master/SK_ForestWolf_Master.blend` — Blender 5.1 终版主母版（含重建口腔/牙齿/舌体、无弧弯刚性平面骨链、2 材质槽洁净尾部与 Rigify 骨架）
  - `Textures/T_ForestWolf_{Body,OralTeeth}_{BC,N,ORM}.png` — 6 张终版 PBR 贴图源
  - `Exports/SK_ForestWolf_LOD{0,1,2}.fbx` — 3 档显式 LOD FBX
  - `Animations/A_ForestWolf_*.fbx` — 24 条终版 60fps 动作 FBX
- **F 盘终版生产回执与求解器数据**：`F:/FPSGAMEData/ArtProduction/ForestWolf/`（30 文件，`5.15 MiB`）
  - `Stage2_Master/`：`step2_master_manifest.json`、`step2b_clean_tail_report.json`、`wolf_landmarks_cm.json`
  - `Stage3_Anims/`：`canine_solved_batch{1,2}.npz`、各终版审计 JSON（含 `combat_v2_audit.json`、`run_v9_audit.json`）、旧版 FBX 回滚备份 `Backups_20261222/`、`wolf_rig_geom.json` 及终版运行/死亡脚本所依赖的 `AvpDeathRefs/AVP_Fox_*.fbx`、`AvpRunRefs/AVP_Fox_Run*.fbx`
  - `Stage4_UE5/`：`ue5_import_receipt.json`、`stage4d_polish_receipt.json`、`stage4g_er_combat_kit_receipt.json`、`stage4g_combat_v2_receipt.json`、`stage4h_run_v9_pounce_v4_receipt.json`、`stage4i_smooth_polish_receipt.json`、`SoftCorpse/`（XPBD 笼体/表面/蒙皮嵌入数据）
  - **F 盘审片目录**：`F:/FPSGAMEData/ArtReviews/ForestWolf/20261222-CombatV2/`、`F:/FPSGAMEData/ArtReviews/ForestWolf/20261222-RunV9-PounceV4/`、`F:/FPSGAMEData/ArtReviews/ForestWolf/20261222-PolishSmooth/`、`F:/FPSGAMEData/ArtReviews/ForestWolf/20261223-DeathFix/`（软体兜底修复实拍）、`F:/FPSGAMEData/ArtReviews/ForestWolf/20261223-PoweredRagdollV3/`（Powered Ragdoll V3 三场景 D3D12 实拍验收）
- **D 盘终版核心脚本与 C++ 运行时**：
  - 核心生产/导入脚本（`Tools/Monsters/ForestWolf/`）：保留原 19 份并新增 `canine_combat_v2_attacks.py`、`canine_run_v9_solver.py`、`step3p_bake_combat_v2_blender.py`、`step3q_bake_run_v9_pounce_v4_blender.py`、`step3r_bake_smooth_polish_blender.py`、`step4g_import_combat_v2_ue5.py`、`step4h_import_run_v9_pounce_v4_ue5.py`、`step4i_import_smooth_polish_ue5.py`
  - 运行时源码：`Source/FPSGAME/Monsters/ForestWolfMonster.{h,cpp}`、`MonsterRagdollPhysics.{h,cpp}`、`MineMonsterDeathAuditCommandlet.cpp`、`WolfMonster.{h,cpp}`、`QuadrupedAnimationTemplate.{h,cpp}`、`MonsterBTNodes.cpp`、`MonsterCoreStats.cpp`、`MonsterPreloadRegistry.cpp`、`DevelopmentSpawnComponent.cpp`（F6 刷怪接入）

## 2. 关键定稿规格摘要

- **模型与动作标准**：严格平面关节弯折（零弧形橡胶腿）、口腔重建可张颌、2 槽洁净材质、待机/受击/眩晕足底零漂移、非匀速爆发节奏、Scheme X 重力倒地衔接 `M14SoftBodyDeath` 连续软体尸体。
- **Combat V2.1 宽张口零滑步 4+1 战斗升级（2026-12-22）**：
  - 剔除熊立拍地 `ER_RearSlamStrike` 与重复旧 `AttackRunBite`（均原位保留在盘上供回滚），启用 4 近战 + 1 飞扑自然距离/速度路由（`ActiveMeleeVariant = 0..3`，联机 `OnRep_ActiveMeleeVariant` 同步），并将全招大张口提至 `62°–70°`（保持 `12–23` 帧 + 轻微扬吻突出獠牙）及攻击频率降低约 40%（`BiteCooldown` `0.85→1.65s`、`BiteRecovery` `0.05→0.14s`、`PounceCooldown` `3.2→5.3s`、`PounceRecovery` `0.06→0.18s`）：
    1. `AttackQuickBite`（`A_ForestWolf_AttackBite` `0.817s`，`68°` 宽张口 `12f` + `0 cm` 胶囊滑步 + 真实前爪抬步，0 夹逼，漂移 `≤0.83 cm`）
    2. `AttackClaw`（`A_ForestWolf_AttackClaw` V3.2.1 `0.917s`，`62°` 咆哮单右爪前劈 + `+26 cm` 锁地跟步，0 后腿夹逼，漂移 `≤1.01 cm`）
    3. `AttackBite`（`A_ForestWolf_ER_DoubleSnapBite` V2.1 `1.050s`，`68°/70°` 双段大口 `22f`、命中 `0.22..0.36s`/`0.50..0.66s` + `+24/+26 cm` 交替迈步，中段 `0.35..0.48s` 连续平滑转向无 55° 瞬转，漂移 `≤1.29 cm`）
    4. `AttackRunBite`（`A_ForestWolf_ER_DashCarveBite` V2.2 `0.850s`，`68°` 凌空大口 `14f` + `+116 cm` 顺势冲刺 `1.5a-0.5a³` 适配 `565 cm/s` 疾跑，漂移 `≤1.17 cm`）
    5. `AttackPounce`（`A_ForestWolf_AttackPounce` V4 `1.050s`，起跳距 `320–620 cm`、`+54 cm` 疾跑顺势压身起跳 `0.00..0.16s` + `76 cm` 爆发抛物线 `Alpha^0.86` `1280 cm/s` + 空中前 55% 公平微追瞄 `±16°` + 全程 `70°` 宽口扬吻直扑面门 `29f` + 贴脸合颚 + `+45 cm` 落地四爪铲地滑刹 `0.60..0.78s` + `0.72s` 平滑回转，夹逼 `42→3`）
  - **+25% 提速与丝滑精修 Run V9.1 + Combat V2.3 / Pounce V4.1（2026-12-22 终版）**：
    - 根除 UE 默认 URO 跳帧（关闭 `bEnableUpdateRateOptimizations`，改由 `UMonsterPresentationBudget` 22m 内原生满帧 + 远距 30/15fps + `OnlyTickPoseWhenRendered` 专服/屏外 0ms）、新增 `UQuadrupedTemplateAnimInstance::SyncPoseTransition()` 消除攻击混合 0→1 瞬跳、修复 `TurnInPlaceSideAlpha` 左右反转 1 帧跳变、`Chase→Idle` 改用 `BrakingDecelerationWalking=2400` 柔和减速并放宽冷却滞回 `StopGrace` `28→70 cm`。
    - 全部 5 招战斗动作采用五次 C2 抬落步曲线与 `smooth_boost=2.2` 求解 + 全骨四元数同半球连续烘焙 + 舌/耳微随动，最大关节角加速度由 `20.6–25.9°/f²` 骤降至 `8.5–11.1°/f²`（降幅 2.3–2.9×），全招 `minZ ≥ +0.28 cm`、`AttackBite/AttackPounce` 0 夹逼；`Run / RunTurnL / RunTurnR` 升级为 `30f / 0.500s`（`2.00 Hz`、`2.825 m` 自然步幅、`565 cm/s`）+ 躯干微扭 + 耳尖随动，全部 8 条动画与既有步态确认 `AnimInterpolationType::LINEAR`。
  - 根除滑步：移除攻击前摇倒退滑步与 180 cm 处 `Idle` 太空步（`MaintainCombatSpacing` 仅在 `< ~90 cm` 贴脸防穿模微退），`MeleeCameraClearance` `126→56 cm` 消除 2m 空气墙，`BlendSeconds` 提至 `0.11–0.13s`。
  - **2026-12-23 软体死亡陷地与抽动修复（作为 `fps.ForestWolf.DeathMode=0` 回滚兜底保留）**：修复 `M14SoftBodyDeath` 在 `bTraceComplex=true` 单面地形/空心地板下射线漏检与底面法线误判问题，新增 `SafeTraceTopZ` 地面找回、零应变抬离与 `5.0s` 强制静置兜底（实拍见 `20261223-DeathFix/`）。
  - **2026-12-23 死亡系统全面升级 — Powered Ragdoll V3（已剔除旧软体切换与预载冲突，并推广至全工程骨骼怪）**：
    - 已彻底移除森林狼旧 `fps.ForestWolf.DeathMode` 软体切换分支与 `DA/SK_ForestWolf_SoftCorpse` 运行时预载，100% 独占 `SK_ForestWolf_PhysicsAsset` 25 根刚体 + 24 处单向铰链 Powered Ragdoll V3（保留活体 4K 顺滑毛发 PBR 法线与硬朗骨骼体积，彻底告别四面体软体“泄气气球”塌陷）。
    - **全工程统一推广**：已将 Powered Ragdoll V3（活跃非循环死亡动画驱动 Chaos SLERP 电机 `bUpdateJointsFromAnimation` + 末端→近端→核心三阶段生理衰减 + 躯干触地 `2.4×` 加速泄力 + 命中部位创伤弱化 `0.18×` + 四足防轴向脊椎屈曲）统一推广覆盖全工程 35+ 种关节骨骼怪，并清除旧松垮 `else` 分支与 `UMonsterCorpseRagdollComponent` 的旧 SoftCorpse 劫持冲突（仅无骨肉体/无关节碰撞体怪保留 `M14SoftBodyDeath`）。
    - **UE 5.8 回归与 D3D12 实拍验收**（DLL `2026-12-23 13:38:50`，`BUILD_EXIT=0 / OUR_STALE=0`）：`MineMonsterDeathAudit` **`23/23 PASS`** + `-HuskOnly` **`4/4 PASS`**（合计 **`27/27 PASS`**），全家族 D3D12 实拍目录 `F:/FPSGAMEData/ArtReviews/Monsters/20261223-PoweredRagdollV3-Rollout/` 与森林狼三场景目录 `F:/FPSGAMEData/ArtReviews/ForestWolf/20261223-PoweredRagdollV3/` 全部 `freezeJump=0.00 cm`、`postFreezeTick=0`。
  - **2026-12-29 Combat V2.4 全 5 招抬头朝镜重构 × 运行时闭环动态盯镜层（`CameraAimCombat_20261229`）**：
    - 修正 5 条现役攻击动画（`AttackBite` / `AttackClaw` / `ER_DoubleSnapBite` / `ER_DashCarveBite` / `AttackPounce`）原有吻部下倾 `-15°~-28°` 且偏头躲镜问题：保持零滑步躯干与足锁不变，通过前庭-颈反射上扬 `neck_01/neck_02/head` 至吻部仰角 `+20°~+26°`（飞扑顶点 `+8°~+12°`）、横向收敛至 `±2°~±6°`，经 Blender 5.1（`step3s_bake_camera_aim_combat_blender.py`）烘焙 60fps FBX 并通过 1P 站姿镜头 `Z=162 cm` 前后对照板目检（`F:/FPSGAMEData/ArtReviews/ForestWolf/20261229-CameraAimCombat/BeforeAfter_1P_POV_Compare.png`），经 V4.2 `Invoke-UEPython.ps1`（`step4j_import_camera_aim_combat_ue5.py`）更新全部 5 份 `.uasset`。
    - 新增运行时全状态持续盯镜动画节点 `FForestWolfHeadAimNode`（`Source/FPSGAME/Monsters/ForestWolfHeadAimNode.{h,cpp}` + `QuadrupedAnimationTemplate.cpp` + `ForestWolfMonster.{h,cpp}` 全态 `ReplicatedAimTarget`）：一旦锁定目标，在奔跑/小跑/步行/转弯（`Chase`）、对峙待机/原地转向（`Idle`）、招后恢复（`Recovery`）、全 5 招攻击（`Bite/Pounce`）、嚎叫（`Howl`）与受击硬直（`Hit*`）全状态持续跟踪目标摄像机镜头（`18..4200 cm`，绝对仰角护栏 `[-38°, +42°]`、水平转颈最大 `±56°`、背后 `85°~125°` 平滑衰减、仅作用于 `neck_01/neck_02/head` 保 0 滑步；脱战/归巢/逃跑/眩晕/死亡自动平滑释放），专服零开销跳过，开关 `fps.ForestWolf.AttackCameraAim=1`；两轮备份与回执位于 `F:/FPSGAMEData/ArtProduction/ForestWolf/CameraAimCombat_20261229/` 与 `F:/FPSGAMEData/ArtProduction/ForestWolf/PersistentHeadAim_20261229/`。

## 3. 可逆收尾清退归档（`ForestWolfAndContactCloseout_20261222`）

- 本轮全部中间审片 GIF/截图（`ArtReviews/Monsters/ForestWolf/`）、Stage 2/3 中间工作目录（`Work/ForestWolf_Stage*`）、19 份废弃/一次性脚本与缓存、旧 `.blend1`/FurCards 备份、未用 Eye/FurCards 贴图、冗余解包 `RawTextures`、一次性动画参考视频 `VideoRefs`、候选比选 FBX 及会话日志，已按同盘可逆原则归入：
  - **D 盘**：`D:/FPS3D/FPSGAME/trash/ForestWolfAndContactCloseout_20261222/`（`87` 文件，`829.98 MiB`）
  - **F 盘**：`F:/FPSGAMEData/trash/ForestWolfAndContactCloseout_20261222/`（`184` 文件，`774.83 MiB`）
  - 合计归档 **271 个文件（`1,604.81 MiB`）**，`0` 跳过、`freed_disk_bytes=0`。
- **逐文件 SHA-256 恢复清单（置于 trash 之外）**：`F:/FPSGAMEData/ArtProduction/ForestWolfAndContactCloseout_20261222/retired.json`；仓库侧摘要见 `Docs/Publication/ForestWolfAndContactCloseout_20261222/retired-summary.json`。
