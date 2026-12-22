# 森林狼模板、全游玩家↔怪物防穿模体系、全攻击统一兜底击退与烬角圣鹿修复收尾发布记录（2026-12-22）

本批为 2026-12-22 对话工作收尾发布记录，严格按 `FPSGAME/WORKFLOW.md §4.1 / §7 / §8` 执行同盘可逆归档、经验沉淀与隔离工作树增量推送，不包含其他并行会话的未发布改动，也不向 Git 提交任何 UE 二进制 `.uasset`、模型/贴图/音视频或审片媒体。

## 1. 本批核心交付

1. **四足犬科标准模板——森林狼（`AForestWolfMonster`）**
   - 自研 Blender 5.1 Rigify `animals.wolf`（`SKEL_CanineMaster`）解剖骨架 + 3 级 Non-Nanite LOD（`25,784 / 13,983 / 7,199` UE verts）+ 重建口腔/牙齿/舌体 + 纯净 2 材质槽（`Body` + `OralTeeth`，清除尾部白色 FurCards 面片）。
   - 24 条 60fps 动画（含 ApexWolfV8 奔跑、艾尔登法环三招主近战 `ER_DoubleSnapBite` / `ER_RearSlamStrike` / `ER_DashCarveBite`、高弧穿人越后飞扑、Scheme X 重力节奏死亡→`M14SoftBodyDeath` 连续软体尸体，并保留旧 3 招近战动画作兼容回滚）。
   - 接入 F6 调试刷怪、`DefaultGame.ini` AlwaysCook、`MonsterPreloadRegistry`（专服跳过纯视觉）、`MonsterCoreStats`、防卡死寻路与 +25% 1P 可读近战距离（`255 / 280 cm`）。
   - 跨盘资产与脚本明细见 [森林狼跨盘源索引](../../../SourceAssets/ForestWolf/README.md)。
2. **玩家↔怪物四层防穿模全量推广（Phase 1–3 + P0–P2 全项优化）**
   - 核心子系统 `Source/FPSGAME/Movement/EntityBodyContact.{h,cpp}` 默认开启 `fps.Combat.BodyContactScope=2`（覆盖全 50+ 怪物）：多珠体包络、`O(1)` `EntityIndexMap` + 同帧节流清理、CMC 回放 `bClientUpdating` 确定性隔离、实时蹲伏半高、墙/悬崖守卫平滑推离、`ClampMeleeLungeDelta`（覆盖蓝晶骑士/宝箱怪/重锤矿工/焦灼火法/共生抓握）与 `ClampPlayerLungeDistance`（`FPSMeleeLungeMovement.cpp`）。
   - 补齐 `AStableRidingHorse` 3 珠 Heavy 包络与骑手自豁免、狼/鹿/宝箱蛇/螺柱 M14/蓝晶蜘蛛客户端独占骨骼 `HeadCamShield`（完整隔离专服与 PIE 专服）、`FPSPlayerBodyCamera.cpp` 1P 镜头快收慢回指数插值（`~18/s`）、统一引用计数穿透租约 `FPawnPassthroughLease` 及实时调试渲染 `fps.Combat.BodyContactDebug 1`。
   - 新增自动化回归命令列 `Source/FPSGAME/Movement/EntityContactAuditCommandlet.{h,cpp}`。
3. **双端全攻击统一兜底击退（`fps.Combat.UnifiedFallbackKnockback=1`）**
   - 怪→玩家（`UFPSCombatHealthComponent` 次帧兜底 + 悬崖硬表面检测 + `ClientApplyUnifiedKnockback` 锁步 RPC）与玩家→怪物（`UMonsterCombatComponent` 次帧兜底 `< 75 cm` 保留韧性门控），严格跳过已有击退/击倒/抓举/压制/弹反/拉扯/DoT/生存/免疫目标。
4. **烬角圣鹿（`AAshenHornbearerLord`）专项升级与修复**
   - 脚本 `Tools/Monsters/AshenHornbearer/fix_ashen_foliage_material_ue5.py` 将 `/Game/Monsters/AshenHornbearer/Materials/M_AshenHornbearer_Foliage` 重构为纯原生 UE 5.8 SM6 节点（`vs=338 / ps=241 / samplers=2`，0 警告），修复背部橡叶草饰灰白棋盘格。
   - 包络感知近战攻距修正与 `SpinHindKick` 命中玩家接入 `UPlayerKnockdownComponent::BeginBuckOff` 完整击倒体验（兼顾怪打怪 `ReceiveKnockdown`）。
