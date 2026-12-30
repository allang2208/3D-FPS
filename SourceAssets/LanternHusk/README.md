# LanternHusk（提灯畸偶）制作源、动作母带与跨盘索引（`V3.7b 残破锯齿裆部兜布 + 法袍 SKILL 零穿模 Plan A Chaos Cloth`）

- **所属区域**：树篱迷宫异位面（`HedgeMaze` · 普通级 Lv5 中距魔导/双武构装体）

## 音效接入 R1

[现役清单及恢复](../../Docs/Publication/HedgeCombatFinal20261230/README.md) · 正式导入直接读取定稿母带。试听路径只记录制作时的选择。

2026-12-29。树篱迷宫 V16 普通级提灯畸偶 Lv8。按用户选定的混搭保留候选原始增益、起音及循环接缝。专属母带为 48 kHz、24 bit 单声道，独立包在 `/Game/Monsters/LanternHusk/Audio/R1`。另有 12 条直接引用持烛魔偶定稿，恢复时两个目录均须保留。

| 来源 | 声部 | 资产名 |
|---|---|---|
| B 灯中残息 | 7.2 秒待机循环、警觉 | `SW_LH_Idle`、`SW_LH_Alert` |
| A 冷铁巡灯 | 顶环摆动、两种受击 | `SW_LH_Rattle`、`SW_LH_Hurt1/2` |
| D 锈链绞刃 | 左手战斧重劈 | `SW_LH_Axe` |
| C 碎晶灯罩 | 右手修剪钩、蓄力发射、倒地、灯笼碰撞 | `SW_LH_Hook`、`SW_LH_Cast`、`SW_LH_Death`、`SW_LH_Cage` |
| 持烛魔偶 R1 | 4 步行、4 追击、轻重命中、飞行与炸裂 | `/Game/Monsters/CandleHusk/Audio/R1/SW_CH_{Step1..4,Run1..4,Touch,HeavyTouch,OrbFlight,OrbBreak}` |

### 时序与联机

- [播放逻辑](../../Source/FPSGAME/Monsters/CandleHuskAudio.cpp) 按实际怪物类型选择 22 条声音。脚步读取各自的移动动画相位与落地状态。提灯畸偶步行帧为 9、44，追击为 17、36、51、66，提环重摆为步行第 26 帧和追击第 22 帧。帧号按 60 fps 零基。
- [攻击与受伤](../../Source/FPSGAME/Monsters/LanternHuskMonster.cpp) 沿用 ActionCue 序号、服务器起时和动画进度。左斧 0.55 秒、右钩 0.375 秒的破风与接触层独立。权威伤害命中后每次挥击最多播一次，格挡打断或挥空不叠接触。警觉、受击、接触和炸裂走服务端短时表现多播，超过 0.32 秒的旧事件丢弃。新进入相关范围的尸体不重放死亡。
- [共用弹体](../../Source/FPSGAME/Monsters/LanternHuskArcaneOrb.cpp) 沿用各自的离手时间，提灯畸偶 0.74 秒、持烛魔偶 0.78 秒。飞行循环按发射时间取余，碰撞或销毁停止。两者都使用共用爆裂音，取消旧冰锥叠音。灯笼碰地在每端跟随布娃娃头部碰撞，持烛魔偶仍以掉落烛台为准。物理接触时间可因本地模拟略有不同。

### 制作与恢复

