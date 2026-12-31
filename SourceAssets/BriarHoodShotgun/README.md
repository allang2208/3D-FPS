# BriarHoodShotgun（枯枝兜帽·霰弹枪）制作源与交付索引

本条目遵循 [制作目录与功能索引](../../Docs/Production/README.md) 与 [工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)。

## 1. 功能定位
- 独立远程领主变体怪 **`ABriarHoodShotgunMonster`**（「枯枝兜帽（霰弹枪）」），完整保留原版近战怪 `ABriarHoodMonster`（`/Game/Monsters/BriarHood/`）与玩家 725 武器（`/Game/Weapons/OverUnder725/`）不动。
- 复用原版 `SK_BriarHood` 本体与材质、`SK_725_Manny` 纯枪体/4 枚 12G 弹壳与材质、725 60Hz 动作轨迹及原包枪声/折管装弹/近战音效，实现 **0 MB 新增贴图与音频显存**。

## 2. D/F 盘落盘映射
- **UE 正式资产（D 盘）**：`/Game/Monsters/BriarHoodShotgun/`（共 17 个现役 `.uasset`）
  - `SK_BriarHoodShotgun`（90 骨、83,448 顶、162,967 面、8 复用材质槽、3 级 Non-Nanite LOD + 持久化 `DA_BriarHoodShotgun_LOD`〔`1.0 / 0.35 / 0.14` 屏占比，`100% / 53% / 26%` 面数〕）
  - `DA_BriarHoodShotgun_LOD`、`SK_BriarHoodShotgun_Skeleton`、`SK_BriarHoodShotgun_PhysicsAsset`（18 人形物理体 + 独立 `WPN_root` 脱手物理体）
  - `Animations/A_BriarHoodShotgun_{Idle,Walk,Run,AimIdle,FireSingle,FireDouble,ReloadEmpty,MeleeBash,Hit,Stun,Knockdown,GetUp,Death}`（13 条 60Hz 根锁动画；R2 重构 3P 专属无穿模双手横推 `MeleeBash`；R3.4 改为复用原版园艺剪 `Walk/Run` 步态 + 骨盆航向扭转 `±58°` + 上半身独立 `AimIdle/ReloadEmpty` 覆盖，原 3 条过渡期螃蟹步资产已退役移至 F 盘 `trash/Closeout_20261231/`）
- **C++ 运行时与注册（D 盘）**：
  - `Source/FPSGAME/Monsters/BriarHoodShotgun{Timing.h,Monster.h,Monster.cpp,Attacks.cpp,Presentation.cpp,Physics.cpp}` + `Source/FPSGAME/Monsters/MonsterBTNodes.cpp`（接入 `NavigateCombat` 寻掩体/探头/换弹掩护/无掩体螃蟹步走位）、`UMonsterIdleBreathingMeshComponent`（中弹骨骼受击抽动 + 冻尸代理）、`HasMonsterCloseSight`、6 米精确解析击退
  - **R3（2026-12-29）地牢接入、掉落与 725 12 弹丸重做**：
    - 接入树篱迷宫 **T7 断翼鸦庭（`HM_Theme_BrokenWingCourt`，南侧鸦像底座 + 北侧断翼残石）** 双领主同刷：`1× ABriarHoodMonster`（枯枝兜帽·园艺剪）+ `1× ABriarHoodShotgunMonster`（枯枝兜帽·霰弹枪）（`HedgeMazeProgressionSubsystem.cpp`、`MonsterPreloadRegistry.cpp`）。
    - 击杀掉落（`MonsterTraits.cpp`）：必掉 1 卷 725 系图纸 — `50%` `craft_plan_assemble_725`（725双管散弹枪制作图纸） / `25%` `mod_plan_ue_725_stock_725_xuanyu`（725竞赛战术后托特殊改造设计图） / `25%` `mod_plan_ue_725_reload_device_725_fast_load`（725双联快速装填特殊改造设计图；核验已为 `EGunsmithModificationTier::Special` 且图册/改造台/校验 0 违规全通）。
    - 725 12 颗弹丸算法与最新胶囊弹丸特效：单发 12 颗（4 内核 + 8 外环分层抖动散布，半角 `4.2°`）/ 双管齐发 2×12 = 24 颗（上/下双管分膛 + 次发 `+1.1°` 上跳，半角 `4.6° / 5.7°`），越近伤害越高（`<=3.5m` `1.25×` → `6.5m` `1.00×` → `13m` `0.55×` → `22m` `0.20×`，取消旧 `1.35×/1.85×` 低封顶，单发贴脸最高 `~251` 原始伤害、双管贴脸 `~366` 原始伤害）；修复 `WeaponFX` 旧 `bMountedTracers=true` 8 槽炮台截断，改为 `SetWorldGunSuppressed(false) + SetWorldGunType("ue_725") + InitializeWorldTracers(false) + PrewarmShotFX()` 复用最新 B16 `ue_725` 胶囊弹丸曳光（全 12/24 颗不跳帧、与服务端弹道 1:1 同步）、725 双管 Niagara 枪口焰/烟及 `OnRoundImpact` 命中溅射（专服零开销）。
  - 接入：`Dungeons/HedgeMazeProgressionSubsystem.cpp`、`Movement/EntityBodyContact.cpp`、`Development/DevelopmentSpawnComponent.cpp`（F6 `BriarHoodShotgun`）、`Monsters/MonsterPreloadRegistry.cpp`、`Monsters/MonsterCoreStats.cpp`、`Monsters/MonsterTraits.cpp`、`Monsters/MonsterToughnessProfiles.cpp`、`Content/ColdSteelData/monster-toughness.json`、`Config/DefaultGame.ini`
- **制作脚本（D 盘）**：
  - `Tools/Monsters/BriarHoodShotgun/build_shotgun_rig_and_anims.py`（Blender 5.1 融合与 13 动作 2-Bone IK / 五指重定向导出 + QA 渲染）
  - `Tools/Monsters/BriarHoodShotgun/import_game.py`（V4.2 `ue_python_queue.require_ue_ticket` 后台无头导入）
- **可编辑制作源与回执（F 盘）**：
  - Master Blender：`F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BriarHoodShotgun\R1\Master\BriarHoodShotgun_R1.blend`
  - Export FBX：`F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BriarHoodShotgun\R1\Export\`
  - 正式回执：`F:\FPSGAMEData\ArtProduction\BriarHoodShotgun\20261229-R1\`（`authoring.json`、`import.json`、`lod_audit.json`；阶段 QA 截图与旧日志已收尾移入 F 盘 `trash/Closeout_20261231/`）
