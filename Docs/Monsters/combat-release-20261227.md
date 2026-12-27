# 手脑、赤角飞蛾、秘陵祭卫 · 2026-12-27 归档与恢复

[收尾结果](combat-closeout-20261227.md) · [归档入口](F:/FPSGAMEData/ArtProduction/Monsters/CombatRelease_20261227/)

## 现行版本

| 对象 | 当前版本与运行时入口 |
|---|---|
| 手脑 | [R10](handbrain-blood-sigil-r10-20261227.md) 的单阵预警，命中后接 [R9](handbrain-grip-r9-live-20261226.md) 双手锁喉。保留 R2 本体与砸击、R3 冠手与横抡、R5 效果集和软体尸体 |
| 赤角飞蛾 | [R7 判定与同步](crimson-antler-moth-combat-r7-20261227.md)，[R6 五招](crimson-antler-moth-combat-r6-20261227.md)，[R5 落地与复飞](crimson-antler-moth-contact-r5-20261227.md)。飞行、待机等其余动作继续用 R4 |
| 秘陵祭卫 | [两种死亡和落戟](priestess-guard-death-r1-20261227.md)，每次真实击杀只投放一卷[密陵守卫重铠套装设计图](../UI/equipment-plans-20261212.md#秘陵祭卫掉落-armordrop1) |

## 恢复边界

制作源、正式包与脚本所需的输入保留原位。此次新增及更新的正式资源备份在 [FinalAssets.zip](Y:/备份/MonsterCombat_20261227/Approved/FinalAssets.zip)，含飞蛾的正式资源及母版、手脑 R10 资源及蓝图、祭卫死亡与长戟。此前手脑基础恢复集见 [R9 发布说明](../Publication/HandBrainR9_20261226/README.md)。完整运行还要有原工程的角色、音效、材质、道具和地图等依赖。

原审片链接已退役。按原路径查询 [ReviewRetired.json](Y:/备份/MonsterCombat_20261227/Receipts/ReviewRetired.json)，从 [ReviewRetired.zip](Y:/备份/MonsterCombat_20261227/trash/ReviewRetired.zip) 可恢复历史审片媒体、离线采样与已归档构建日志。隔离检查的可再生成临时模块及临时角色在 [HostRetired.zip](Y:/备份/MonsterCombat_20261227/trash/HostRetired.zip)，见[对应清单](Y:/备份/MonsterCombat_20261227/Receipts/HostRetired.json)。归档中相同内容共用条目。先把指定条目解到新目录并核对 SHA-256，再决定是否恢复到源路径。无需将测试档、缓存或旧版本覆盖到正式工程。

## 源码发布边界

公开仓库仅发布本批源码、必要的表项、可复用工具、工作流与说明。UE 内容包、模型、贴图、录像、日志、开发机配置和存档不进入 Git。独立发布索引基于远端 main，原工程的并行代码、角色装备适配及其他发布任务继续独立管理。未随本次发布的本地预载注册表沿用各怪物已有的资源收集函数，恢复时检查当前主线的预载入口。
