# 烬角圣鹿 (`AshenHornbearer` / `AAshenHornbearerLord` · LORD) 跨盘源与终版交付索引

本条目遵循 `FPSGAME/WORKFLOW.md §4.1` D/F 双盘存储规范，作为 D 盘工程侧入口登记最终定稿资产、可编辑源、核心生产脚本与可逆清退归档。

## 1. 最终留存正式资产与可编辑源（只保留认可终版）

- **UE 5.8 正式资产包**（`Content/` → `F:/FPSGAMEData/Content/`，由 `Config/DefaultGame.ini` `DirectoriesToAlwaysCook` 覆盖 `/Game/Monsters/AshenHornbearer`）：
  - `/Game/Monsters/AshenHornbearer/` 共 **50 个 `.uasset`**（`114.60 MiB`）：
    - 骨骼网格与物理资产：`SK_AshenHornbearer`（3 档 Non-Nanite 显式 LOD：`94,434 / 55,700 / 32,631` UE verts，`4` 材质槽）、`SK_AshenHornbearer_Skeleton`（74 骨）、`SK_AshenHornbearer_PhysicsAsset`（24 刚体 / 23 限位关节）
    - 材质与贴图：`M_AshenHornbearer_{Body,Ribbon,Chain,Foliage}` + `T_AshenHornbearer_{Body,Ribbon,Chain}_{BC,N,ORM}`（9 张，`NeverStream=False`；背脊橡叶直接共享 AlwaysCook `/Game/Dungeons/HedgeMaze/CanopyRestR2/T_CR2_Oak_{BC,N}`，零新增叶贴图显存）
    - 动画（15 条 60fps `AnimSequence`）：`Idle`、`Walk`、`Run`、`HitReact`、`Stun`、`Knockdown`、`DownLoop`、`GetUp`、`ChargeStart`、`ChargeLoop`（兼普通追击奔跑 `0.80×` 复用）、`ChargeImpact`、`MeleeDoubleStomp`、`BrazierFireCast`、`SpinHindKick`、`Death`（R18 真侧倾倒地）
    - 音效（19 条 48kHz/24-bit `SoundWave`）：`HoofWalk_01..04`、`HoofGallop_01..04`、`AggroRoar_{A,B}`（随机）、`ChargeStart`、`ChargeImpact_Swing`、`MeleeStomp_Swing`、`SpinHindKick_Swing`、`BrazierCast_Shake`、`HitReact`、`Stun`、`Death_{A,B}`（随机）；三项近战/冲撞/旋踢命中直连复用玩家近战命中 `/Game/Audio/WeaponHit20260916/S_MeleeHit_Quick`
    - 共享 AlwaysCook 特效复用：双角活火 `NS_CampfireTorchFire`、冲刺燃烧火带 `AM440IncendiaryFX::SpawnTrailPatchLocal`（`M_M440_MoltenPool` + `NS_MeteorGroundFireR8` + `M_XM108_BillowSmoke` + `S_M440_FireZoneLoop`）、火碗双发火球复用绞骸铁魔 3 层纯体积火焰 Niagara 与 `ATT_FireMagic`
