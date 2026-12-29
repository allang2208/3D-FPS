# 复仇飞盾 · 多重弹射 R2

2026-12-27，恢复标识 `AvengerShieldRicochetR2`。对应 `shieldThrow` 的 `boomerangDuelistCore`。以 [skill-tree.json](../../Content/ColdSteelData/skill-tree.json) 和 [施放快照](../../Source/FPSGAME/Skills/ColdSteelShieldThrowModel.cpp) 为准，保留 12 月 7 日的平衡数值。

## 两敌变一敌

旧逻辑从命中点重新找敌人。它从候选列表排除了刚打中的 B，但没有从可见性查询排除 B。[人形死亡物理](../../Source/FPSGAME/Monsters/HumanoidKnockdownComponent.cpp) 仍会阻挡 Visibility。若 B 的身体挡住了通向 A 的全部采样线，或 A 在受击切换碰撞体时没有进入范围查询结果，飞盾找不到 A，又无法借已经死亡的 B 折返，随即归手。这是一条能解释断弹的代码路径，未复现玩家当时的现场。

修复后的例子为 A → B（击杀）→ A → 地面或墙面 → A。第一击和复击都占命中次数，借硬表面不占次数。每次重新选敌先找未命中的敌人，再从本次已命中的存活敌人中选取，借硬表面后将原孤敌排在最后。距离、阵营、存活、可受伤和实体遮挡仍生效。没有可达敌人、找不到合规硬表面或次数耗尽时正常归手。

## 修改范围

- [共享选敌头文件](../../Source/FPSGAME/Weapons/Shield/ShieldThrowTargeting.h) 与 [实现](../../Source/FPSGAME/Weapons/Shield/ShieldThrowTargeting.cpp) 统一首击扫掠、可见性、目标半径和硬表面判定。只排除离开的目标与本次有关的死亡身体，保留实墙。按扫掠时间选择首击，避免盾缘的接触点落在当帧终点外导致漏判。
- [权威飞行](../../Source/FPSGAME/Weapons/Shield/AvengerShieldProjectile.cpp) 和 [状态](../../Source/FPSGAME/Weapons/Shield/AvengerShieldProjectile.h) 处理飞行中失去目标、命中前复查遮挡、按幸存者胸口探测真实硬表面，以及截断超过接盾点的回程伤害路径。24 个探测方向中有 6 个随胶囊高度调整。普通目标硬表面距离 2.2–4.8 m，大体型沿用放宽范围，地面水平离脚至少 2 m，相邻反弹点至少相隔 2.2 m。
- [长按预览](../../Source/FPSGAME/Weapons/Shield/OffhandShieldThrow.cpp) 保留简洁的不重复连线。单机、监听服及[远端请求](../../Source/FPSGAME/Multiplayer/ColdSteelShieldThrowAuthority.cpp) 均由同一飞盾结算，未修改 RPC 或存档。
- 命中前记录修炼资格，根据直接伤害回执计击杀，覆盖首击、弹射、回程及互斥核心 A 震环。回旋涌流按初次命中 1 次、复击 0.5 次、击杀时该击翻倍计算，仍封顶 5 次。归盾铁护和三敌移速按不同敌人数结算，多重速投仍按累计命中次数。复击伤害保留 55% / 40% / 30%，回程保留 50% 且不参与递进。

## 落盘与恢复

源码与本文在 D 盘正式工程。F 盘 Content 内技能表及 UE 资产仅读取。改前 3 份源码保留在 [Before（归档）](../Publication/ViperShieldTracer_20261229/README.md)。如需回退，按差异恢复原投射物头文件、实现与预览，随之撤回新增的 `ShieldThrowTargeting.h/.cpp`，保留后续并行修改，再构建开发目标。未创建 NAS 快照。

2026-12-27 的[主工程编译及链接记录（归档）](../Publication/ViperShieldTracer_20261229/README.md)包含飞盾投射物、共享选敌、预览及权威端，输出 [UnrealEditor-FPSGAME.dll](../../Binaries/Win64/UnrealEditor-FPSGAME.dll)。本批[模块构建（归档）](../Publication/ViperShieldTracer_20261229/README.md)与[完整 FPSGAMEEditor Win64 Development 构建（归档）](../Publication/ViperShieldTracer_20261229/README.md)均返回 0，目标已是最新。未运行游戏、PIE 或联机实测。
