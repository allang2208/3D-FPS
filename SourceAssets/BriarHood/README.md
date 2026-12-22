# 枯枝兜帽 · 园艺剪 R6

[最终交付及归档索引](../DrownedNun/Final_R16.md) · [R15 联机与 LOD](../DrownedNun/Closeout_R15.md) · [角色源码](../../Source/FPSGAME/Monsters/BriarHoodMonster.cpp) · [游戏接入](../../Tools/Monsters/BriarHood/GameIntegration.md)

F6 选“枯枝兜帽（园艺剪）”。[R6 可编辑母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BriarHood/R6/Master/BriarHood_R6.blend) 包含 79 骨、铰链剪与十一段动作。[完整导出](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BriarHood/R6/Export/) · [制作记录](F:/FPSGAMEData/ArtProduction/BriarHood/20261222-R6/authoring.json)。R1/Inputs 保留两份原始 GLB。R4 与 R5 的 Master 目录只保留 R6 作者脚本直接读取的动作数组。Game_R5 保留最终贴图和音源。默认重导使用 R6 全套 FBX。

正式位置为 `/Game/Monsters/BriarHood`。[实盘包](F:/FPSGAMEData/Content/Monsters/BriarHood/) 含三级 LOD。合剪时钟以 [BriarHoodTiming.h](../../Source/FPSGAME/Monsters/BriarHoodTiming.h) 为准。普通攻击在 0.40 秒合刃，五连按 60 Hz 零起帧 22、34、52、64、89 结算。冲刺锁根，空地位移 528 cm，由服务器负责。有效命中独立叠加五秒流血。先前各阶段的预览、对照图和临时联机宿主已入 trash，按归档清单恢复。