- **F 盘最终可编辑源根目录**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AshenHornbearer/`（77 文件，`226.36 MiB`）
  - `Source/Meshy_AI_Ashen_Hornbearer_20261220_character.glb` — 原始 Meshy GLB（SHA-256: `CDDD507E5D1215B38A004019C65A443DB148FF66B610900E2936D74AC6DBE0EF`）
  - `Master/SK_AshenHornbearer_Master.blend` — Blender 5.1 74 骨厘米主母版（含 R10 全封闭无透孔躯体、96.55% 外法线、6 条重磅红丝带、独立青铜挂牌与 R12 T8 英国栎背脊枝叶）
  - `Textures/T_AshenHornbearer_{Body,Ribbon,Chain}_{BC,N,ORM}.png` — 9 张终版 PBR 贴图源（DirectX `-Y`）
  - `Exports/SK_AshenHornbearer_LOD{0,1,2}.fbx` — 3 档显式 LOD FBX（`121,784 / 62,488 / 30,924` tris）
  - `Animations/A_AshenHornbearer_*.fbx` — 15 条终版 60fps 动作 FBX
  - `Audio/Audition_R1/`（19 条终版 48kHz WAV + `audition_manifest.json`）与 `Audio/RawPool/`（27 条原生音素材 + `raw_pool_manifest.json`）
- **F 盘终版生产回执与求解器数据**：
  - `F:/FPSGAMEData/ArtProduction/AshenHornbearer/R1/`：`step1_mesh_rig_manifest.json`、`step2_animations_manifest.json`、`ue5_import_receipt.json`、`closeout_asset_audit.json`、`cleanup_manifest_20261222.json`
  - `F:/FPSGAMEData/ArtProduction/AshenHornbearer/R5/`：`stag_rig_geom.json`、`deerstags_core_ref.json`、`deerstags_death_ref.json`、`equine_solved_clips.npz`、`equine_solver_audit.json`、`step2_animations_manifest.json`
- **D 盘终版核心脚本与 C++ 运行时**：
  - 核心生产/导入/校验脚本（`Tools/Monsters/AshenHornbearer/`，仅留 8 份）：`step1_rebuild_ashen_hornbearer_blender.py`、`equine_quadruped_solver.py`、`step2_author_ashen_hornbearer_anims_blender.py`、`step3_import_ashen_hornbearer_ue5.py`、`step4b_compose_ashen_audio.py`、`step4c_import_ashen_audio_ue5.py`、`run_build_and_import.ps1`、`audit_closeout_ue5.py`
  - 运行时源码：`Source/FPSGAME/Monsters/AshenHornbearerLord.{h,cpp}`、`AshenHornbearerAttacks.{h,cpp}`、`AshenHornbearerAnimInstance.{h,cpp}`、`MonsterRagdollPhysics.{h,cpp}` 及配套 AI/战斗/燃烧火带接入

## 2. 关键定稿规格摘要

- **绑定与造型（R1–R12）**：四肢分段刚性骨杆蒙皮（长骨中段/蹄壳 `1.000` 刚性，窄关节囊 `±2.0–6.2 cm` 严禁全局拉普拉斯扩散）；躯体全封闭防透（`0` 开边、`96.55%` 外法线）；独立青铜挂牌刚性摆动；6 条头角红丝带（30 骨）重磅礼幡阻尼 Verlet；背脊复用 Codex T8 英国栎枝叶 + 焦木枯枝零贴图增量无缝衔接。
- **战斗循环、AI 与联机（R13–R22 + 2026-12-22 P0 收尾加固）**：
  - 4 套核心攻击：常规贴身主打近战双蹄蹬踏（`CD 2.35s`，触发 `275`/停步 `245`/命中 `315 cm`、`Dot ≥ 0.40` 防背身空挥）与旋身后蹄飞踢（`CD 4.20s`，侧后绕背优先、`0.42s × 440°/s` 完整 180° 转身、命中 `1.50s` 眩晕 + `5.0m` 击退 + 冰墙击碎）；冲刺挑飞（`CD 20.0s`，沿途 M-440 硬表面贴地火带、撞障即停与胶囊预扫防隔墙伤）；摇头双火碗连发火球（`CD 10.0s`，`ATT_FireMagic` 3D 衰减）。
  - 宽体 `62×204` 接入 `IMonsterAIContract` / `MonsterBTNodes` 防卡死零发呆寻路、普通追击直接复用 `ChargeLoop (0.80×)`、方案 C V2 侧倾倒地防鹿角撑地 Chaos 布娃娃。
  - 全链路专服（含专服 PIE `IsDedicatedServerInstance()`）零视觉/动画加载与禁 Mesh Tick 解析 Socket 兜底、`TrailStartServerTime > 0` 乱序复制守卫、`ReplicatedDeathServerTime` 晚进尸体静音定姿。

## 3. 可逆收尾清退归档（`AshenHornbearerCloseout_20261222`）

- 全部中间轮次审图/GIF（`ArtReviews/Monsters/AshenHornbearer/R1..R22`）、废弃 `R20–R22` 奔跑调研中间文件、17 个临时 `Work/AshenHornbearer_*` 目录、17 个一次性诊断/GIF 渲染脚本、旧 `.blend1` 备份、未用音色试听条及 14 组历史构建日志/回执，已按同盘可逆原则归入：
  - **F 盘**：`F:/FPSGAMEData/trash/AshenHornbearerCloseout_20261222/`（`656.99 MiB`）
  - **D 盘**：`D:/FPS3D/FPSGAME/trash/AshenHornbearerCloseout_20261222/`（`622.42 MiB`）
  - 合计归档 **2,550 个文件（`1,279.41 MiB`）**；另有 R11 退役程序化叶贴图 3 张存于 `F:/FPSGAMEData/trash/AshenHornbearer_R11_ProceduralFoliage_20261220/`。
- **逐文件 SHA-256 恢复清单（置于 trash 之外）**：`F:/FPSGAMEData/ArtProduction/AshenHornbearer/R1/cleanup_manifest_20261222.json`。
- *注：同盘移入 `trash/` 为可逆隔离，不计入已释放可用空间；待按常规批次迁入 NAS `Y:/` 后再按规则核销。*