5. **收尾全景联机/性能排雷（7 项 P0 修复）**
   - 修复 `MonsterCoreStats.cpp` 父类 `AWolfMonster` 截胡 `AForestWolfMonster`、`AWolfMonster::Mouth()` Rigify `head` 骨名与专服解析兜底、主客时钟统一与 `NetworkStateStarted > 0` 晚进守卫、`AForestWolfMonster::OnRep_ActiveMeleeVariant` 与 `OnAttackLanded` 五重守卫 + 落点硬地板检测、URO 与专服纯视觉预载拆分、PIE 专服隔离、`ApplyPlayerDeath()` 零帧注销接触体，以及 `UMonsterCorpseRagdollComponent` 空 `SkeletalMesh` 指针防护。

## 2. 验证状态与测试边界

- **已验证（本机离线编译与无头测试）**：
  - `FPSGAMEEditor Win64 Development`：`BUILD_EXIT=0`、`OUR_STALE=0`（`UnrealEditor-FPSGAME.dll` 时间戳 `2026-12-22 16:30:58`）。
  - `EntityContactAudit` 无头回归：`44/44 PASS`（`AUDIT_EXIT=0`、`0 error(s)`）。
  - UE 5.8 `-NullRHI` 资产核验：`PY_AUDIT_EXIT=0`（森林狼 46 个 `.uasset` 3 档显式 LOD / 2 槽材质 / 24 条动作、圣鹿 `M_AshenHornbearer_Foliage` 原生 SM6 零警告）。
- **未验证范围**：`runtime_tested=false`（本次未启动交互式 UE Editor、PIE、实机联机或打包游戏 EXE；实机手感与联机表现交由用户验收）。

## 3. SKILL 知识沉淀

- 新增 `skills/ue5-monster-workflow/references/player-monster-contact-and-unified-knockback.md`
- 新增 `skills/ue5-monster-workflow/references/canine-rigify-and-eldenring-combat.md`
- 更新 `skills/ue5-monster-workflow/SKILL.md`（补充上述 2 份规范索引）
- 更新 `skills/ue5-multiplayer-netcode/SKILL.md`（新增第 47 条工程铁律）
- 更新 `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`（补充 `MonsterCoreStats` 派生匹配顺序与 UE 5.8 Python 材质连线断言暗坑）

## 4. 同盘可逆清退归档（`ForestWolfAndContactCloseout_20261222`）

- 仅移入本轮产生的中间产物、审片截图/GIF、一次性验证/渲染脚本、旧备份与会话日志；**同盘移入 `trash/` 不释放磁盘空间（`freed_disk_bytes=0`）**：
  - **D 盘** `D:/FPS3D/FPSGAME/trash/ForestWolfAndContactCloseout_20261222/`：`87` 文件（`829.98 MiB`）
  - **F 盘** `F:/FPSGAMEData/trash/ForestWolfAndContactCloseout_20261222/`：`184` 文件（`774.83 MiB`）
  - **合计**：`271` 文件（`1,604.81 MiB`），`skipped=0`，逐文件移动前后 SHA-256 100% 一致。
- 仓库侧摘要：[retired-summary.json](retired-summary.json)；完整逐文件 SHA-256 恢复清单（位于 `trash/` 外）：`F:/FPSGAMEData/ArtProduction/ForestWolfAndContactCloseout_20261222/retired.json`。

## 5. 本机留存二进制与并行会话隔离边界

- UE 正式包 `/Game/Monsters/ForestWolf/**`（46 个 `.uasset`、`73.06 MiB`）、`/Game/Monsters/AshenHornbearer/Materials/M_AshenHornbearer_Foliage.uasset` 及 `F:/FPSGAMEData/ArtProduction/{SourceAssets/Monsters/ForestWolf,ForestWolf}/` 仅留存本机 F 盘（NAS 待备份），不提交至公开 Git 仓库。
- 本次推送基于干净隔离工作树（`origin/main` 基线 `02889c3ac`）精确重放本轮提交，共含 **92 个文件**（31 个新增文件 + 61 个精确增量改动文件）。工作区中尚未推至 `origin/main` 的 3 个并行会话宿主文件（`MimicSpriteBoss.cpp`、`MimicSpritePounce.cpp`、`MonsterPreloadRegistry.cpp`）上的本轮小幅接入留存本机工作区，未夹带进入公开仓库。
