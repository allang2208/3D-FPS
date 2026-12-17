# T6 · 藤门上方闭合

2026-12-16　[正面](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA37/01_Gate.png) · [门洞内侧](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA37/02_Arch.png) · [通道回看](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA37/03_Return.png) · [未剖切俯视](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA37/05_Plan.png) · [Blender 场景](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA37/HM37_T6_ClosedHeader.blend)

前版俯视图切去门顶，模型用平直门楣。此版保留 A22 门柱、V8 灯架、Normandy 提灯、V11 藤拱与常春藤以及 V18 升降闸。门洞上方以藤拱轮廓补墙。两侧、拱腹和顶冠均连续。墙厚 160 cm，墙芯内缩至 13–147 cm，上沿配合 960 cm 树篱。门洞中线标高约 525 cm。没有在通路上增加常闭闸门。

[生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 仅对本侧 RoomNodeId 对应 HM_Theme_ObsidianSundial 的门洞放置补墙，沿用门位、门向和上层墙板。新增 /Game/Dungeons/HedgeMaze/PlanA37/Meshes/SM_HM_A37_SundialArchHeader，使用原墙芯与叶幕材质。[编译](D:/FPS3D/FPSGAME/Saved/BuildEditor/build-20261216-191517.log) 完成。[两种子检查](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA37/fitted.json) 在隔离 UE 命令行中，73109、32861 都有两处补墙且与本房藤拱位置、朝向一致，读回 14 个简单碰撞体。隔离宿主排除了启动报错的毛发分级参数，未修改正式配置。未运行 PIE。日晷和对角火盆仍为 Blender 提案。

[生成源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA37/) · [修改前](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA37/Before/) · [落盘记录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA37/published.json)。恢复时按当前版本合并还原生成器中的门顶分支与目录的 sundial_arch_header 引用，保留其他更新。NAS 待备份。
