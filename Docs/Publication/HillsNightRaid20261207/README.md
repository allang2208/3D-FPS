# 林道村庄夜袭 · 2026 年 12 月 4 日源码与 12 月 7 日归档

适用地图为 `/Game/GameMaps/L_ForestPathVillage`。12 月 4 日正式开发工程已编入普通怪轮换。普通池含 17 个固定敌人和 12 个未知人形预设，共用 18 个出场位。另有 7 种露天精英、11 种领主。夜间持续出怪，同时存活上限为 36。默认每击杀 8 只普通怪获得一次精英资格，每击杀 3 只精英获得领主资格，每个夜次最多成功生成一只领主。[审计、四项修复与开发记录](../../WorldGeneration/hills-night-raid-audit-20261201.md) · [普通逐项判定](Evidence/ordinary-pool-audit.json) · [品阶读回](Evidence/catalog-ranks.json) · [领主体型读回](Evidence/lord-defaults.json)

## 源码恢复

12 月 4 日正式构建的宿主包含林图入场、车队结算和已有的怪物实现。本次推送前核对的 Git 主线缺少其中部分源文件，包括 `ForestVillageEntry.cpp`、木材及石料车队子系统。共享配置、AI 和采集代码的上下文也有版本差异。此批次在下方路径保存当时的源码和集成差异，以便移植到有相应前置功能的工程版本。

- [源文件清单与应用顺序](integration.json)覆盖 108 个配置、源码和工具路径。[恢复说明](RESTORE.md)列出四个新增文件、87 个共享文件的净差异及 17 个共享文件的分步修改。
- [核心源码快照](Implementation/Source/FPSGAME/WorldGeneration/)保存 12 月 4 日构建时的怪池、调度、存档、客机就绪和攻城寻路代码。11 个文件逐字节核对自 12 月 5 日林图入场改造前的生产快照，SHA-256 登记在 `integration.json` 的 `coreSnapshot`。
- [怪物池与群怪寻路](../../../skills/ue5-monster-workflow/references/hills-night-raid-roster.md)、[存档、补运和客机就绪](../../../skills/ue5-save-load-replication/references/hills-night-readiness-and-progress.md)以及[性能工作流](../../../skills/ue5-performance-packaging/references/fpsgame-performance-development.md)记录可复用的处理方法。

## 文件归档与构建凭据

开发阶段的 64 项临时文件和发布阶段的 38 项工作文件已移入工程 `trash/HillsNightRaidCloseout20261207/`，合计 102 项、8,151,026 字节。逐项核对了原位置、现位置、大小和 SHA-256。本批未发现检测截图、GIF 或废案媒体。恢复时先核对目标文件散列和原位置是否空闲。[逐文件归档索引](cleanup.json) · [开发批次原始回执](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestVillageNightRaid-Closeout-20261207/trash-manifest.json) · [发布批次原始回执](F:/FPSGAMEData/ArtProduction/HillsForestPath/ForestVillageNightRaid-Closeout-20261207/publication-work-manifest.json)

12 月 4 日 23:40:31，D 盘开发工程落盘 `Binaries/Win64/UnrealEditor-FPSGAME.dll`，当时大小 67,442,688 字节。实际链接记录在 `Saved/BuildEditor/avenger-shield-specs-final-20261204.log`，随后夜袭的最终回执为目标已最新。F 盘保留逐类读回、十八个编译单元清单及成功回执。12 月 7 日仅做文件归档与 Git 发布检查。游戏内表现、联机和 36 只同场的实际帧耗仍待实测。
