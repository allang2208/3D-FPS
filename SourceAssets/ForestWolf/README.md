# 森林狼 (`ForestWolf` / `AForestWolfMonster`) 四足犬科模板跨盘源与终版交付索引

本条目遵循 `FPSGAME/WORKFLOW.md §4.1` D/F 双盘存储规范，作为 D 盘工程侧入口登记最终定稿资产、可编辑源、核心生产脚本与可逆清退归档。

## 1. 最终留存正式资产与可编辑源（只保留认可终版）

- **UE 5.8 正式资产包**（`Content/` → `F:/FPSGAMEData/Content/`，由 `Config/DefaultGame.ini` `DirectoriesToAlwaysCook` 覆盖 `/Game/Monsters/ForestWolf`）：
  - `/Game/Monsters/ForestWolf/` 共 **46 个 `.uasset`**（`73.06 MiB`）：
    - 骨骼网格与骨架：`SK_ForestWolf`（3 档 Non-Nanite 显式 LOD：`25,784 / 13,983 / 7,199` UE verts，`2` 纯净材质槽 `Body` + `OralTeeth`，无尾部白片）、`SK_ForestWolf_Skeleton`（Rigify `animals.wolf` / `SKEL_CanineMaster` 完整犬科解剖链）、软体尸体网格与笼体资产（`M14SoftBodyDeath` 连续 XPBD 软体交接）。
    - 材质与贴图：`M_ForestWolf_{Body,OralTeeth}` + `T_ForestWolf_{Body,OralTeeth}_{BC,N,ORM}`（`NeverStream=False`）。
    - 动画（24 条 60fps `AnimSequence`）：基础步态与转向（`Idle`、`IdleAlert`、`Walk`、`WalkTurnLeft/Right`、`Trot`、`Run`〔ApexWolfV8〕、`RunTurnLeft/Right`、`TurnInPlaceLeft/Right`）、交互与受控（`Howl`、`HitFront/Left/Right`、`StunLoop`）、艾尔登法环风格三招主近战（`ER_DoubleSnapBite`、`ER_RearSlamStrike`、`ER_DashCarveBite`）、穿身弧线飞扑（`AttackPounce`）、方案 X 节奏重力倒地起手（`Death`），并按用户要求保留原近战剪辑（`AttackBite`、`AttackClaw`、`AttackRunBite`）作兼容/回滚资产。
