# MineFamilyExpansionCloseout20261206 收尾发布说明（2026-12-06）

## 1. 发布范围（仅源码、可复现 Python 制作/导入脚本、技能与发布文档，零二进制资产）

- **爆破专家（`ADemolisherMinerZombie` + `ADemolisherBombProjectile`）与冷钢爆炸预警升级（`UExplosiveWarningSubsystem`）**：
  - `Source/FPSGAME/Monsters/DemolisherMinerZombie.{h,cpp}`、`DemolisherBombProjectile.{h,cpp}`、`ExplosiveWarningSubsystem.{h,cpp}`：Lv6 精英爆破矿工（复用矿工素体与安全帽被动、投掷物理弹跳炸药 + 近身强击退推搡 + 濒死自爆预警环），升级冷钢爆炸方向/距离/危险脉动预警 UI 与红光强化特效。
- **矿井搬运工（`ASupportBeamBrute`，Lv6 精英双阶段）**：
  - `Source/FPSGAME/Monsters/SupportBeamBrute.{h,cpp}`、`SupportBeamBrutePhysics.cpp`：218 cm 双阶段支护梁重装精英（HP `1800`、正面持梁 `50%` 物理减伤 `840` 耐久、双触发断梁过渡入二阶段狂暴）；V11.3 修复高位撞击木屑悬空（改 `LineTraceSingleByObjectType(ECC_WorldStatic)` + `ImpactNormal.Z >= 0.55` + `KnownFloorWorldZ` 钳制）、持梁推击/横扫攻速 `+50%`（`ArmedAttackPlayRate=1.50`）与命中/音效窗口 1:1 匹配、推击与冲刺起手统一复用 `BeamSweepSound` 并移出无用 `S_SupportBeam_Thrust` 预加载；V12 方案 A-V3 零浮空空手冲刺（`0/61` 浮空帧、`MAX_AIR=0.55 cm`）与 `OnRep_ChargeState` 统一 `1.0×` 倍率、`OnRep_ArmedAttackSerial` 战斗时钟还原。
- **矿工（短锤）（`AHammerMinerZombie`）、旧矿工更名「矿工（十字镐）」与工头召唤改配（`2 十字镐 + 2 短锤 + 1 提灯`）**：
  - `Source/FPSGAME/Monsters/HammerMinerZombie.{h,cpp}`：Lv4 普通贴身侧翼包抄矿工（HP `180`、轻锤 `14`/第 3 击重锤 `19`、Def `33`/Mdef `5`/CritRes `19`/Weight `5.38`/EXP `255`、移速 `255` 脱帽狂躁 `+10%`、射程 `237+22 cm`、`ArcStrength=0.42`、挥锤前摇 `28/36 cm` 扫掠短垫步、V2 真 A-Pose 1-DOF 肘铰链零扭转 3 套 60fps 动作）；修复晚进 `BeginPlay` 掉帽移速竞态、`OnRep_SwingCue` 音效重播与时钟归零、重击打断 `AttackDamage` 残留及专用服冗余加载。
  - `Source/FPSGAME/Monsters/ForemanZombie.{h,cpp}`：地下小队召唤调整为 **`1 提灯（中路 0°）+ 2 十字镐（内翼 ±46°）+ 2 短锤（外翼 ±92°）`**，并在 `GatherAssetPaths` 纳入 `AHammerMinerZombie` 实现零卡顿预加载；补齐晚进 `ActionCue` 同步并保持 `URO=false` 护航 760 cm XPBD 鞭根。
  - 全家族联机/性能加固：`MinerZombie.{h,cpp}`、`LanternMinerZombie.{h,cpp}`、`SecurityDroppedHat.cpp`、`HumanoidKnockdownComponent.cpp`（补齐 `HammerMinerZombie` 尸体贴地标签）、`MonsterCombatComponent.cpp`、`MonsterCoreStats.cpp`、`MonsterToughnessProfiles.cpp`、`MonsterBTNodes.cpp`、`MonsterAIController.cpp`、`NurseZombie.cpp`、`HolyLightTargets.cpp`、`DevelopmentSpawnComponent.cpp`、`Content/ColdSteelData/monster-toughness.json`、`Tools/Monsters/check_monster_core_stats.py`、`Config/DefaultGame.ini`（`/Game/Monsters/SupportBeamBrute`）。全家族武器/头盔/提灯/断梁/掉落头盔及 ISM 碎屑关闭 `VisibleInRayTracing`、`AffectDistanceFieldLighting`、`ReceivesDecals` 并设 `CullDistance=4500~5000 cm`，普通矿工族启用 `URO=true` + 非权威端 `OnlyTickPoseWhenRendered`。