[专属母带](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/LanternHusk/Audio/AudioR1_20261229/FinalMasters/) · [声部、来源及哈希](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/LanternHusk/Audio/AudioR1_20261229/provenance.json) · [正式包](F:/FPSGAMEData/Content/Monsters/LanternHusk/Audio/R1/) · [导入回执](F:/FPSGAMEData/ArtProduction/LanternHusk/AudioR1_20261229/import_receipt.json) · [共用资产的制作入口](../CandleHusk/README.md#音效接入-r1)。

优先从已保存包和母带恢复。若需要从 R1 候选取回混搭，用 [选样脚本](../../Tools/Monsters/LanternHusk/select_audio_r1.py) 的 `--data-root F:/FPSGAMEData` 重建本批母带和清单。仅在十份专属包均不存在时，通过项目 `Tools/Build/Invoke-UEPython.ps1` 和 `-nullrhi` 提交 [导入脚本](../../Tools/Monsters/LanternHusk/import_audio_r1.py)，不覆盖已有包。NAS 待备份。未进行游戏或多人试听。

## 音效候选 R1

2026-12-29，A 冷铁巡灯、B 灯中残息、C 碎晶灯罩、D 锈链绞刃。每组 24 秒，另有一条每组 8 秒的 快速对照（历史）。分项试听页（历史） 可按动作轮听、单听分轨和记录混搭选择。本批仅供选样，未生成正式母带或 UE 资产，未做游戏试听，NAS 待备份。

- 40 条单声道候选 WAV（历史） · [48 kHz / 24 bit 分项指标](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/LanternHusk/Audio/Audition_R1_20261229/manifest.json) · [源文件、权利记录、切片与时间](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/LanternHusk/Audio/Audition_R1_20261229/provenance.json)。Colab 未连接，采用本地拟音分层。每组包含待机、顶环摆动、警觉、左斧、右钩、蓄力发射、受击两条、倒地和灯笼触地。
- 四组共用[持烛魔偶 R1 定稿](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CandleHusk/Audio/AudioR1_20261229/FinalMasters/) 中的 4 条步行、4 条追击、2 条轻重接触、法球飞行与炸裂。直接引用原文件，未改写。独立挥动声按 60 fps 动画编排，左斧 0.55 秒，右钩 0.375 秒，法球 0.74 秒离手。试听示例另叠左斧 0.617 秒、右钩 0.412 秒命中，法球飞行 0.68 秒，倒地后 1.735 秒灯笼碰地。接入时应由实际命中和物理接触驱动。
- [R1 配方](../../Tools/Monsters/LanternHusk/compose_lanternhusk_r1.py) · [试听页模板](../../Tools/Monsters/LanternHusk/lanternhusk_audition.html) · [共用录音处理函数](../../Tools/Monsters/CandleHusk/compose_candlehusk_r1.py)。保留上述依赖和来源清单内录音。需要重建时，从工程根运行 `python -B Tools/Monsters/LanternHusk/compose_lanternhusk_r1.py --data-root F:/FPSGAMEData`，将重写本批同名候选及试听页。

## 模型与动作

- **V3.0–V3.7b 模型与布料升级（2026-12-14 ～ 2026-12-15）**：
  - **流形身体关节无缝重建 + SKILL 上臀隐蔽内收**：删除旧 Meshy 巫婆袍全部碎网、悬浮 `Mesh_GauntForearms` 与双踝 `482` 截断盖面，一体焊接全身流形网格（`Mesh_Body` `31,939v / 31,984f`、`open_boundary_edges=52`、`non_manifold=0`），按 `moving-npc-skirt-cloth-and-hem-envelope.md §1.1` 对裙内常年遮挡的上臀/上股（`Z∈[56,94] cm`、`719` 顶）做 `-1.1 cm` 柔和内收并 100% 保持膝/小腿/脚轮廓，配套去旧内衣黑带 `T_LanternHusk_BodySkinV3_BC`。
  - **V3.7b 5 舌不规则残破兜布 + 防跨出垂坠哥特破袍**：移除腰侧刚性破布片与平底规整裆布，重雕前后双面不规则残破兜布（`34×22` 网格、5 条长短错落锯齿布舌 `Z=96.2→54.5 cm`、波浪撕边、3D 垂褶与灰白磨边 `TatterMask`）；裙摆保留前开衩边 `≥58%` 大腿跟随防跨出、腿前外侧 `94% thigh` 覆盖膝盖、下摆按 SKILL §1.1 采用 `64% thigh + 18% calf + 18% pelvis`，`RobeSimulationProxy`（`1,152` 粒子、`outNrm=1152/1152`）按高度差 `t_z` 对齐渲染网格并通过首帧安全净空硬门禁（`min_free_eff_margin=+0.423 cm >= +0.20 cm`）。
  - **V3.7b Plan A 零穿模布料（`LanternHusk_SkirtDrapeV3_1`）+ 禁 URO 护栏 + 3 级 LOD**：`LanternHuskClothAuthoring.cpp` 采用 `ArchmageRobe20261208` 同源 13 胶囊双偏置前后大腿（`T0=0.20`、`+2.4/-2.2 cm`）+ 跨膝桥接 + 双小腿/足碰撞，启用真实内向盾 `BackstopRadius=9.0 cm`、`MaxDist=22 cm`、`AnimDrive=0.12 / 0.22`、`Bending=0.065 / Buckling=0.032`、`SubdivisionCount=4 / IterationCount=8`、`CollisionThickness=1.05 cm`（`detached_dynamic_fallback=0`、`max_abs_bary=0.9934`、`outside=34`、`over_2=0`、`invalid=0`、`max_offset_cm=1.23 cm`）；`LanternHuskMonster.cpp` 布料激活期自动关闭 `bEnableUpdateRateOptimizations` 并切 `AlwaysTickPoseAndRefreshBones` 且关闭 `bVisibleInRayTracing`；3 级 Non-Nanite LOD 活体 `[117463, 72852, 22985]` / `CorpseFollow` `[117464, 43978, 26175]`，8 姿态全攻击真 60Hz D3D12 压力验收（`cloths=1 dynPts=1056 MaxBounds=75.5×65.3×102.2 cm Spikes=0`）8/8 格零穿模零跨出零尖刺。
  - **V3.4 贴图与 Substrate SM6 材质**：2K `T_LanternHusk_GothicWoolV3_{BC,N,ORM}` + 无缝周期有机手织 `512×512` `T_LanternHusk_WoolMicroWeave_N` + 1K `T_LanternHusk_RobeLeatherV3_{BC,N,ORM}` + `T_LanternHusk_BodySkinV3_BC`，升级 `M_LanternHusk_RobePBR`（`TatterMask` 顶点色折痕 AO + 破边磨损 + 零接缝细节法线）及 `MI_LanternHusk_{RobeSkirtV3,RobeUpperV3,RobeLeatherV3}`（`DetailTiling=9.0 / DetailNormalStrength=0.58 / Specular=0.14`）。
  - **D 盘 V3 脚本**：`D:/FPS3D/FPSGAME/Tools/Monsters/LanternHusk/V3_ScratchRobe/step{1..4}_*.py`
  - **F 盘 V3 源件/回执/审片**：
    - `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/LanternHusk/V3_ScratchRobe/`（`LanternHusk_Master_V3.blend`、`SK_LanternHusk_{ClothBuildSource,,CorpseFollow}.fbx`、`lantern_husk_v3_cloth_profile.json`、`Textures/`）
    - `F:/FPSGAMEData/ArtProduction/LanternHusk/V3_ScratchRobe/ue5_import_receipt_v3.json`
    - `F:/FPSGAMEData/ArtReviews/LanternHusk/V3_ScratchRobe/Sheet_LanternHusk_V3_BlenderQA.png`
    - `F:/FPSGAMEData/ArtReviews/LanternHusk/V3_ScratchRobe/Sheet_LanternHusk_V3_UE5_D3D12.png`
- **保留的既有特征与底座**：
  - `FleshHand` 真实 22 骨苍绿断手（`SourceAssets/FleshHand20260926/LocalRig/SK_FleshHand_Green_LocalRigV1.fbx`）
  - 碳钢战斧原厂模型与 4K PBR（`SourceAssets/OneHandAxe20261101/TacticalHatchet_Editable.blend` `SM_TacticalHatchet`）
- **模型、物理受击盒与 8 条 60fps 动作状态机**：
  - `SK_LanternHusk`（`212.04 cm`、94 骨含 `lantern_cage / lantern_hand / lantern_finial / weapon_l / weapon_r`、3 级 Non-Nanite LOD、12 槽 Substrate SM6 零报错、`PA_LanternHusk` 16 体受击盒含 `16.5×26 cm` 提灯笼爆头盒）。
  - 8 条用户选定 Colab `hymotion_lite` → Blender 5.1 60fps 精修动画（分析式 T-Pose 校准、线性 XY 去趋势、0 cm 实模接地、左斧偏航目标对齐与非线爆发曲线、统一驼背张臂 `Idle[0]` 起止锚点、提灯顶环二阶弹簧惯性）：
    1. `A_LanternHusk_Idle`（`01_idle v03`，`3.60s` 循环，双臂自然左右张开 + 驼背备战姿）
    2. `A_LanternHusk_Walk`（`02_walk v04`，`1.25s` 循环，直行 `-Y` 巡逻慢走）
    3. `A_LanternHusk_Chase`（`03_chase v01`，`1.133s` 循环，2 完整步幅 `~344 cm/s` 追击快步）
    4. `A_LanternHusk_AttackLeftAxe`（**V3.1 全身协调 + 真 `+X` 斧刃顺向单趟重建 `step7d`**：改用原始 Colab `04_atk1_left_axe/Candidates/lh_atk1_left_axe_v01.npz` 单趟重建 `1.55s @ 60fps`，彻底根治旧版腰部 `-197°` 过扭、`-68°` 侧屈折腰、断颈歪头、双臂穿插及旧 `+Y` 误轴锁死旋前导致的斧背朝前反向劈砍；实测 `blade·vel` 由 `-0.75` 提升至 **`+0.884`（峰值 `+0.928`）** 刃口正对劈斩，`pelYaw=[-33.7°..+24.5°]`、`chestYaw=[-55.8°..+41.7°]`、`spineTwist=[-22.2°..+18.6°]`、`headRoll<=2.2°`、`planted_max_err=0.08 cm`、`both_airborne=0`、`max_lat_step=1.53°/f`、`max_wrist_bend=25.4°`；UE 5.8 D3D12 + 真 60Hz Chaos Cloth 实测 `MaxBounds=[64.6, 61.4, 98.8] cm` 零穿模零尖刺）
    5. `A_LanternHusk_AttackRightHook`（`05_atk2_right_hook v04`，`1.25s`，右钩胸高横向劈砍 + 中幅身体带出）
    6. `A_LanternHusk_AttackArcaneOrb`（`06_atk3_arcane_orb v04`，`1.50s`，张臂后仰蓄能 → `0.74s` 前顶头发射冷蓝能量球）
    7. `A_LanternHusk_Hit`（`07_hit v02`，`0.95s` 受击后仰踉跄）
    8. `A_LanternHusk_Death`（`08_death v02`，`2.10s` 屈膝坍塌 `0.00 cm` 贴地静止）
- **C++ 运行时接入**：
  - `Source/FPSGAME/Monsters/LanternHuskMonster.{h,cpp}` + `Source/FPSGAME/Monsters/LanternHuskClothAuthoring.cpp`（`ALanternHuskMonster` 实现 `IMonsterAIContract` + `UMonsterCharacterMovementComponent` + `UMonsterCombatComponent` + `UFatZombieAnimInstance` + 巫婆同源双层 Chaos Cloth 构建与运行时防尖刺守卫 + **矿工标准 V4 18 体/17 关节单向解剖限位 `PA_LanternHusk` + 方案 C V2 衰减式 SLERP 写实死亡布娃娃**〔含 `ReplicatedDeathPushDir` + 1 字节 `ReplicatedDeathHitZone`（`lantern*->Head`）、`UHumanoidRagdollBudget` 预算、`0.38` 死亡动画先导+防空坠/靠墙提前交接、落稳 `0.00 ms` 冻结、专用服零物理开销；`MineMonsterDeathAudit -HuskOnly` 厚/薄地 `4/4 PASS`，`LanternHusk` `spineBend=46.7° / stretch=0.07cm / freezeJump=0.01cm / postFreezeTick=0`〕，V6 Normal Lv5 数值 `HP 280 / Def 28 / Mdef 36 / CritRes 16 / PhysAtk 20 / MagicAtk 22 / BaseExp 240`；三套攻击 + 蓄能晶簇增亮；专用服零 VFX/光照/布料/骨架 Tick）
  - `Source/FPSGAME/Monsters/LanternHuskArcaneOrb.{h,cpp}`（`ALanternHuskArcaneOrb` + `ULanternHuskArcaneDamage : UWitchMagicDamage` 冷蓝魔导能量球，命中造成魔法伤害并附加 **`5.0s` 减速 `-40%`**）
  - 已注册至 `MonsterCoreStats.cpp`、`MonsterTraits.cpp`（`构造、类人`）、`MonsterToughnessProfiles.cpp`、`Content/ColdSteelData/monster-toughness.json`、`MonsterPreloadRegistry.cpp`、`DevelopmentSpawnComponent.cpp`（F6 生成列表「提灯畸偶」）、`Config/DefaultGame.ini`（`/Game/Monsters/LanternHusk`）与桌面 Excel 总表。

## 文件位置

- **D 盘制作脚本**：`D:/FPS3D/FPSGAME/Tools/Monsters/LanternHusk/`
  - `step2_synth_pbr_textures.py` · `step3_build_lantern_husk_v2_blender.py` · `step3b_fix_lower_robe_skin_and_shins.py` · `step3c_rebuild_cloth_ready_lantern_husk.py`
  - `step4_import_lantern_husk_v2_ue5.py` · `step5_verify_lantern_husk_v2_d3d12.py` · `step5b_preview_hunched_idle_pose.py`
  - `step6_run_colab_motions.py` · `step7_retarget_polish_lantern_husk_anims.py` · `step7b_polish_left_axe_legs.py` · `step7c_fix_left_axe_wrist_twist.py` · `step7d_rebuild_left_axe_coordinated.py`（V3 单趟全身协调左斧重建）· `step8_import_lantern_husk_anims_and_mesh_ue5.py` · `step8b_import_cloth_mesh_and_build_drape_ue5.py` · `step8c_reimport_left_axe_anim_ue5.py` · `step9_author_physics_and_verify_ue5.py` · `step9b_verify_lantern_husk_cloth_d3d12.py` · `step10_sync_hedgemaze_excel.py`
- **F 盘可编辑源件与动作母带**：
  - 模型源：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/LanternHusk/V1_WitchRobeBase/`（`LanternHusk_Master_V2.blend`、`SK_LanternHusk.fbx`、`SM_LanternHusk_PruningHook.fbx`、`Textures/` 30 张 PNG）
  - 动作候选与 60fps 母带：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/LanternHusk/ColabMotion_20261214/`（8 组 Colab 候选 + `Masters/A_LanternHusk_*.fbx` 8 份 60fps 母带 + `lantern_husk_anims_60fps_audit.json`）
- **F 盘发布与验收回执**：
  - `F:/FPSGAMEData/ArtProduction/LanternHusk/ColabMotion_20261214/ue5_anims_import_receipt.json`
  - `F:/FPSGAMEData/ArtProduction/LanternHusk/ColabMotion_20261214/ue5_cpp_and_physics_verify.json`
  - `F:/FPSGAMEData/ArtProduction/LanternHusk/ColabMotion_20261214/ue5_cloth_drape_receipt.json`
  - `F:/FPSGAMEData/ArtProduction/LanternHusk/ColabMotion_20261214/ue5_cloth_d3d12_qa.json`
  - `F:/FPSGAMEData/ArtProduction/LanternHusk/ColabMotion_20261214/left_axe_v3_coordinated_audit.json`
  - `F:/FPSGAMEData/ArtProduction/LanternHusk/ColabMotion_20261214/ue5_left_axe_legfix_receipt.json`
  - `F:/FPSGAMEData/ArtProduction/CandleHusk/DeathRagdoll_20261215/ue5_death_ragdoll_import_receipt.json`
- **F 盘审片目录**：
  - 左斧 V3 全身协调重建 12 格板 + 实时预览 GIF + UE5 D3D12 8 格板：`F:/FPSGAMEData/ArtReviews/LanternHusk/ColabMotion_20261214/{Sheet_LanternHusk_AttackLeftAxe_V3_Coordinated_BlenderQA.png,PREVIEW_LanternHusk_AttackLeftAxe_V3.gif,Sheet_LanternHusk_AttackLeftAxe_V3_Coordinated_UE5_D3D12.png}`（旧母带备份于 `Masters/_Before_V3Coordinated/A_LanternHusk_AttackLeftAxe.fbx`）
  - 方案 C V2 死亡布娃娃 UE5 D3D12 4 场景对比板：`F:/FPSGAMEData/ArtReviews/CandleHusk/DeathRagdoll_20261215/Sheet_Husk_DeathRagdoll_SchemeCV2_UE5_D3D12.png`
  - 左斧历史审片（手腕解缠 / V2 接地）：`F:/FPSGAMEData/ArtReviews/LanternHusk/ColabMotion_20261214/Sheet_LanternHusk_LeftAxe_WristFix_BlenderQA.png` & `Sheet_LanternHusk_AttackLeftAxe_LegFix_BlenderQA.png`
  - 模型实光验收：`F:/FPSGAMEData/ArtReviews/LanternHusk/V1_WitchRobeBase/Sheet_LanternHusk_V2_UE5_D3D12_QA.png`
  - 实时 Chaos Cloth 8 格 D3D12 物理验收：`F:/FPSGAMEData/ArtReviews/LanternHusk/V1_WitchRobeBase/Sheet_LanternHusk_ClothPhysics_UE5_D3D12_QA.png`
  - 动作实模 48 帧验收：`F:/FPSGAMEData/ArtReviews/LanternHusk/ColabMotion_20261214/Sheet_LanternHusk_60fps_PartA_LocoAndAxe.png` & `Sheet_LanternHusk_60fps_PartB_HookOrbHitDeath.png`
  - 新版驼背待机锚定姿：`F:/FPSGAMEData/ArtReviews/LanternHusk/ColabMotion_20261214/Sheet_LanternHusk_HunchedReadyIdle_Preview.png`
- **UE 5.8 正式资产**：`/Game/Monsters/LanternHusk/`（`SK_LanternHusk`、`CorpseFollow/SK_LanternHusk_CorpseFollow`、`SK_LanternHusk_Skeleton`、`PA_LanternHusk`、`Props/SM_LanternHusk_PruningHook`、`Animations/A_LanternHusk_{Idle,Walk,Chase,AttackLeftAxe,AttackRightHook,AttackArcaneOrb,Hit,Death}`、`Materials/*`（16 包）、`Textures/*`（30 张））
