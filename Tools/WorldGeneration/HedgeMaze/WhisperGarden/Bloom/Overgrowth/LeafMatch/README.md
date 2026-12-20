# T5 花墙叶色 R5

按 [工程制作索引](../../../../../../../Docs/Production/README.md) 和 [WORKFLOW 4.1](../../../../../../../WORKFLOW.md#41-存储分配与文件操作边界) 落盘。D 盘入口 SourceAssets/HedgeMaze/，外置制作源 F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/WhisperGardenR5/。保留 WallLeafMatch.blend 和 12 份 FBX。

- 正式包 `/Game/Dungeons/HedgeMaze/WhisperGardenR5/SM_WG5_Wild00` 至 `SM_WG5_Wild11`。保持 wg4_wild00 至 wg4_wild11 配置键不变。R4 的几何、原点、随机布置和四档 LOD 配方保留。
- 叶面单独使用树篱的 M_HM_A53_Spray，使用 PlanA22 的叶缘、PlanA49 的实物叶色与明暗数据重排 UV0 和 Organ。沿用墙面的双面叶片、叶脉法线、高光、遮蔽与 UE 的 GardenWeather 材质切换。花朵、花蕊及蔷薇枝干仍使用原 M_WG3_Flora。HedgeMazeDungeonGenerator.cpp 仅把 T5 额外攀附的常春藤分配给单独的墙叶材质实例池，接触阴影仍回到原墙面。背景树篱、其他房间和门拱材质不改写。
- 批次根 F:/FPSGAMEData/ArtProduction/HedgeMaze/20261219-WhisperGardenR5/。**最终版本从 Aligned/Content/Dungeons/HedgeMaze/WhisperGardenR5/ 恢复**。初次导入根的包包含排版偏移，不用于恢复。Aligned/saved.json 为最终材质槽和包路径。Before/ 只供局部合并，回退时恢复 R4 的十二条目录路径和原 RoseWalls.Plant 调用，保留并行修改。
- 将 WG_SOURCE 设为外置制作源目录，WG_STAGE 设为 Aligned 独立宿主，传统 FBX 导入。工程根运行 stage.py，在 Blender 5.1 后台执行 blades.py 并传入 WG_SOURCE 作为末参数。执行 UE5.8 PythonScript commandlet 的 import_ue.py，仅发布 R5 网格，不回写依赖。R4 点击对比页为换色前版本。
