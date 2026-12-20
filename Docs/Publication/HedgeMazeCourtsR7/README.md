# 树篱迷宫庭院、提灯和坐卧 R7

2026-12-20。当前工程为 D:/FPS3D/FPSGAME，正式包通过 Content 挂载到 F:/FPSGAMEData/Content。本次提交包含工程文本、运行配置、制作和审查配方、工作流及恢复索引。第三方素材、Meshy 输入、Blender 工程、贴图、音视频与 UE 二进制留在工作盘。仅检出 Git 不能还原这些文件。

## 功能入口

| 范围 | 配方与版本 |
|---|---|
| T2 哭泣荆棘回廊 | [拱列](../../../Tools/WorldGeneration/HedgeMaze/BriarCloister/README.md)、暗红花和八角水盆，使用现有水体与水面接触逻辑 |
| T4 棘钟石碑广场 | [分体钟架、钟体、钟摆及敲击](../../../Tools/WorldGeneration/HedgeMaze/ThornBell/README.md) |
| T5 低语界碑花园 | [承座、转动、石材摩擦和墙面攀生](../../../Tools/WorldGeneration/HedgeMaze/WhisperGarden/README.md)，保留低语视觉 |
| T7 断翼鸦庭 | [完整母模、拆翼、石座与碎石](../../../Tools/WorldGeneration/HedgeMaze/BrokenWingCourt/README.md) |
| 汇聚中庭 | [残环方尖碑、丝带和庭院](../../../Tools/WorldGeneration/HedgeMaze/ConfluenceObelisk/README.md) |
| T8 沉眠之庭 | [树冠与石榻](../../../Tools/WorldGeneration/HedgeMaze/CanopyRest/README.md)、[双人石凳](../../../Tools/WorldGeneration/HedgeMaze/CanopyRest/BenchR3/README.md)、[R5 坐卧](../../../Tools/WorldGeneration/HedgeMaze/CanopyRest/RestR5/README.md) |
| 巡游守望者 | [挂点与迟加入处理](../../../Source/FPSGAME/Dungeons/DungeonRandomEventNode.cpp)，只在装配骨架且存在 lantern_grip_r 后创建本地灯，拆卸顺序与之相反。[修复前版本](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-WanderingWatcherLanternR1/Before/) |

[五庭院历史记录](../../../Tools/WorldGeneration/HedgeMaze/Closeout20261220/README.md) · [本地编译和联机实测 R6](../../../Tools/WorldGeneration/HedgeMaze/CanopyRest/AuditR6/README.md) · [制作源索引](../../../SourceAssets/HedgeMaze/README.md) · [角色键与消费文件](body-routes.json)

本机 R6 的实测基于开发工程。发布时以远端 main 为基线，仅合入本批功能。多人同时修改的过渡房、其他红光事件、武器、服装与角色预载调整未并入本批。角色 JSON 限定 Jason 和 Kaitlin 的六条坐卧动作和相应眼部轨道，共 24 个字段。提交检查覆盖配置值、源文件、打包目录、差异和文本边界，未对裁剪后的远端组合单独构建或打包。

## 隔离与恢复

- [F 盘 trash](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/) 和 [D 盘 trash](D:/FPS3D/FPSGAME/trash/HedgeMazeCourtsR7_20261220/) 保留相对路径。制作和检测批次共 3555 个文件、60173014923 字节。其中 3530 个为检测输出、预览、废案和中间件，25 个为已退役网格、三条耳语试作及其 WAV。全部同盘移动，未计入释放量。发布工具的临时工作文件另行登记。
- [一般文件清单](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CourtsPublishR7/moves.jsonl) · [旧包清单](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CourtsPublishR7/retired.jsonl) · [旧包引用读回](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CourtsPublishR7/referencers.json) · [版本回执目录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CourtsPublishR7/)
- 逐条按 source、trash 和 sha256 找回。恢复时先核对目标未被新文件占用，核对散列，再恢复所需的版本组合。要复开较早的独立宿主，按原路径补回相应中间文件或按配方重建。临时宿主的联接不属于归档内容。
- T2 旧盆与铜带改用 R3，T5 旧承座和旧墙藤已由 V3.2 与 R5 替换，T7 初代石座和碎石已升级。保留完整鸟模型和目录表回退石座。T5 只保留石柱摩擦声，旧版 R3 音频为历史记录，现有花材脚本不再生成试制耳语。所有活动包、贴图、重导入原件、程序化采样、共享缓存及历史 Before 保留。
- [归档预览](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/)包含本轮检测图、录像与 GIF。制作源内给后续打包配方使用的参考图保持原位。按工程约定，旧版说明中的历史路径可经本批清单查找。