- **F 盘最终可编辑源根目录**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/`（41 文件，`206.24 MiB`）
  - `Source/Meshy_ForestWolf_Raw.glb` — 原始 Meshy GLB（SHA-256: `F9CDB7686CD2F6BC60A17D9769C540DBF70E0E59BAFFAE472F7B9ABA6306CAA0`）
  - `References/` — 四视角母版参考图（`01_front_oblique.png` ~ `04_front_straight.png`、`manifest.json`、`prompts.md`）
  - `Master/SK_ForestWolf_Master.blend` — Blender 5.1 终版主母版（含重建口腔/牙齿/舌体、无弧弯刚性平面骨链、2 材质槽洁净尾部与 Rigify 骨架）
  - `Textures/T_ForestWolf_{Body,OralTeeth}_{BC,N,ORM}.png` — 6 张终版 PBR 贴图源
  - `Exports/SK_ForestWolf_LOD{0,1,2}.fbx` — 3 档显式 LOD FBX
  - `Animations/A_ForestWolf_*.fbx` — 24 条终版 60fps 动作 FBX
- **F 盘终版生产回执与求解器数据**：`F:/FPSGAMEData/ArtProduction/ForestWolf/`（30 文件，`5.15 MiB`）
  - `Stage2_Master/`：`step2_master_manifest.json`、`step2b_clean_tail_report.json`、`wolf_landmarks_cm.json`
  - `Stage3_Anims/`：`canine_solved_batch{1,2}.npz`、各终版审计 JSON、`wolf_rig_geom.json` 及终版运行/死亡脚本所依赖的 `AvpDeathRefs/AVP_Fox_*.fbx`、`AvpRunRefs/AVP_Fox_Run*.fbx`
  - `Stage4_UE5/`：`ue5_import_receipt.json`、`stage4d_polish_receipt.json`、`stage4g_er_combat_kit_receipt.json`、`SoftCorpse/`（XPBD 笼体/表面/蒙皮嵌入数据）
- **D 盘终版核心脚本与 C++ 运行时**：
  - 核心生产/导入脚本（`Tools/Monsters/ForestWolf/`，精简保留 19 份终版脚本）：`canine_quadruped_solver.py`、`canine_batch2_solver.py`、`canine_eldenring_attacks.py`、`step1d_reconstruct_aaa_wolf_mouth.py`、`step2_furcards_rigify_and_lods.py`、`step2b_clean_tail_furcards_and_lods.py`、`step3b_bake_forest_wolf_batch{1,2}_blender.py`、`step3f_bake_rhythmic_fox_death_blender.py`、`step3j_bake_apex_wolf_run_v7.py`、`step3j_solve_front_ik_helper.py`、`step3k_bake_pounce_v2_blender.py`、`step3o_bake_er_combat_kit_blender.py`、`step4_import_forest_wolf_ue5.py`、`step4b_author_forest_wolf_soft_corpse.py`、`step4b_author_soft_cage.py`、`step4d_update_clean_tail_and_pounce_ue5.py`、`step4f_import_er_combat_kit_ue5.py`、`run_build_and_import.ps1`
  - 运行时源码：`Source/FPSGAME/Monsters/ForestWolfMonster.{h,cpp}`、`WolfMonster.cpp`、`MonsterCoreStats.cpp`、`MonsterPreloadRegistry.cpp`、`DevelopmentSpawnComponent.cpp`（F6 刷怪接入）

## 2. 关键定稿规格摘要

- **模型与动作标准**：严格平面关节弯折（零弧形橡胶腿）、口腔重建可张颌、2 槽洁净材质、待机/受击/眩晕足底零漂移、非匀速爆发节奏、Scheme X 重力倒地衔接 `M14SoftBodyDeath` 连续软体尸体。
- **战斗与联机收尾**：+25% 第一人称可读近战间距（`255 / 280 cm`）、艾尔登法环三招近战（`ActiveMeleeVariant` 绑定 `ReplicatedUsing=OnRep_ActiveMeleeVariant`）、经 `FPawnPassthroughLease` 穿人越后落地且禁穿硬表面的高弧飞扑、防卡死寻路、`MonsterCoreStats` 独立词条（优先于父类 `AWolfMonster` 匹配）、`AWolfMonster::Mouth()` 适配 Rigify `head` 骨与专服解析兜底、主客时钟对齐与 `NetworkStateStarted > 0` 晚进守卫、URO 与专服纯视觉预载拆离。

## 3. 可逆收尾清退归档（`ForestWolfAndContactCloseout_20261222`）

- 本轮全部中间审片 GIF/截图（`ArtReviews/Monsters/ForestWolf/`）、Stage 2/3 中间工作目录（`Work/ForestWolf_Stage*`）、19 份废弃/一次性脚本与缓存、旧 `.blend1`/FurCards 备份、未用 Eye/FurCards 贴图、冗余解包 `RawTextures`、一次性动画参考视频 `VideoRefs`、候选比选 FBX 及会话日志，已按同盘可逆原则归入：
  - **D 盘**：`D:/FPS3D/FPSGAME/trash/ForestWolfAndContactCloseout_20261222/`（`87` 文件，`829.98 MiB`）
  - **F 盘**：`F:/FPSGAMEData/trash/ForestWolfAndContactCloseout_20261222/`（`184` 文件，`774.83 MiB`）
  - 合计归档 **271 个文件（`1,604.81 MiB`）**，`0` 跳过、`freed_disk_bytes=0`。
- **逐文件 SHA-256 恢复清单（置于 trash 之外）**：`F:/FPSGAMEData/ArtProduction/ForestWolfAndContactCloseout_20261222/retired.json`；仓库侧摘要见 `Docs/Publication/ForestWolfAndContactCloseout_20261222/retired-summary.json`。