- **可复现 Python 制作/导入脚本（零密钥、零隧道地址、零二进制）**：
  - `Tools/Monsters/DemolisherMiner/`（9 份）、`Tools/Monsters/SupportBeamBrute/`（19 份现用终版脚本，已清理过期隧道地址与废弃草稿）、`Tools/Monsters/MineZombies/`（含短锤建模/V2 零扭转动作/导入与自检脚本）。
- **技能与工程规范沉淀（SKILL）**：
  - 新增 **`fpsgame-task-closeout-audit`** 收尾自检与 UE 5.8 Nanite/多级 LOD 决策技能（`skills/fpsgame-task-closeout-audit/SKILL.md`、`skills/_shared/fpsgame-task-closeout-audit/{SKILL.md,references/nanite-decision-rules.md,references/closeout-audit-checklist.md}`）并登记至 `AGENTS.md`（同步配置工作区 `.agents/skills/fpsgame-task-closeout-audit/SKILL.md`）。
  - 沉淀 4 处领域经验：`skills/_shared/ue5-motion-workflow/references/ue5-motion-polish-and-import.md`（§7 真 A-Pose 1-DOF 肘铰链零扭转 IK 与高速冲刺零浮空）、`skills/ue5-monster-workflow/references/procedural-whip-and-mine-zombie-patterns.md`（§4 矿工子类 10 处必查注册与高位碎屑防悬空）、`skills/ue5-multiplayer-netcode/SKILL.md`（规则 32 晚进基准属性保护/`OnRep` 时钟保真/专服隔离）、`skills/ue5-performance-packaging/references/fpsgame-performance-development.md`（第 15 条 动态小件 3 级 LOD 与 HWRT/DF/URO 收口）。

## 2. 清理归档、模型 LOD 与内容依赖（不入公开 Git）

- **已归档冗余/一次性/检测截图/GIF/废案/自动备份文件**：**1,336 个文件（`570.68 MB`）** 已同盘迁移至 `trash/MineFamilyExpansionCloseout20261206/`，逐文件 SHA-256 校验零误差（`sha256_mismatches=0`）；完整恢复清单位于隔离目录外 `F:/FPSGAMEData/ArtProduction/Monsters/Closeout20261206/cleanup-manifest.json`，摘要见同目录 [cleanup-summary.json](./cleanup-summary.json)：
  - `D:/FPS3D/FPSGAME/trash/MineFamilyExpansionCloseout20261206/`：36 文件（`1.34 MB`），含 `Work/{MineZombiesAudio20261205,MineZombiesRename20261205}` 一次性构建日志、29 份已退役/中间轮次 SupportBeamBrute 脚本与 `__pycache__`。
  - `F:/FPSGAMEData/trash/MineFamilyExpansionCloseout20261206/`：1,300 文件（`569.34 MB`），含 `ArtReviews/{SupportBeamBrute,HammerMiner,DemolisherMiner}` 全部 840 份审核截图/GIF 帧/诊断图（`328.99 MB`）、307 份退役音频草稿（`111.16 MB`）、4 份 `.blend1` 自动备份与退役 V1 母版（`109.02 MB`）、70 份 Colab 预览 GIF/表/HTML、31 份未选中候选动作、45 份一次性 UE/构建日志与 1 份红眼前备份贴图。
  - **完整保留**：`F:/FPSGAMEData/Content/Monsters/{MineZombies,SupportBeamBrute,ForemanZombie}/` 全量正式 `.uasset`（含本轮从 1 LOD 补齐至 **3 级自动 LOD** 的 10 件矿洞武器/头盔/提灯/断梁静态网格与已有 3–4 LOD 的短锤/骨骼体）、全部现用 Blender 母版、最终 `Exports/`、最终音频 `FinalMasters_V3`/`OptimizedIdle_V1`/`Master48k`、`.bvh`/`.npz`/provenance 与所有 `.json` 导入回执。
- **本地二进制资产依赖（不入公开仓库）**：
  - `/Game/Monsters/MineZombies/`（含 `Demolisher/`、`Props/SM_MinerShortHammer`、`Animations/A_HammerMiner_Attack*`）
  - `/Game/Monsters/SupportBeamBrute/`
  - `/Game/Monsters/ForemanZombie/`

## 3. 构建与校验状态

- **静态表校验**：`Tools/Monsters/check_monster_core_stats.py` 输出 `PROBLEMS (0)`。
- **UE 5.8 资产与 CDO 无头校验**：`UE_OPT_EXIT=0`（10/10 道具补齐 3 级 LOD 保存成功，6/6 CDO 召唤数与 RT/DF/URO/Cull 属性全通过）。
- **编链核验（本机完整宿主）**：`FPSGAMEEditor Win64 Development` 编链零错（`BUILD_EXIT=0`，`UnrealEditor-FPSGAME.dll` `2026-12-06 23:12:55`，`70,549,504 B`，9 份收尾源码 `STALE=0`）。
- **运行验收**：`runtime_tested=false`（未主动启动交互式 UE/PIE；交由用户实机验证单机与联机表现）。
